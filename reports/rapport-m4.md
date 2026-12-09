# Rapport — Lab 4 : packaging du modèle

Binôme : OualiRoudaina et Ghouil Nour · Dataset : german-credit · Modèle : `scoring-model` v7 (alias `champion`) · Date : 09/12/2026
Machine : PC Windows 11 (AMD Ryzen 5 7430U), VM VirtualBox de 6 vCPU et 12 Go.

## 1. Comparatif des tailles

| Image | Taille | CVE HIGH + CRITICAL |
|---|---|---|
| `scoring-api:naive` | 2,19 Go | 484 (478 HIGH, 6 CRITICAL) |
| `scoring-api:optimized` | 535 Mo | 54 (54 HIGH, 0 CRITICAL) |
| `scoring-api:bentoml` | 1,41 Go | 117 (116 HIGH, 1 CRITICAL) |

Sécurité de l'image : `naive` tourne en `root` (`uid=0`) et embarque le `.env` du dépôt (lu avec `docker run … cat .env`). `optimized` tourne en `uid=10001(ml)`, état de santé `healthy`, labels MLflow présents (`mlflow.model_version=7`). `bentoml` tourne en utilisateur non-root `bentoml`.

Deux façons de mesurer la taille donnent des valeurs différentes. Les chiffres du tableau viennent de `docker images` (535 Mo pour `optimized`). Le script de vérification du lab (`make check-m4`) lit `docker image inspect` et mesure 125 Mo pour la même image, sous le seuil de 500 Mo : ce contrôle est passé. Nous n'avons pas déterminé laquelle des deux valeurs correspond au poids réel sur disque ; elles ne sont pas comparables entre elles, mais l'ordre entre les trois images reste le même.

Par rapport aux valeurs annoncées par le lab (environ 1,3 à 1,6 Go pour `naive`, environ 330 Mo pour `optimized`, environ 500 Mo pour `bentoml`), nos chiffres `docker images` sont plus élevés. Nous n'avons pas cherché la cause : la couche `/deps` pèse 276 Mo au lieu des 206 Mo annoncés (dont `pandas` 75 Mo au lieu de 45 Mo). Les Dockerfiles sont ceux du lab, non modifiés.

## 2. Comparatif des latences

Mesuré sur la VM : 1000 appels par backend après 10 appels de chauffe, x86_64, Python 3.12.3.

| Backend | P50 (ms) | P95 (ms) | P99 (ms) |
|---|---|---|---|
| sklearn_pipeline | 10,458 | 17,644 | 34,515 |
| onnx_python | 0,147 | 0,513 | 0,947 |
| onnx_batch_100 | 0,738 | 1,384 | 2,434 |

ONNX est 71,2 fois plus rapide que scikit-learn sur une ligne (P50). Les valeurs absolues sont plus hautes que celles du lab (4,1 ms pour scikit-learn) parce que la VM tourne sous charge ; le rapport entre les deux backends reste cohérent avec les 50 à 60 fois annoncés.

Test de charge Locust (100 utilisateurs, 30 s, conteneur `optimized`) : 4 653 requêtes, 0 échec, 163 requêtes/s, médiane 280 ms, P95 610 ms. C'est en dessous de la fourchette du lab (quelques centaines à 1 000 req/s), sans échec. L'API n'a qu'un worker uvicorn et la VM était chargée.

Vérification ONNX contre scikit-learn : 200 lignes, écart maximal 8,73·10⁻⁸ sur les probabilités, mêmes décisions à 100 % au seuil 0,318. Le service BentoML renvoie la même probabilité à 4·10⁻⁹ près et répond 400 (et non 422) sur une requête invalide.

## 3. Interprétation

