# Rapport — Lab 5 : serving avec KServe

Binôme : Nour Ghouil et Roudaina Ouali · Dataset : german-credit · Modèle : scoring-model v7 (champion du binôme) · Seuil de décision servi : 0,3182

## 1. Résumé

Le modèle de scoring est déployé dans un InferenceService KServe en mode Knative, derrière la passerelle Kourier sur http://localhost:30080. L'autoscaler KPA adapte le service de 0 à 5 pods selon le débit, avec une cible de 200 requêtes par seconde et par pod.

L'image scoring-api:2.0.0 a d'abord été déployée en canary avec 10 % du trafic, contre 90 % pour la version 1.0.0. Après validation, la version 2.0.0 a été promue et sert désormais 100 % du trafic.

L'image sert le modèle v7 du binôme avec un seuil de décision de 0,3182. Le registre MLflow local de Roudaina contient aussi un champion v8, qui n'est pas embarqué dans l'image déployée. Le seuil est identique des deux côtés.

## 2. Benchmark de latence

Mesures issues de la commande `uv run python serving/locust_report.py` (requêtes /predict seulement).

| Run | Requêtes | RPS | P50 (ms) | P95 (ms) | P99 (ms) | Erreurs (%) |
|---|---:|---:|---:|---:|---:|---:|
| run_100 | 44051 | 372,1 | 33 | 210 | 350 | 0,00 |
| run_500 | 90150 | 507,9 | 700 | 1300 | 1800 | 0,02 |
| run_1000 | 84726 | 469,9 | 1700 | 2900 | 5300 | 0,01 |

Point de saturation : le débit maximal observé est de 507,9 requêtes par seconde, au run à 500 utilisateurs. Avec 5 fois plus d'utilisateurs que le run 100, le débit n'augmente que de 36 % alors que le P50 est multiplié par 21. Entre 500 et 1 000 utilisateurs, le débit redescend à 469,9 RPS et le P99 passe de 1,8 à 5,3 secondes. Les requêtes supplémentaires attendent dans la file au lieu de produire du débit : c'est la signature de la saturation.

Le service ne s'effondre pas : le taux d'erreur reste inférieur à 0,02 %. Les erreurs sont des réponses HTTP 502 (Bad Gateway) isolées. Locust n'a pas signalé de CPU supérieur à 90 %, donc le générateur de charge n'est probablement pas le goulot. C'est une hypothèse, non vérifiée par une mesure séparée.

Conditions des runs : le PC hôte s'est éteint plusieurs fois sous charge. Les runs 500 et 1000 ont tourné avec mlops-lab-worker2 écarté (kubectl cordon), après des arrêts brutaux de l'hôte. Les nœuds kind partagent les 4 vCPU de la VM : écarter un nœud ne retire donc pas de CPU, mais tous les pods se sont placés sur mlops-lab-worker. Le run 100 a été fait avant l'incident, avec les deux workers. Le CPU n'a pas été mesuré pendant les runs : l'hypothèse d'une saturation du CPU de la VM, partagé avec Locust, n'est pas vérifiée. Le fichier HTML du run 1000 est vide à cause d'une coupure SSH en fin de run ; les CSV sont complets.

## 3. Scale-up observé

Le nombre maximal de pods, le CPU moyen et le temps de montée n'ont pas été conservés, à cause des coupures de session pendant les tests. Ces valeurs ne sont pas remplacées par les chiffres théoriques du README.

| Run | Pods maximum observés | CPU moyen par pod | Temps de scale-up |
|---|---|---|---|
| run_100 | Mesure non conservée | Mesure non conservée | Mesure non conservée |
| run_500 | Mesure non conservée | Mesure non conservée | Mesure non conservée |
| run_1000 | Mesure non conservée | Mesure non conservée | Mesure non conservée |

Configuration de l'autoscaling :

- minReplicas: 0 et maxReplicas: 5
- scaleMetric: rps avec scaleTarget: 200
- fenêtre de 60 secondes, délai de réduction de 30 secondes

Scale-to-zero : le pod a bien disparu après une période sans trafic. Le premier appel suivant a répondu en 2,641 secondes (démarrage à froid), contre 0,004 seconde pour l'appel suivant avec le pod chaud. Le délai exact avant le passage à zéro n'a pas été chronométré.

L'autoscaling a permis de continuer à répondre sous forte charge, sans empêcher la saturation. La limite de cinq répliques a plafonné la capacité ; la cause exacte de la saturation n'a pas été mesurée.

