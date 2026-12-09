# Mission autonome — Lab 4 : une image encore plus légère

Binôme : Ouali Roudaina et Nour Ghouil

## 1. Le problème

Presque tout le poids de l'image vient des dépendances Python (`/deps` : 264 Mo sur 276 Mo de couche), dont
des paquets que l'API n'utilise pas : **pandas** (75 Mo, importé seulement par habitude en tête de
`src/dataset_config.py`) et les extras de `uvicorn[standard]` (uvloop, httptools, watchfiles, websockets).
En les retirant, l'image passe de 535 Mo à 352 Mo (**−34 %**), sans changer les réponses.

## 2. La démarche

1. **Mesurer.** `docker history` de l'image de départ : la couche `COPY /deps` pèse 276 Mo, l'image de base
   python:3.12-slim 41 Mo, le code et le modèle moins de 0,1 Mo. Puis `du -sm` dans `/deps` :
   pandas 75, onnxruntime 67, numpy 43 + 27 (`numpy.libs`), uvloop 17, pydantic_core 5, le reste ≤ 4.
   Les leviers sont donc dans les dépendances, pas dans les couches de code.
2. **Ce qui est incompressible** : onnxruntime (le moteur d'inférence) et numpy (entrée/sortie du graphe).
3. **Pandas : pourquoi est-il là ?** `serve.py` utilise déjà numpy (son docstring le dit). Mais il importe
   `src/dataset_config.py`, qui fait `import pandas as pd` en tête de fichier, alors que `pd` ne sert qu'à
   trois méthodes d'entraînement/équité (`groups`, `sensitive_frame`, `read_xy`). Réponse : import
   **différé** (sous `TYPE_CHECKING` pour les annotations, et `import pandas` dans les trois méthodes).
   Les autres labs ne sont pas affectés : pandas reste installé dans l'environnement de développement.
4. **uvicorn[standard]** : l'extra ajoute des accélérateurs facultatifs (uvloop, httptools…). `uvicorn`
   seul (asyncio + h11) suffit pour une API de ce volume. On l'a retiré.
5. **Nettoyage de l'étage builder** : `pip --no-compile`, suppression des dossiers `tests` et `__pycache__`
   et des `*.pyi` de `/deps` (types utiles à l'éditeur, pas à l'exécution).
6. **Pas fait / écarté** : supprimer les `*.dist-info` (peut casser `importlib.metadata` pour certains
   paquets) ; changer de base (alpine : wheels onnxruntime/numpy peu fiables avec musl) ; quantifier le
   modèle (11 Ko, sans effet sur l'image).

Fichiers modifiés : `packaging/Dockerfile`, `packaging/requirements.txt`, `src/dataset_config.py`.

## 3. La preuve

**Taille (avant → après)**, même contexte de build, même base `python:3.12-slim` :

```
$ docker image inspect -f 'size={{.Size}} user={{.Config.User}}' scoring-api:base scoring-api:slim
size=535408354 user=10001:10001      # avant : 535 Mo
size=351723656 user=10001:10001      # après : 352 Mo   (−183,7 Mo, −34,3 %)

$ du -sm /deps       # 264 Mo → 125 Mo     (couche COPY /deps : 276 Mo → 131 Mo)
```

Remarque : l'énoncé parle d'environ 330 Mo au départ ; Docker Desktop m'affiche 535 Mo pour la même image
(mesure de taille différente selon le moteur). Le gain relatif est ce qui compte ici : −34 % pour un
objectif de −20 %.

**Mêmes prédictions** : 50 demandes tirées de `data/processed/test.csv` par `packaging/sample_request.py -n 50`,
envoyées à `POST /predict` sur chaque image ; les deux réponses JSON sont **identiques octet pour octet** :

```
$ cmp pred_base.json pred_slim.json && echo IDENTIQUES
IDENTIQUES
```

**Même `/health`** :

```
$ curl localhost:18491/health
{"status":"ok","model_loaded":true}
$ docker inspect -f '{{.State.Health.Status}}' m4s
healthy
```

**Toujours non-root** :

```
$ docker exec m4s id
uid=10001(ml) gid=10001(ml) groups=10001(ml)
```

**Pas de régression côté entraînement** : sur l'environnement de développement,
`load_config().read_xy("data/processed/test.csv")` renvoie `(200, 20)` et `sensitive_frame` produit les
groupes `age_group`, `personal_status`, `foreign_worker` comme avant.

**`make check-m4`** : non rejoué ici, car il exige le registry local du cluster (`make cluster`) et l'image
poussée. Les critères qu'il vérifie sont couverts à la main ci-dessus : taille < 500 Mo (352 Mo), non-root,
`HEALTHCHECK` toujours déclaré et conteneur `healthy`, `/health` répond `ok`. À rejouer avant la PR avec
`docker tag scoring-api:slim localhost:5001/scoring-api:1.0.0 && docker push …`.

## 4. Les limites

- **Seuil de 20 % largement dépassé, mais pas un minimum absolu** : onnxruntime + numpy (≈ 137 Mo) et
  l'image de base (≈ 41 Mo) ne se compressent pas davantage sans changer de moteur ou de base.
- **Couplage fragile** : le gain tient au fait que `src/dataset_config.py` n'importe pas pandas au
  chargement. Un futur `import pandas` en tête de fichier, ou dans `serve.py`, ferait planter l'image
  (pandas n'y est plus) : une erreur visible au démarrage, pas silencieuse.
- **Perf non mesurée** : sans uvloop ni httptools, le débit sous charge peut baisser légèrement. Je n'ai
  pas relancé le benchmark locust du lab ; à vérifier si la latence est critique.
- **Taille mesurée** sur Docker Desktop (535 → 352 Mo) : les valeurs absolues diffèrent de celles de
  l'énoncé selon le moteur ; seul le rapport avant/après est comparable.
- Nettoyer `tests/` et `*.pyi` suppose qu'aucun paquet n'en a besoin à l'exécution : vrai ici (image démarrée,
  `/predict` et `/health` répondent), à revérifier à chaque mise à jour de dépendance.
