# Model Card — `scoring-model` v9 (scoring de crédit à la consommation)

Binôme : Ouali Roudaina et Nour GHouil · Dataset : `german-credit` · Date : 23/12/2026 ·
Statut : prototype pédagogique (aucune décision réelle n'est prise avec ce modèle)

> Format : Mitchell et al., *Model Cards for Model Reporting* (FAT* 2019), sections 1 à 9,
> complétées par la sécurité de la chaîne (section 10) et le cadre réglementaire (section 11).
> Les chiffres viennent de `reports/fairness_baseline.json`, `reports/fairness_mitigated.json`,
> `reports/shap_importance.json` et d'un calcul direct sur le jeu de test avec le champion v9
> (voir la note de la section 4 sur `reports/metrics.json`).

## 1. Détails du modèle

- **Nom / version** : `scoring-model` version 9, alias `@champion` du Registry MLflow, run
  `caf1abf5943a41afa55ab5dd3e5c688f`. Version produite par le ré-entraînement continu du Lab 6
  (run KFP `81d90088`, dérive de 15 % des variables).
- **Type** : `Pipeline` scikit-learn (`ColumnTransformer` de prétraitement puis
  `LogisticRegression`, `C = 0,1`, `class_weight = "balanced"`).
- **Sortie et décision** : probabilité que la demande soit à risque (`credit_risk = bad`).
  Une demande est **refusée** quand P(`bad`) ≥ **0,3182**. Ce seuil n'est pas 0,5 : c'est celui qui
  minimise le coût métier de `dataset.yaml` (accorder un crédit à un mauvais payeur coûte 5,
  refuser un bon payeur coûte 1), loggé dans le run (`decision_threshold`).
- **Artefacts** : modèle MLflow (format skops) ; export ONNX (`packaging/model/model.onnx`,
  opset 17, SHA-256 `4b751752…a222e`) ; image `scoring-api` publiée sur GHCR (tag `2.1.N`
  construit par la CI) et image durcie `scoring-api:1.0.0-distroless`.
- **Traçabilité** : données versionnées avec DVC, entraînement et métriques dans MLflow, code et
  manifestes dans Git ; le commit `ct: scoring-model v9` relie la version du modèle à l'image
  déployée (`metadata.json` : `model_version`, `run_id`, `exported_at`).
- **Auteurs / contact / licence / citation des données** : Ouali Roudaina et Nour GHouil (cours
  MLOps 2026). Données : Hofmann, H. (1994), *Statlog (German Credit Data)*, UCI Machine Learning
  Repository, https://doi.org/10.24432/C5NC77, licence CC BY 4.0.

## 2. Usage prévu

- **Usage primaire** : démontrer, dans un cours, une chaîne MLOps complète (entraînement, serving,
  CI/CD, monitoring, audit) sur un problème de scoring de crédit.
- **Utilisateurs visés** : étudiants et enseignants du cours ; relecteurs du dépôt.
- **Usages interdits (hors périmètre)** :
  - décider automatiquement d'un refus ou d'un accord de crédit réel, sans intervention humaine ;
  - fixer un taux, un plafond ou une durée de crédit à partir de la probabilité produite ;
  - appliquer le modèle à une autre population, un autre pays ou une autre époque : les données
    datent de 1973-1975 et viennent d'une banque allemande ;
  - utiliser `age`, `personal_status` ou `foreign_worker` pour cibler ou exclure un groupe
    (démarchage, tarification, publicité) ;
  - réutiliser le modèle pour l'assurance, le logement ou l'emploi.

## 3. Facteurs

- **Attributs sensibles** (section `sensitive` de `dataset.yaml`) : `age` (tranches `<25` /
  `>=25`), `personal_status` (4 modalités mêlant statut marital et sexe) et `foreign_worker`.
- **Le modèle les utilise-t-il directement ?** Oui : les trois colonnes sont des variables du
  modèle en production. Leur poids SHAP moyen est faible pour `age` (0,037, rang 17 sur 20) et
  `foreign_worker` (0,042, rang 16) mais pas négligeable pour `personal_status` (0,229, rang 6).
- **Proxies** : retirer la colonne ne suffit pas, le groupe se devine à partir des autres
  variables. AUC du test de proxy : `age` 0,77 (`housing` 0,69, `personal_status` 0,67,
  `employment` 0,63) ; `personal_status` 0,71 (`age` 0,64, `housing` 0,61, `employment` 0,61) ;
  `foreign_worker` 0,78 (`duration` 0,77, `property_magnitude` 0,67, `purpose` 0,67).
- **Facteurs d'environnement** : population allemande des années 1970 ; aucune variable de
  contexte macro-économique ; un attribut mal codé dans la Statlog German Credit (voir section 6).

## 4. Métriques

### Performance globale (jeu de test, 200 demandes, seuil 0,3182)

| Métrique | Valeur |
|---|---|
| ROC AUC | 0,803 |
| Rappel (mauvais payeurs refusés) | 0,867 |
| Précision | 0,444 |
| F1 | 0,588 |
| Accuracy | 0,635 |
| Taux de refus | 58,5 % |
| **Coût métier** | **105** |
| Référence « tout refuser » | 140 |
| Référence « tout accepter » | 300 |

Les chiffres ont été recalculés sur le champion v9. Le fichier `reports/metrics.json` du dépôt
contient ceux d'un champion antérieur (ROC AUC 0,8094, coût 108) : il n'a pas été régénéré.

### Performance par groupe

Tableaux générés par le script de l'étape 6.2 à partir de `reports/fairness_baseline.json`
(modèle v9, seuil 0,3182).

#### age

| Groupe | n | Défaut réel | Refus [IC 95 %] | TPR | FPR | Coût/demande |
|---|---|---|---|---|---|---|
| <25 | 39 | 49% | 69% [55% ; 83%] | 89% | 50% | 0.51 |
| >=25 | 161 | 25% | 56% [47% ; 63%] | 85% | 46% | 0.53 |

#### personal_status

| Groupe | n | Défaut réel | Refus [IC 95 %] | TPR | FPR | Coût/demande |
|---|---|---|---|---|---|---|
| female div/dep/mar | 61 | 33% | 70% [57% ; 80%] | 95% | 59% | 0.48 |
| male div/sep | 9 | 33% | 67% [33% ; 100%] | 100% | 50% | 0.33 |
| male mar/wid | 12 | 25% | 58% [25% ; 88%] | 67% | 56% | 0.83 |
| male single | 118 | 29% | 52% [42% ; 60%] | 82% | 39% | 0.53 |

#### foreign_worker

| Groupe | n | Défaut réel | Refus [IC 95 %] | TPR | FPR | Coût/demande |
|---|---|---|---|---|---|---|
| no | 6 | 17% | 33% [0% ; 84%] | 100% | 20% | 0.17 |
| yes | 194 | 30% | 59% [51% ; 66%] | 86% | 47% | 0.54 |

### Indicateurs d'équité

| Attribut | Écart de parité (refus) | Ratio d'acceptation (règle des 4/5) | Écart equalized odds |
|---|---|---|---|
| `age` | 0,133 | 0,698 (sous 0,8) | 0,042 |
| `personal_status` | 0,188 | 0,611 (sous 0,8) | 0,333 |
| `foreign_worker` | 0,259 | 0,611 (sous 0,8) | 0,274 |

Les trois attributs passent sous la règle des 4/5, mais seul `age` repose sur des effectifs
exploitables : voir la section 5.

## 5. Données d'évaluation

200 demandes (20 % du jeu, découpage aléatoire `random_state = 42`), dont 60 mauvais payeurs
(30 %). Effectifs par groupe : `age` 39 / 161 ; `personal_status` 61 / 9 / 12 / 118 ;
`foreign_worker` 6 / 194. **Limites statistiques** : trois groupes ont moins de 30 demandes
(`male div/sep`, `male mar/wid`, `foreign_worker = no`). Leurs taux n'ont aucune valeur
statistique : l'intervalle de confiance du refus de `foreign_worker = no` va de 0 % à 84 %. Une
absence d'écart mesuré n'est pas une preuve d'absence de discrimination pour ces groupes.

## 6. Données d'entraînement

- **Source** : Statlog German Credit Data (UCI, 1994), 1 000 demandes de crédit à la
  consommation d'une banque allemande, collectées entre 1973 et 1975. Licence CC BY 4.0.
- **Taille** : 800 demandes d'entraînement, dont 240 mauvais payeurs (30 %).
- **Représentativité** : une seule banque, un seul pays, il y a cinquante ans. Le modèle ne dit
  rien de la population actuelle.
- **Qualité des attributs sensibles** : la documentation du jeu corrigé « South German Credit »
  (UCI 522, Grömping 2019) signale des erreurs de codage dans la Statlog : le sexe ne peut pas
  être retrouvé à partir de `personal_status`. Les libellés `male …` / `female …` sont peut-être
  faux : les écarts mesurés selon cet attribut sont donc à lire avec prudence.

## 7. Analyse quantitative

**Disparités.** Les moins de 25 ans sont refusés à 69 % contre 56 %, alors que leur taux de
défaut réel est de 49 % contre 25 % : une partie de l'écart est expliquée par le risque, mais
leur taux de faux positifs est aussi un peu plus élevé (50 % contre 46 %), c'est-à-dire que des
bons payeurs jeunes sont refusés à tort. Pour `personal_status` et `foreign_worker`, les écarts
sont plus grands mais portés par des groupes de moins de 30 personnes : ils ne sont pas
concluants.

**Atténuation** (`reports/fairness_mitigated.txt`, attribut `age`, coût de référence 105) :

| Stratégie | Coût | Δ coût | Taux de refus | Écart de parité | Ratio d'acceptation | Écart EO | Attribut en production |
|---|---|---|---|---|---|---|---|
| Champion | 105 | — | 58 % | 0,133 | 0,70 | 0,042 | oui |
| Sans la colonne `age` | 111 | +5,7 % | 64 % | 0,154 | 0,60 | 0,094 | non |
| ThresholdOptimizer, objectif accuracy | 248 | +136,2 % | 7 % | 0,040 | 0,96 | 0,037 | oui |
| ThresholdOptimizer, objectif coût | 120 | +14,3 % | 60 % | 0,013 | 0,97 | 0,117 | oui |
| ExponentiatedGradient, objectif coût | 116 | +10,5 % | 64 % | 0,065 | 0,83 | 0,118 | non |

- Retirer la colonne **n'améliore rien** : le ratio d'acceptation baisse (0,60) parce que le
  groupe se devine par proxy (AUC 0,77).
- Le ThresholdOptimizer à l'objectif par défaut (accuracy) est inutilisable : il ne refuse
  presque plus personne (7 %) et le coût métier fait plus que doubler.
- Avec l'objectif coût, le ThresholdOptimizer atteint la parité (ratio 0,97) pour +14 % de coût
  mais dégrade l'écart equalized odds (0,117) ; ExponentiatedGradient atteint 0,83 pour +10,5 %.
- **Décision** : aucune atténuation n'est déployée dans ce prototype. Recommandation : un
  ré-entraînement sous contrainte (ExponentiatedGradient, qui n'utilise pas l'attribut en
  production) validé sur beaucoup plus de données avant tout usage réel.

**Robustesse de ces écarts** (mission du Lab 8, `reports/mission_m8_bootstrap.txt`, 500
rééchantillonnages du jeu de test, attribut `age`) : sur un seul tirage, le ratio d'acceptation du
champion est de 0,70, mais il varie de 0,37 à 0,97 (IC 95 %) selon les 39 jeunes tirés ; la
probabilité de passer sous la règle des 4/5 est de **70 %**. Avec le ThresholdOptimizer (objectif
coût, appris sur l'entraînement), le ratio médian monte à 0,86 [0,63 ; 0,99] et cette probabilité
tombe à **29 %**, pour un coût moyen de 120 au lieu de 105 (+14 %). Le risque est réduit, pas
éliminé : l'effectif des jeunes (39) reste trop petit pour conclure.

**SHAP** (`reports/shap_importance.json`, explainer linéaire, contributions en log-odds). Les
variables les plus influentes sont `checking_status` (0,534), `savings_status` (0,278),
`installment_commitment` (0,253), `credit_history` (0,247) et `purpose` (0,230). Rang des
attributs sensibles : `personal_status` 6ᵉ (0,229), `foreign_worker` 16ᵉ (0,042), `age` 17ᵉ (0,037).
Trois cas locaux (`reports/explanations_local.md`) : la demande 230 est refusée (P = 0,884) à cause
de `checking_status = <0` et `other_payment_plans = bank` ; la demande 160 est acceptée
(P = 0,032) ; la demande 807, **cas limite** (P = 0,318, seuil 0,3182), est acceptée mais
**bascule en refus** si l'on change seulement `age`, `personal_status` ou `foreign_worker` :
le test contrefactuel montre que, près du seuil, un attribut sensible peut décider seul.

## 8. Considérations éthiques

Les données reflètent une pratique bancaire des années 1970 : les écarts entre groupes peuvent
reproduire des biais historiques (accès au crédit des femmes, des jeunes, des travailleurs
étrangers) que le modèle apprendrait sans le savoir. L'usage direct d'`age`, de `personal_status`
et de `foreign_worker` peut constituer une **discrimination directe** ; leur effet à travers les
proxies (`housing`, `employment`, `duration`) une **discrimination indirecte**. Le coût social
des erreurs est asymétrique : un faux négatif coûte à la banque (5), mais un faux positif prive
une personne d'un crédit auquel elle avait droit. Avec le seuil de coût actuel, 46 % à 50 % des
bons payeurs sont refusés à tort : un tel taux est lourd à supporter pour les demandeurs.

## 9. Mises en garde et recommandations

**À ne pas faire** : déployer ce modèle sur de vraies demandes ; en faire la seule base d'un
refus ; ignorer les groupes de moins de 30 personnes parce que leurs chiffres « ont l'air bons » ;
considérer que retirer une colonne sensible règle le problème d'équité.
**Avant tout usage réel** : un jeu de données récent, représentatif et correctement codé ; un
jeu d'évaluation avec au moins 30 personnes par groupe ; une atténuation choisie et justifiée ;
une supervision humaine des refus avec droit à une explication (SHAP local) ; une analyse
d'impact sur les droits fondamentaux et une AIPD (voir le rapport de conformité).

## 10. Sécurité de la chaîne

- **Image durcie** (Trivy 0.75.0) : l'image du Lab 4 (`python:3.12-slim`) compte 274 CVE, dont 64
  HIGH et aucune CRITICAL (`reports/trivy_critical.txt`) ; 11 HIGH seulement ont un correctif
  disponible. L'image `scoring-api:1.0.0-distroless` (Docker Hardened Images, Python 3.12, sans
  shell, utilisateur `65532`) en compte 21 HIGH (20 côté Debian 13.8, dont `libc6`, et 1 côté
  Python), toujours aucune CRITICAL (`reports/trivy_distroless.txt`). La réduction est réelle mais
  pas totale.
- **ModelScan** : le pickle piégé est détecté (1 CRITICAL, `system` du module `posix`, code retour
  1) ; l'ONNX est ignoré car déclaratif (code 3) ; le modèle skops du Registry n'exige que
  `numpy.dtype` (`get_untrusted_types`).
- **RBAC** : `scoring-sa` n'a aucun jeton d'API monté (`automountServiceAccountToken: false`) et ne
  peut lire qu'un Secret nommé, `s3-credentials` (`can-i` : créer des pods `no`, lister les secrets
  `no`, lire ce secret `yes`, le lire dans le namespace `storage` `no`). Le passage de l'API de
  production sous cette identité est un commit dans `k8s/overlays/prod/kustomization.yaml`, déployé
  par Argo CD après la fusion de la pull request.
- **Secrets** : External Secrets Operator v2.11.0 recopie `s3-credentials` du namespace `storage`
  (le « coffre » simulé) dans `scoring` ; aucune valeur secrète n'est dans Git ; un Secret supprimé
  est recréé en moins de 10 s.

## 11. Cadre réglementaire

Déployé pour décider de vrais crédits, ce système serait un système d'IA **à haut risque**
(règlement (UE) 2024/1689, annexe III, point 5 b : évaluation de la solvabilité), avec des
obligations applicables à partir du 2 décembre 2027 d'après le report publié en juillet 2026.
Le RGPD s'applique déjà (article 22 : décision individuelle automatisée, droit à une intervention
humaine). Détail, checklist et preuves : `reports/compliance-ai-act.md`.