- **Pourquoi l'image optimisée est plus petite.** Elle part de `python:3.12-slim` au lieu de `python:3.12` (pas de compilateurs ni d'outils Debian inutiles), utilise deux stages (seul `/deps` est copié dans l'image finale), n'installe que les sept dépendances de serving (pas de MLflow, scikit-learn ni skl2onnx) et copie seulement les fichiers d'une liste blanche (`.dockerignore`) : ni `.git`, ni `data/`, ni `.env`.
- **Pourquoi ONNX est plus rapide que scikit-learn.** Pour une seule ligne, le temps du pipeline scikit-learn est dominé par son surcoût fixe : validation du DataFrame, sélection des colonnes par nom, un appel Python par transformateur. ONNX Runtime exécute un graphe déjà compilé, sans ce surcoût. Le prétraitement est inclus dans le graphe, donc aucun code n'est dupliqué entre entraînement et serving.
- **Ce que montrent les scans.** Trivy : l'image `naive` a environ neuf fois plus de CVE HIGH+CRITICAL que `optimized`, à cause des paquets Debian inutiles ; `bentoml` est entre les deux et contient 1 CRITICAL. ModelScan ne lit pas l'ONNX (« 1 fichier ignoré », pas d'analyse) : il est sûr par construction, car c'est un graphe déclaratif sans code. Sur les pickles de démonstration, il détecte bien 1 problème CRITICAL (`os.system`, module `posix`) dans `malicious.pkl` et laisse passer `model.pkl`. Le modèle du Registry est un `model.skops` : ModelScan l'ignore, et skops liste un seul type à instancier, `numpy.dtype`. ModelScan affiche aussi une erreur interne lors de ce scan (`numpy.lib.format has no attribute _check_version`), incompatibilité avec numpy 2.5 que le lab ne mentionne pas. Le scan reste sans conséquence ici, mais ModelScan n'a donc pas pleinement analysé ce dossier.

## 4. Choix recommandé

L'image `scoring-api:optimized` (FastAPI + ONNX Runtime). Elle est la plus petite, la moins exposée aux CVE (aucune CRITICAL), tourne en non-root, démarre sans accès à MLflow, et son modèle (ONNX) ne peut pas exécuter de code au chargement. Elle est aussi la plus rapide en inférence. L'image est immuable : une image correspond à une version du modèle, ce qui rend le rollback du Lab 5 simple. BentoML apporte une API et un packaging prêts à l'emploi, mais son modèle est un pickle (`saved_model.pkl`) et son image est plus lourde.

## 5. Pistes d'amélioration

- Quantization INT8 du modèle ONNX pour réduire encore la latence.
- Image distroless ou `python:3.12-slim` épinglée par empreinte, pour réduire les CVE et rendre le build reproductible.
- Précharger le modèle dans un Init Container, ou le monter depuis un volume, pour éviter de reconstruire l'image à chaque nouveau modèle.
- Plusieurs workers uvicorn (ou autoscaling au Lab 5) pour absorber la charge : la latence P95 de Locust vient surtout de la file d'attente de l'unique worker.
- Intégrer Trivy et ModelScan à la CI du Module 6, avec échec du build sur une CVE CRITICAL.

## Limites et écarts

- Le test dans le cluster (étape 8.4, optionnelle) n'a pas été fait : nous avons arrêté les nœuds kind et Airflow de la VM, qui la saturaient. Les étapes 8.1 à 8.3 ont été faites : push, suppression locale, pull depuis `localhost:5001`, `/health` répond `ok`.
- Pour tester le service BentoML, il a fallu l'écouter sur `127.0.0.1` (`--host 127.0.0.1`), car le port 3000 est déjà réservé sur l'IP de la VM par un `socat` de l'infrastructure Vagrant.
- La VM a été instable pendant ce lab (blocages du noyau sous VirtualBox après une mise à jour de Windows). Pour la stabiliser, nous avons désactivé les « grandes pages » (`largepages off`) dans la configuration VirtualBox. Cela n'affecte pas les mesures de taille, de CVE ni de latence relative, mais explique en partie les débits de Locust.
- Les pickles de démonstration (`packaging/scan-demo/*.pkl`) ne sont pas commités, comme le demande le lab.
