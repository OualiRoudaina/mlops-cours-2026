# Mission autonome — Lab 6 : une régression que la chaîne ne voit pas

Binôme : Ouali Roudaina et Nour GHouil

## 1. Le problème

Le seuil de décision du modèle versionné (`packaging/model/metadata.json`, clé `threshold`) passe de `0.3182` à
`0.9` : l'API se met à accepter presque tous les crédits. Aucun test, aucune étape de la CI et aucune gate ne
regardent ce fichier : la modification est construite, testée et serait déployée telle quelle en staging.

## 2. La démarche

1. **Chercher où la chaîne ne regarde pas.** Les tests de l'API (`tests/test_serve.py`) utilisent un mini-modèle
   dont le seuil est fixé à `0.4` dans `tests/conftest.py` : le vrai `metadata.json` n'est jamais lu. Le test de
   fumée de la CI ne vérifie que `/health`, `/version` et qu'une prédiction répond. La gate KFP, elle, contrôle
   le modèle dans MLflow (AUC et coût), pas le fichier versionné dans Git.
2. **Fabriquer la régression** : un `sed` d'une ligne, `"threshold": 0.3182` devient `"threshold": 0.9`, sur la
   branche `lab/m6-mission`.
3. **Vérifier qu'elle passe en local avant de la pousser** : `pytest` et `ruff` restent verts (preuve ci-dessous),
   puis PR #13 pour obtenir le vrai run de la CI.
4. **Mesurer le danger** avec le modèle champion sur les 200 dossiers de test (script jetable, hors dépôt).
5. **Le contrôle** : un test dans `tests/test_model_threshold.py`, qui lit `metadata.json` et exige un seuil
   compris entre `cfg.cost_threshold()` (1/6, issu de `dataset.yaml`) et `0.5`. Les bornes viennent de la matrice
   de coûts : un faux négatif coûte 5 fois un faux positif, donc un seuil plus indulgent que `0.5` ne peut pas
   être cohérent avec les coûts, et le seuil qui minimise le coût est `1/6`.
6. **Envisagé et écarté, sans l'essayer** : modifier le test de fumée de la CI (il faudrait connaître le seuil attendu en dur, donc le
   recopier), ou ajouter une règle à la gate KFP (elle ne voit pas le fichier commité à la main).

## 3. La preuve

**Avant : la régression passe la chaîne.**

```text
$ grep -n '"threshold"' packaging/model/metadata.json
9:  "threshold": 0.9,
$ uv run pytest -q          ->  37 passed
$ uv run ruff check .       ->  All checks passed!
```

Run de la CI sur le commit de la régression (`b6eb70d`), PR #13 :
**`CI scoring` n°9, `success`** — https://github.com/OualiRoudaina/mlops-cours-2026/actions/runs/50025545841

Ce que la régression coûte, modèle champion v8, 200 dossiers de test (60 mauvais payeurs) :

```text
seuil 0.3182: refus 126, FN 7,  FP 73, cout metier 108
seuil 0.9   : refus 7,   FN 55, FP 2,  cout metier 277
```

**Après : le contrôle bloque.** Le test sur le commit `da82733`, avec le seuil toujours à `0.9` :

```text
E   AssertionError: seuil 0.9 hors de [0.1667 ; 0.5] : incohérent avec la matrice de coûts de dataset.yaml
```

Run de la CI : **`CI scoring` n°10, `failure`** — https://github.com/OualiRoudaina/mlops-cours-2026/actions/runs/50026635556
L'étape `Tests (pytest)` du job `Lint + tests` échoue ; les jobs `Image scoring-api` et `Déployer en staging`
sont **sautés** : la régression n'atteint ni l'image ni le déploiement.

**Régression annulée** (`git revert b6eb70d`, commit `bc3c7db`) :

```text
$ grep -n '"threshold"' packaging/model/metadata.json
9:  "threshold": 0.3182,
$ uv run pytest -q          ->  38 passed    (37 + le nouveau test)
$ uv run ruff check .       ->  All checks passed!
```

Run de la CI après l'annulation (commit `9772503`) : **`CI scoring` n°11, `success`** — https://github.com/OualiRoudaina/mlops-cours-2026/actions/runs/50028959132

`make check-m6` n'est pas affecté : le test s'ajoute aux 37 existants, rien d'autre n'est modifié.

## 4. Les limites

- Le test ne vérifie qu'une **plage** : un seuil faux mais dans `[0.1667 ; 0.5]` (par exemple `0.4` au lieu de
  `0.3182`) passerait encore. Le bon seuil dépend du modèle entraîné (paramètre `decision_threshold` du run
  MLflow), que le test ne relit pas.
- La variable d'environnement `DECISION_THRESHOLD` surcharge `metadata.json` dans `packaging/app/serve.py` : une
  valeur posée au déploiement (manifeste KServe, cluster) n'est pas vue par le test.
- Le test contrôle un seul fichier. Une autre dérive de l'API (champ qui disparaît, format de réponse) n'est pas
  couverte : le format l'est déjà par `tests/test_serve.py`, pas la sémantique.
- Un test n'empêche pas de le modifier ou de le supprimer : sans règle de protection de branche et
  approbation obligatoire, la défense reste celle de la discipline de l'équipe.
- Le seuil de `0.5` suppose que le coût d'un faux négatif reste supérieur à celui d'un faux positif ; si
  `dataset.yaml` change de matrice de coûts, la borne haute doit être revue (seule la borne basse la suit).
