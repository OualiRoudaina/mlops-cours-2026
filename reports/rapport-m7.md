# Rapport — Lab 7 : monitoring du modèle de scoring

## 1. Architecture déployée

L'API de scoring (FastAPI, `packaging/app/serve.py`) est instrumentée avec `prometheus-client` : elle expose `/metrics` et journalise chaque prédiction en JSON. Elle tourne comme InferenceService KServe `scoring-model` (namespace `scoring`), déployé par Argo CD depuis Git (overlay Kustomize ; le canary est décrit dans `canary.yaml`). Le staging est en scale-to-zero.

```text
 trafic ──> API scoring (révisions Knative stable + canary)
              │  /metrics (toutes les 15 s)            │ logs JSON (stdout)
              ▼                                        ▼
        PodMonitor scoring-api ──> Prometheus      Alloy ──> Loki
              │  label revision / isvc                        │
              ▼                                               ▼
   règles + alertes ──> Alertmanager ──> webhook      CronJob scoring-drift (15 min)
              ▲                                      Evidently : PSI vs train.csv
              │                                      │ métriques ──> Pushgateway ──> Prometheus
   Grafana (scoring-overview)                        └ rapport HTML ──> S3 (monitoring/drift-reports/)
   canary_analysis.py : compare stable/canary par révision, applique la décision par commit Git
```

La stack (kube-prometheus-stack, Pushgateway, Loki, Alloy) est installée par `make monitoring` dans le namespace `monitoring`. Le job de drift lit les 60 dernières minutes de demandes dans Loki (jusqu'à 5000) et les compare aux 800 lignes de `train.csv` (seuil PSI de 0,25 par variable).

## 2. Instrumentation et dashboard

| Métrique | Type | Labels | Question posée |
|---|---|---|---|
| `http_requests_total` | compteur | method, handler, code | Quel débit, quel taux d'erreurs 5xx ? |
| `ml_predictions_total` | compteur | model, outcome, version | Quelle part de décisions « bad » ? |
| `ml_prediction_score` | histogramme | — | La distribution des scores a-t-elle changé ? |
| `ml_inference_latency_seconds` | histogramme | — | Quelle latence P95 ? |
| `ml_predictions_by_group_total` | compteur | attribute, group, outcome | Les décisions diffèrent-elles selon age, personal_status, foreign_worker ? |
| `ml_model_info` | jauge | api_version, model_version, threshold | Quelle version sert en ce moment ? |

En charge normale (20 requêtes/s), j'ai mesuré : environ 19,9 req/s sur `/predict`, latence P95 de 4,8 ms, et environ 58 % de décisions « bad » (8,3 acceptations et 11,6 refus par seconde). Le dashboard `scoring-overview` (rangées SLO, modèle, drift, infra, logs) est versionné dans `monitoring/dashboards` et chargé par la ConfigMap `scoring-dashboards` (label `grafana_dashboard=1`) ; l'API de Grafana le liste et le fichier est présent dans le dossier du sidecar.


Captures : `reports/m7/dashboard-normal.png` (charge normale) et `reports/m7/dashboard-drift.png` (période du drift).

Remarque : le contrôle `make check-m7` teste ce dashboard avec `test -f` exécuté dans le conteneur `grafana`. L'image de Grafana déployée ne contient pas `test` (ni `ls`), donc ce contrôle échoue quel que soit l'état réel du dashboard, qui est chargé comme montré ci-dessus.

## 3. Alertes

| Alerte | Condition | Sévérité | Runbook |
|---|---|---|---|
| ScoringHighLatency | P95 > 200 ms pendant 5 min | warning | `monitoring/runbooks.md#scoringhighlatency` |
| ScoringErrorBudgetBurn | budget d'erreur du SLO 99,5 % brûlé 14,4× trop vite (1 h et 5 min) ou 6× (6 h et 30 min), pendant 2 min | critical | `monitoring/runbooks.md#scoringerrorbudgetburn` |
| ScoringDataDrift | `ml_drift_detected == 1` pendant 5 min (une alerte par variable) | warning | `monitoring/runbooks.md#scoringdatadrift` |
| ScoringPositiveRateShift | écart > 10 points entre le taux de refus des 5 dernières minutes et celui des 6 dernières heures | warning | `monitoring/runbooks.md#scoringpositiverateshift` |
| ScoringNoReplicaAvailable | aucun pod de scoring disponible pendant 2 min | critical | `monitoring/runbooks.md#scoringnoreplicaavailable` |
| ScoringDriftJobStale | aucune publication du job de drift depuis 45 min | warning | `monitoring/runbooks.md#scoringdriftjobstale` |

Pourquoi un burn rate plutôt qu'un seuil brut sur le taux d'erreur ? Un seuil brut se déclenche sur un pic bref et sans conséquence, et ne voit pas une fuite lente qui épuise pourtant le budget d'erreur. Le burn rate mesure la vitesse à laquelle le budget (0,5 %) est consommé. Avec deux fenêtres (une longue pour être significatif, une courte pour s'arrêter dès que le problème disparaît), on obtient moins de faux positifs et une détection des dégradations lentes comme des pannes rapides.

