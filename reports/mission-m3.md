# Mission autonome — Lab 3 : un défaut que le contrat laisse passer

Binôme : Ouali Roudaina et **<nom du partenaire à compléter>**

## 1. Le problème

Un fournisseur négligent exporte `credit_amount` **en milliers de DM** au lieu de DM (2 300 DM devient `2.3`).
Toutes les valeurs restent positives, du bon type et sous la borne haute : la suite GX du Lab 3 accepte le
fichier, alors que toute la colonne est fausse d'un facteur 1000 et que le modèle verrait des crédits
minuscules. Même défaut avec `duration` exprimée en années au lieu de mois.

## 2. La démarche

1. **Lire comment les bornes sont construites** (`build_expectations`, étape 3 de `src/validate_data.py`) :
   `min = 0` si la colonne est positive à l'entraînement, `max = max observé + étendue`. Un changement
   d'unité vers le **bas** reste donc dans `[0, max]` : le trou est dans la borne basse. Le défaut de
   `src/simulate.py` (valeurs × 100) est, lui, attrapé par la borne haute.
2. **Fabriquer le défaut** : `credit_amount / 1000` arrondi à 3 décimales, sur `data/raw/dataset.csv`.
3. **Premières idées écartées** :
   - Relever la borne basse : on casserait les données propres (le minimum réel est 250 DM) et on
     rejetterait des petits crédits légitimes ; une borne valeur par valeur ne voit pas un décalage global.
   - Un test comportemental sur le modèle : le défaut est dans les données, pas dans le modèle.
4. **Solution retenue** : une règle de plus dans le contrat, au niveau de la colonne entière :
   `expect_column_median_to_be_between`, médiane comprise entre ×0,5 et ×2 de la médiane
   d'entraînement. C'est le bon grain : un changement d'unité décale toute la distribution, alors qu'une
   variation naturelle d'un lot à l'autre reste sous un facteur 2.
5. **Où la mettre** : dans le générateur (`build_expectations`, nouveau bloc « 3 bis »), pas à la main dans
   le JSON : la règle s'applique à toutes les colonnes numériques et suit `dataset.yaml`. Puis régénération
   de la suite : `python -m src.validate_data --build-suite` (67 → 74 expectations ; les identifiants GX de `gx/` changent aussi à chaque régénération).

## 3. La preuve

Fabrication du fichier défectueux (médiane 2,32, max 18,42 au lieu de 2 320 et 18 424) :

```python
import pandas as pd
df = pd.read_csv("data/raw/dataset.csv")
df["credit_amount"] = (df["credit_amount"] / 1000).round(3)   # export en milliers de DM
df.to_csv("reports/tmp/montants_en_kDM.csv", index=False)
```

(`duree_en_annees.csv` : `duration / 12` arrondi à 0,1.) Ces fichiers de test ne sont pas commités.

**Avant** (suite d'origine, 67 expectations) :

```
$ python -m src.validate_data reports/tmp/montants_en_kDM.csv
  "success": true,
  "n_checks": 67,
  "n_failed": 0,
```

**Après** (suite régénérée, 74 expectations) :

```
$ python -m src.validate_data reports/tmp/montants_en_kDM.csv   # code retour 1
  "success": false,
  "failed": ["expect_column_median_to_be_between(credit_amount) : Médiane de credit_amount entre 1.16e+03 et 4.63e+03 (unité cohérente)"]

$ python -m src.validate_data reports/tmp/duree_en_annees.csv   # durée en années
  "success": false,
  "failed": ["expect_column_median_to_be_between(duration) : Médiane de duration entre 9 et 36 (unité cohérente)"]
```

**Les données propres passent toujours** (`"success": true, "n_failed": 0`) pour `data/raw/dataset.csv`,
`data/processed/train.csv` et `data/processed/test.csv`.

**Le contrôle existant reste actif** : le fichier produit par `python -m src.simulate corrupt` est toujours
refusé (4 échecs, code retour 1).

**`make check-m3`** : les vérifications GX et drift restent vertes (suite générée et versionnée, suite verte
sur les données courantes, données corrompues refusées, drift détecté). Les 10 échecs restants dépendent de
l'infrastructure absente sur cette machine (cluster KFP/MLflow non démarré, image non poussée, `models/model`
absent), pas de ce changement.

## 4. Les limites

- **Seuil large (facteur 2)** : un écart d'unité modeste ne passe pas inaperçu seulement s'il dépasse ce
  facteur. Vérifié : `credit_amount × 1,3` est **accepté** (la dérive relève du Lab 3, `detect_drift`).
- **Seulement la médiane** : un fichier dont les valeurs sont mélangées ou permutées entre lignes garde la
  même médiane. Vérifié : `age` mélangé aléatoirement est **accepté** ; le contrat ne contrôle pas les liens
  entre colonnes (ex. cohérence âge / ancienneté).
- **Erreur partielle** : si seules 20 % des lignes sont en milliers de DM, la médiane bouge peu. Vérifié :
  le fichier est **accepté**. Il faudrait un contrôle sur la part de valeurs hors plage plausible.
- **Référence figée** : la médiane vient de `train.csv`. Si la population évolue légitimement (inflation des
  montants), la règle finira par refuser des données saines : il faudra régénérer la suite.
- Les colonnes catégorielles et la cible ne sont pas concernées par cette règle.
