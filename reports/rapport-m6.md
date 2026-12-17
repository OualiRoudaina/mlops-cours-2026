# Rapport — Lab 6 : CI/CD/CT de bout en bout

Binôme : Ouali Roudaina, Ghouil Nour · Fork : `OualiRoudaina/mlops-cours-2026` · Dataset : `german-credit` ·
Image en prod à la fin du lab : `ghcr.io/oualiroudaina/mlops-cours-2026/scoring-api:2.1.8` · `@champion` : v9

## 1. Architecture

```text
 dérive (Evidently)                                   GitHub (main) = source de vérité
        |                                                  ^   |
        v  POST /drift (jeton)                             |   |
   webhook CT -----> KFP ct-pipeline ----> MLflow          |   | tire (polling 60 s)
   (127.0.0.1:8095)   (gate: AUC + coût)   Registry        |   v
        |                                  @champion       |  Argo CD (cluster kind)
        | export ONNX + commit  ---------------------------+   |-- scoring-staging --> KServe ns scoring-staging
        v                                                  |   '-- scoring-prod    --> KServe ns scoring (canary)
   gitops.release                          push main       |
                                             |             |
                            GitHub Actions <-+             |
                       (ruff, pytest, build, smoke)        |
                               |  push image               |
                               v                           |
                             GHCR  --(tire l'image)--> KServe (staging)
                               |  puis le job deploy-staging
                               '--> commit du nouveau tag sur main (bot)
```

Qui pousse, qui tire :

| Flèche | Qui pousse | Qui tire |
|---|---|---|
| Code / modèle → GitHub | le développeur, ou le webhook (`gitops.release`, avec les droits de l'utilisateur) | — |
| GitHub → CI | GitHub (événement `push` sur `main`, filtre `paths`) | — |
| CI → GHCR | le job `build` (jeton `GITHUB_TOKEN`) | KServe, qui tire l'image au déploiement |
| CI → Git (tag de staging) | le job `deploy-staging` (`github-actions[bot]`) | Argo CD |
| Git → cluster | personne : le cluster ne reçoit aucun `kubectl apply` | Argo CD tire `main` toutes les 60 s (selfHeal, prune) |
| Evidently → webhook | le script `trigger_ct detect` (POST + jeton) | le webhook |
| Webhook → KFP | le webhook (API KFP) | KFP exécute les 7 composants |
| KFP → MLflow | le composant `register-challenger` / `promotion-gate` (alias `@champion`) | le webhook, qui relit l'alias |

## 2. Temps du cycle

Démo de l'étape 9 (UTC, le 17/12/2026 ; sources : journal du webhook, `git log --format='%cI %an | %s'`).
Données : dérive × 1,5 (voir §4 pour l'écart avec le README).

| Étape | Début | Fin | Durée |
|---|---|---|---|
| Dérive détectée → run KFP lancé | 09:09:26 (détection) | 09:09:27 (`202 Accepted`, `run_id` 81d90088) | ≈ 1 s |
| Pipeline CT (ingest → gate) + export + commit du modèle | 09:09:27 | 09:15:37 (commit `ct: scoring-model v9`) | ≈ 6 min 10 s |
| Commit du modèle → image publiée et tag commité (CI) | 09:15:37 | 09:17:40 (commit du bot, `2.1.8`) | ≈ 2 min 03 s |
| Image publiée → staging servi, vérifié → canary 10 % commité | 09:17:40 | 09:19:46 | ≈ 2 min 06 s |
| Canary 10 % → analyse → promotion 100 % commitée | 09:19:46 | 09:21:45 | ≈ 1 min 59 s |
| **Cycle complet** | 09:09:26 | 09:21:45 (promotion ; `2.1.8 promue à 100 %`) | **≈ 12 min 19 s** |

Mesure faite avec les horodatages de `git log` : la durée d'Argo CD après le dernier commit (≈ 60 s de
polling + déploiement) s'ajoute à la fin. Le journal du webhook n'horodate pas ses lignes, d'où le
recours aux commits.

Quelle étape domine, et comment la raccourcir ? Le pipeline CT (≈ 6 min) domine : sept pods
KFP à démarrer un par un, dans une VM de 12 Go. Avec un vrai modèle l'entraînement serait encore
plus long. On le raccourcirait avec des images déjà présentes sur les nœuds (`kind load`), des
composants regroupés, et du cache KFP. La CI (≈ 2 min) et les attentes du canary (≈ 2 min chacune)
viennent ensuite : les deux attentes sont des délais de sondage (Argo CD à 60 s), qu'un webhook
Git → Argo CD supprimerait.

## 3. Gates et décisions

- Gate de promotion (KFP, `promotion-gate`) : règles `roc_auc >= 0.7` et `business_cost <=` coût du
  champion. Challenger v9 : `roc_auc` 0,8094 et coût métier 108 ; champion v8 : mêmes valeurs
  (0,8094, 108). Décision : **PROMUE** (`promotion: passed`, `previous_champion: 8`). Même
  coût : la règle `<=` laisse passer un modèle équivalent, ce qui est un choix à discuter (un
  ré-entraînement sans gain est promu).
- Canary : 10 % pendant ≈ 2 min, puis analyse naïve du webhook (50 prédictions sur la nouvelle
  révision, aucune erreur tolérée). Résultat : aucune erreur, donc **promotion à 100 %** (commit
  `gitops(prod): promote 100% 2.1.8`). Mesure manuelle sur 200 requêtes à l'étape 8 (version
  `2.1.7`) : 179 en `2.0.0` et 21 en `2.1.7`, soit environ 10 %.