## 4. Démo drift → alerte → ré-entraînement

Horaires en UTC, le 20 décembre 2026 (relevés dans les journaux des jobs et dans l'historique Prometheus).

| Heure | Événement |
|---|---|
| 17:00 | Job de drift sur trafic normal : 0/20 variables en dérive, PSI maximal 0,145 (`credit_amount`) |
| avant 17:08 | Début du trafic dérivé (`age` × 0,6, `credit_amount` × 2,5), heure exacte non relevée |
| 17:08 | Job manuel : 2/20 variables en dérive, `age` PSI 1,349 et `credit_amount` PSI 0,505 (seuil 0,25) |
| 17:10 – 17:14 | `ScoringDataDrift` en Pending pour `age` et `credit_amount` |
| 17:15 | `ScoringDataDrift` en Firing pour `age` et `credit_amount` |
| 17:15 | Notification : non constatée pendant la démo (secret `slack-webhook` encore à sa valeur par défaut) ; corrigée, puis vérifiée par des alertes de test à 22:29 UTC, routées vers `slack-ml` (route `team=ml-platform`) et reçues sur webhook.site |
| — | Ré-entraînement (webhook CT, étape 9.4) : non réalisé |

Les PSI sont plus faibles que dans l'énoncé, car la fenêtre de 5000 demandes mélange encore du trafic normal et du trafic dérivé. `ScoringPositiveRateShift` ne s'est pas déclenchée. Ce qui a empêché l'étape 9.4 : la VM dispose de 8 Go de RAM sur un poste de 15 Go déjà occupé à 13 Go, ce qui ne laisse pas la place de relancer Kubeflow à côté de la stack de monitoring ; le S3 (SeaweedFS) n'était pas joignable depuis la VM sans `make pf` ; et le `.env` ne contient pas les variables `CT_*` attendues par le webhook.

## 5. Analyse du canary

Canary analysé : image `2.1.15` (révision `00017`, 10 % du trafic) face à la stable `2.1.17` (révision `00016`), fenêtre de 5 minutes. Ce canary est l'image précédente, faute de nouvelle image disponible ce jour-là : il démontre le mécanisme, ce n'est pas une vraie release.

| Garde-fou | Résultat | Détail |
|---|---|---|
| observabilité | PASS | métriques du canary scrapées (up = 1) |
| volume | PASS | stable 5341 / canary 627 requêtes (minimum 100) |
| erreurs | PASS | 5xx canary 0,00 % (stable 0,00 %, max 1 %) |
| latence | PASS | P95 4,8 ms des deux côtés (max 30 ms) |
| scores | PASS | PSI 0,037 (max 0,25) |
| décisions | PASS | refus 57,4 % vs 57,8 % (écart −0,4 point, max ±10) |

Décision : CONTINUE vers 50 %. Un premier canary sain (`2.1.17` face à `2.1.15`) avait aussi passé les six garde-fous (volume 4598 / 384, PSI 0,066, écart +1,6 point) et a été poussé 10 % → 50 % → 100 % par trois commits Git (`00ab6de`, `9202b67`, `4fdff3b`).

Canary défectueux : l'image `2.0.0` du Lab 5 n'a jamais démarré dans ce cluster (révisions `00011` et `00013` en `Ready=False`, « container exited with no error »). Knative a donc continué à servir `2.1.17` et aucun utilisateur n'a été touché. En revanche, le script d'analyse, ne trouvant pas de révision canary, a comparé la stable avec elle-même et a répondu CONTINUE au lieu de ROLLBACK ; l'image `2.0.0` a même été décrite à 100 % dans Git pendant un moment. C'est une limite réelle de l'outil, que la section suivante propose de corriger.

## 6. Améliorations à prévoir

- Faire échouer l'analyse du canary quand la révision canary est absente, non prête, ou identique à la stable, pour obtenir un ROLLBACK au lieu d'un CONTINUE (cas rencontré avec `2.0.0`).
- Allonger les fenêtres : `for` de 30 minutes ou plus pour `ScoringDataDrift` en production, et fenêtres de burn rate adaptées au trafic réel.
- Automatiser le ré-entraînement par le webhook CT, avec une porte de qualité avant promotion, et l'exécuter réellement sur un environnement dimensionné (étape 9.4 non réalisée ici).
- Mesurer la vraie performance du modèle avec des labels retardés (défauts de paiement constatés), au lieu de se limiter au drift et à la distribution des décisions.
- Persister les données de Prometheus et de Loki (volumes), pour ne pas perdre l'historique à chaque coupure.
- Des dashboards par équipe (produit, risque, plateforme) et un contrôle du dashboard compatible avec l'image de Grafana déployée.
