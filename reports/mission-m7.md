# Mission autonome M7 : un incident invisible

Binôme : Nour Ghouil et Roudaina Ouali. Les fichiers de preuve sont dans `mission-m7/`
(règle : `alert-no-traffic.yaml`, runbook : `runbook.md`, sorties : `preuves/`).

## 1. Le problème

Quand le trafic vers `/predict` tombe à zéro (client amont arrêté ou coupé), l'API reste saine :
aucune erreur 5xx, aucune latence anormale, et aucune des 6 alertes existantes ne se déclenche.
Le service ne sert plus personne sans que personne ne soit prévenu.

## 2. La démarche

**Premier scénario abandonné : un groupe sensible reçoit plus de refus.** Nous avons écrit une
règle `ScoringGroupRejectionShift` (taux de refus d'un groupe sur 10 min comparé à ses 6 dernières
heures). Le seuil a été calibré sur des mesures : écart maximal en trafic normal 0,044
(`foreign_worker=no`), écart pendant l'incident 0,113 à 0,134, d'où un seuil à 0,10.
Mais l'incident n'est jamais resté silencieux :
- essai A (23:37 UTC) : un flux dérivé à 2 req/s (~10 % du trafic) fait sonner le job de drift
  (PSI `foreign_worker` 0,545, `credit_amount` 0,378, seuil 0,25) ;
- essai B (23:44) : `ScoringDataDrift` passe en firing ;
- essais C et D : mesures invalides, le trafic normal s'était arrêté (`foreign_worker=yes` à `nan`),
  et un groupe sans rapport (`male div/sep`) montrait un écart de 0,172.
Un incident partiel sur un groupe est difficile à rendre invisible du drift avec ces données,
et la calibration demandait des heures. Les essais sont conservés dans
`mission-m7/essais-groupe-sensible/`.

**Scénario retenu : le trafic tombe à zéro.** Plus simple à provoquer et à prouver.
Règle `ScoringNoTraffic` : `sum(rate(http_requests_total{handler="/predict"}[5m])) < 0,05`,
`for: 5m`, avec `or vector(0)` car la série disparaît sans trafic (sans cela, la requête ne
renvoie rien et l'alerte ne se déclenche jamais). Labels `severity: warning, team: ml-platform`
pour être routée vers `slack-ml`. La règle est dans une `PrometheusRule` séparée (groupe
`scoring.mission`), ce qui laisse intact le groupe `scoring.alerts` vérifié par `make check-m7`.

**Difficultés rencontrées :**
- le trafic de test tournait à environ 8 req/s au lieu de 20 après le redémarrage de la VM
  (suffisant, le seuil de la règle est 0,05) ;
- une coupure de la session SSH a arrêté le trafic malgré `nohup` : l'alerte est repassée en
  `pending` (11:53 à 11:55) sans atteindre `firing`, puis le trafic a été relancé avec `setsid` ;
- une première mesure de résolution, prise 10 s après la reprise, était trop précoce (le RPS est
  calculé sur 5 min et Prometheus scrape toutes les 15 s) : conservée dans `preuves/` à titre d'essai.

## 3. La preuve

Horaires en UTC, le 21 décembre 2026.

| Heure | Événement | Fichier |
|---|---|---|
| 11:01 | Avant : RPS `/predict` = 8,3 req/s | `preuves/01a-avant-rps.txt` |
| 11:02 | Avant : aucune alerte `Scoring*`, job de drift 0/20 variables en dérive | `01-avant-alertes.txt`, `02-avant-job-drift.txt` |
| 11:04:40 | Incident : arrêt du trafic | `03-debut-incident.txt` |
| 11:11:35 | Silence : RPS = 0 et `ALERTS` vide (`"result": []`), aucune des 6 alertes ne sonne | `05-pendant-rps-zero.txt`, `06-pendant-aucune-alerte.txt` |
| 11:13:04 | Détection ajoutée : `kubectl apply -f mission-m7/alert-no-traffic.yaml` | `08-apply.txt` |
| 11:15 à 11:19 | `ScoringNoTraffic` en pending | `09-alerte-pending-firing.txt`, `12-historique-alerte.txt` |
| 11:20 à 11:45 | `ScoringNoTraffic` en firing | idem |
| 11:45 | Première reprise du trafic : le firing s'arrête | `10-reprise-trafic.txt` |
| 11:53 à 11:55 | Rechute en pending (le trafic s'était arrêté avec la session SSH), sans firing | `12-historique-alerte.txt` |
| 11:54:59 | Nouvelle reprise du trafic | `10-reprise-trafic.txt` |
| 11:59:36 | Résolution : `ALERTS` vide, RPS = 18,2 req/s | `11-alerte-resolue.txt`, `11b-rps-reprise.txt` |

Notification webhook.site : [FIRING] et [RESOLVED] non retrouvées dans l'historique de webhook.site (alertes visibles dans Prometheus, voir preuves/12-historique-alerte.txt).

## 4. Les limites

- Un arrêt volontaire du trafic (nuit, week-end, maintenance) déclenche l'alerte : il faut un silence planifié ou une plage horaire.
- La règle ne distingue pas un client arrêté d'un routage cassé (passerelle, DNS) : le runbook donne les vérifications.
- Le seuil (0,05 req/s) et la durée (5 min) ont été fixés sur un trafic de test, pas sur un trafic réel ; pour un service à faible trafic, la règle donnerait des faux positifs.
- Le délai de détection est d'au moins 5 min (fenêtre de la règle) plus 5 min (`for`) ; la notification de résolution arrive avec le `groupInterval` de 5 min d'Alertmanager.
- Le scénario du groupe sensible (biais sur une sous-population) reste couvert uniquement par le drift et le taux global, pas par une alerte dédiée.
