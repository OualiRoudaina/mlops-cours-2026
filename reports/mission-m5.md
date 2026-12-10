# Mission autonome - Lab 5 : mieux tenir la charge

Binôme : Nour Ghouil et Roudaina Ouali

## 1. Le problème

Au run le plus chargé (1000 utilisateurs, 3 minutes), le service est saturé : 469,9 requêtes/s, P95 à 2900 ms, P99 à 5300 ms, et 8 requêtes en erreur (0,01 %).

Notre hypothèse de départ : avec scaleTarget=200, l'autoscaler crée les pods trop tard et les requêtes font la queue. Les essais suggèrent plutôt que la limite vient du CPU de la VM, partagé entre les pods et Locust, et du nombre de requêtes admises en même temps par chaque pod (hypothèse, non prouvée par une mesure directe du CPU).

Objectif de la mission : réduire le P95 ou le taux d'erreur d'au moins 25 %, à charge égale, sans changer de machine.

## 2. La démarche

Charge identique pour tous les essais : 1000 utilisateurs, montée de 100 utilisateurs/s, 3 minutes, POST /predict, image scoring-api:2.0.0, maxReplicas=5, un seul worker utilisable (mlops-lab-worker2 écarté). Un seul paramètre change entre deux essais.

Référence : scaleMetric=rps, scaleTarget=200, pas de containerConcurrency. Source : reports/m5/run_1000_stats.csv.

Essai 1 - scaleTarget 200 -> 100 (serving/scoring-isvc-mission.yaml).
Hypothèse : des pods créés plus tôt réduisent la file d'attente et le P95.
Résultat : P95 inchangé (2900 ms), P99 pire (5300 -> 6300 ms), débit légèrement meilleur (499 req/s). Le retard de scale-up n'est donc pas le facteur principal. Hypothèse réfutée.

Essai 2 - scaleTarget remis à 200, ajout de containerConcurrency=10 (serving/scoring-isvc-mission2.yaml).
Hypothèse : limiter les requêtes simultanées par pod réduit la contention CPU et la latence.
Résultat : P95 à 2400 ms (-17 %), mais 10674 réponses HTTP 503 (9,29 %). Avec 5 pods, la capacité n'est que de 50 requêtes simultanées : la limite est trop basse. Essai rejeté.

Essai 3 - containerConcurrency 10 -> 50 (serving/scoring-isvc-mission3.yaml), le reste identique à l'essai 2.
Résultat : 0 erreur, P99 à 3800 ms (-28,3 %), P95 à 2800 ms (-3,4 %).

## 3. La preuve

Commande Locust commune (seul le préfixe --csv change) :

    uv run locust -f serving/locustfile.py --host http://localhost:30080 --users 1000 --spawn-rate 100 --run-time 3m --headless --csv=reports/m5/mission/<essai>

Résultats (sortie de uv run python serving/locust_report.py) :

| Configuration | Requêtes | RPS | P50 (ms) | P95 (ms) | P99 (ms) | Erreurs |
|---|---:|---:|---:|---:|---:|---:|
| Référence (scaleTarget 200) | 84726 | 469,9 | 1700 | 2900 | 5300 | 0,01 % (8) |
| Essai 1 (scaleTarget 100) | 89793 | 498,8 | 1600 | 2900 | 6300 | 0,01 % |
| Essai 2 (containerConcurrency 10) | 114926 | 637,9 | 1100 | 2400 | 5000 | 9,29 % (10674) |
| Essai 3 (containerConcurrency 50) | 83281 | 465,3 | 1900 | 2800 | 3800 | 0,00 % (0) |

Cause des erreurs de l'essai 2 (reports/m5/mission/essai2_failures.csv) : 10674 réponses HTTP 503 Service Unavailable.

Calculs (référence -> essai 3) :

    P95 : (2900 - 2800) / 2900 = 3,4 % de baisse (objectif de 25 % non atteint)
    Erreurs : (8 - 0) / 8 = 100 % de baisse (objectif de 25 % atteint)
    P99 : (5300 - 3800) / 5300 = 28,3 % de baisse (en complément)

Configuration retenue : containerConcurrency=50. Elle supprime les erreurs observées et réduit la latence de queue, mais ne réduit le P95 que de 3,4 %.

Coût : le P50 monte de 1700 à 1900 ms et le débit moyen ne progresse pas. Aucune ressource supplémentaire n'est demandée (mêmes requests/limits, même maxReplicas). Le démarrage à froid reste d'environ 2,6 s (minReplicas=0 inchangé).

## 4. Les limites

- La référence ne compte que 8 erreurs sur 84726 requêtes : passer à 0 satisfait l'objectif de 25 %, mais c'est un écart très faible, qui peut relever du hasard. Il faudrait plusieurs répétitions pour conclure.
- Les runs 500 et 1000 ont tourné avec mlops-lab-worker2 écarté (kubectl cordon), après des arrêts brutaux de l'hôte. Les nœuds kind partagent les 4 vCPU de la VM : écarter un nœud ne retire donc pas de CPU, mais tous les pods se sont placés sur mlops-lab-worker. Le run 100 a été fait avant l'incident, avec les deux workers. Le CPU n'a pas été mesuré pendant les runs : l'hypothèse d'une saturation du CPU de la VM, partagé avec Locust, n'est pas vérifiée.
- Chaque configuration a été mesurée une seule fois ; la charge du PC et du cluster a pu varier entre les runs.
- containerConcurrency=10 baisse la latence des requêtes acceptées mais rejette 9,29 % des requêtes : une limite trop basse déplace le problème de la latence vers la disponibilité.
- Le gain principal se voit sur le P99 et les erreurs, pas sur le P95 (-3,4 %). Le P50 se dégrade légèrement.
- Le CPU n'a pas été mesuré pendant les essais (moniteur non utilisé) : l'explication par la contention CPU reste une hypothèse.
- Une validation solide demanderait au moins 3 répétitions par configuration et la comparaison des médianes de P95, P99 et taux d'erreur.