## 4. Analyse du canary

La version 2.0.0 a été déployée avec 90 % du trafic vers la version 1.0.0, 10 % vers la version 2.0.0, et une réplique minimale par révision pendant le canary.

La répartition a été mesurée sur 200 appels à /metadata (la route /version n'existe pas dans l'image 1.0.0). Le résultat se situait dans la plage jugée normale par le lab, soit 12 à 28 réponses de la v2 sur 200.

Ce comportement est cohérent avec un tirage aléatoire : chaque requête a 10 % de chances d'aller vers la v2. On attend 20 réponses v2 sur 200, avec un écart type d'environ 4 (racine de 200 × 0,1 × 0,9). Une répartition exacte de 180/20 n'est donc pas attendue à chaque essai.

Les adresses dédiées ont permis de tester chaque révision séparément : latest- répondait en version 2.0.0 et prev- en version 1.0.0.

Décision : promotion à 100 % avec canaryTrafficPercent: 100. La v2 embarque le même modèle (v7) et le même seuil (0,3182) que la v1, seule la route /version a été ajoutée, et ses routes répondaient correctement. Après la promotion, 20 appels sur 20 ont été servis par la version 2.0.0. La révision 00003 est restée active et la révision 00002 est descendue à zéro pod, tout en restant disponible pour un retour arrière.

Limite : la décision a été prise à la main, sans mesure automatique du taux d'erreur, de la latence ou de la distribution des scores. Le kubectl patch éloigne aussi l'état du cluster de ce qui est enregistré dans Git.

## 5. Points d'amélioration

### Autoscaling piloté par une file d'attente, pas seulement le RPS

L'essai scaleTarget: 100 (mission autonome) n'a rien changé au P95 : la cible RPS ne capture pas la vraie cause de la latence sous charge. KEDA, avec une métrique Prometheus sur la profondeur de la file d'attente ou la concurrence réelle par pod, déclencherait le scale-up sur le signal qui compte. Preuve : rejouer le run 1000 avec un ScaledObject KEDA sur cette métrique, comparer le délai avant l'apparition du 2e pod.

### Batching dynamique côté serveur

Le bonus batch de l'étape 6 montre qu'un lot de 50 requêtes multiplie le débit par prédiction sans alourdir beaucoup la latence. Le batcher natif de KServe (spec.predictor.batcher) regrouperait les requêtes /predict côté serveur, sans dépendre du client. Preuve : activer ce batcher, comparer le débit maximal au run 1000 à P95 égal ou meilleur.

### Quantifier le modèle pour réduire le coût CPU par prédiction

L'essai containerConcurrency: 10 a saturé en erreurs 503 avec seulement 50 requêtes simultanées admises : chaque prédiction coûte plus de CPU que prévu sur un worker partagé. Quantifier le modèle ONNX en INT8 (extension onnx-quantifie) réduirait ce coût et permettrait une concurrence plus haute sans rejet. Preuve : mesurer le temps d'inférence ONNX seul avant/après quantification sur 1000 prédictions, puis rejouer l'essai containerConcurrency: 10 avec le modèle quantifié.

### Formaliser un SLO et un budget d'erreur

La comparaison des runs (étape 6) et la décision de promotion du canary (étape 7) ont été faites au jugé, sans objectif écrit au préalable. Un SLO explicite (par exemple P95 < 1000 ms et moins de 0,1 % d'erreurs sur une fenêtre glissante de 5 minutes), avec un budget d'erreur suivi dans le temps, rendrait ces décisions objectives. Preuve : calculer le budget d'erreur consommé par les 3 runs de l'étape 6 selon ce SLO, montrer qu'il aurait bloqué la configuration containerConcurrency: 10 avant de la tester en charge réelle.

### Tolérance à la panne d'un nœud

Le nœud mlops-lab-worker2 est resté en CrashLoopBackOff après plusieurs arrêts brutaux de l'hôte pendant ce lab, et tous les tests de charge ont tourné sur le seul worker restant. Un podAntiAffinity répartirait les répliques sur des nœuds différents, pour qu'une panne de nœud ne retire pas toute la capacité de scale d'un coup. Preuve : reproduire l'incident avec l'anti-affinité activée et vérifier que le service garde au moins la moitié de sa capacité, au lieu de tomber à zéro pod utilisable.