## 4. Points d'attention

- **Webhook** : il exige un jeton (`CT_WEBHOOK_TOKEN`, dans `.env`, non commité), répond `401` sans
  lui, et n'écoute que sur `127.0.0.1`. Un délai minimal de 600 s entre deux ré-entraînements
  empêche une rafale : il a bloqué notre relance (« dernier ré-entraînement il y a 314 s »).
- **Gate sur le CT** : automatique (métriques + coût). Il n'y a pas de gate humaine : le modèle
  atteint la prod sans relecture. C'est assumé pour le lab, pas pour une vraie prod.
- **Validation des données** : le lot de l'étape 9.3 avec la dérive × 2 demandée par le README est
  **rejeté** par `validate-data` (3 contrôles sur 74 : bornes de `duration` et `age`, médiane de
  `credit_amount`). Rien n'est alors ré-entraîné ni commité : la gate de données a fait son
  travail. Nous avons refait la démo avec × 1,5 (celle de l'étape 7.3), sans modifier le contrat de
  données.
- **Retour arrière** : trois leviers, tous dans Git ou dans le trafic : `gitops canary 0` (la
  révision précédente reste chaude), `gitops rollback` (canary 0 + `@champion` restauré), ou
  `git revert` du commit de prod. `git log -- k8s/overlays/prod` donne l'historique complet.
- **Secrets** : le jeton du webhook est dans `.env` (poste du développeur). La clé SSH de la VM
  pousse sur `main` avec les droits du compte : elle doit être retirée de GitHub à la fin du lab. Les
  identifiants S3 / MLflow vivent dans les secrets du cluster.

## 5. Différences avec la prod

- Secrets managés (Vault, External Secrets) plutôt que `.env` ; jeton GitHub limité à un dépôt,
  avec durée de vie courte, plutôt que la clé du compte.
- Le bot (`gitops.release`) dans le cluster, avec un jeton minimal, et non sur le poste d'un humain.
- Une **PR** plutôt qu'un commit direct sur `main`, avec approbation (gate humaine) avant la prod.
- Environnements séparés (clusters, projets Argo CD distincts) et reprise après sinistre : notre
  prod et notre staging partagent un seul cluster kind, et la VM a perdu son état à un arrêt forcé.
- Une analyse de canary réelle : taux d'erreur, latence, métriques métier (coût, taux de refus)
  plutôt que 50 requêtes sans erreur ; des données récentes et étiquetées réelles, et non un lot
  simulé.
- Audit et traçabilité (qui a promu quoi, pourquoi), alertes, registre d'images privé et scanné.

## 6. Captures d'écran

Sorties relevées pendant le lab (les captures de l'interface sont dans `reports/m6/`).

Argo CD, fin de la démo (`kubectl get applications.argoproj.io -n argocd`) :

```text
scoring-prod      Synced   Healthy
scoring-staging   Synced   Healthy
```

Canary à 10 % de la `2.1.7` (étape 8.2, `kubectl get isvc scoring-model -n scoring`, puis 200 requêtes) :

```text
NAME            READY   PREV   LATEST   PREVROLLEDOUTREVISION           LATESTREADYREVISION
scoring-model   True    90     10       scoring-model-predictor-00003   scoring-model-predictor-00004
    179 "version":"2.0.0"
     21 "version":"2.1.7"
```

État final (`gitops status`) : staging et prod servent `2.1.8` (`model_version` 9), canary 100 %.

Captures de l'interface :

- Run CT réussi dans KFP (expérience `scoring-ct`, rapport de la gate) : `reports/m6/kfp-ct.png`
- Onglet Actions, run vert sur `main` : `reports/m6/actions.png`
