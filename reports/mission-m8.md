# Mission autonome — Lab 8 : un risque qui reste après le lab

Binôme : Ouali Roudaina et Nour GHouil

## 1. Le problème

Le champion v9 passe sous la règle des 4/5 pour les moins de 25 ans (ratio d'acceptation de 0,70
sur le jeu de test). Mais ce chiffre vient d'un seul jeu de 200 demandes dont **39 jeunes** : on ne
sait pas s'il est solide, ni si l'atténuation de l'étape 4 (ratio 0,97) corrige vraiment quelque
chose ou profite du hasard du tirage.

## 2. La démarche

1. **Première piste, écartée : les CVE de l'image durcie.** Il en reste 21 HIGH. Parmi elles, une
   seule a un correctif (`setuptools 70.3.0`, CVE-2025-47273, corrigée en 78.1.1) ; les 20 autres,
   côté Debian 13.8 (`libc6`, `libsqlite3-0`, `ncurses`…), n'en ont pas, donc on ne peut pas les
   réduire. Pour la seule corrigeable, je n'ai pas retrouvé le fichier concerné dans l'image (ni
   dans `site-packages`, ni dans `ensurepip`, ni par son nom de version) : on ne peut pas corriger
   ce qu'on ne localise pas. Piste abandonnée, sans effet mesuré.
2. **Piste retenue : la solidité du résultat d'équité.** Un ratio calculé une seule fois est une
   estimation sans marge d'erreur. On rééchantillonne le jeu de test (bootstrap, 500 tirages avec
   remise, graine fixée) pour obtenir la distribution du ratio d'acceptation et la probabilité de
   passer sous 0,8.
3. **Avant / après.** « Avant » : les décisions du champion au seuil 0,3182. « Après » : un
   `ThresholdOptimizer` (un seuil par groupe, contrainte equalized odds, objectif coût métier)
   **appris sur le jeu d'entraînement**, comme à l'étape 4, puis évalué sur les mêmes 500 tirages.
   On réutilise `load_champion`, `fairness_indicators` et `cost_weighted` de l'étape 4.
4. **Ce qui n'a pas marché.** Un premier script avait une ligne de test oubliée et dépassait la
   longueur de ligne de `ruff` ; corrigé avant de relancer. Le tirage randomisé du
   `ThresholdOptimizer` est figé par `random_state` : la variabilité due à cette randomisation
   n'est donc pas mesurée.

## 3. La preuve

Script : `governance/mission_m8.py`, sortie dans `reports/mission_m8_bootstrap.txt`.

```text
$ uv run python -m governance.mission_m8
Champion v9 · attribut age · 500 rééchantillonnages du jeu de test
Règle des 4/5 : ratio d'acceptation >= 0.8
stratégie                  ratio médian      IC 95 % ratio  P(ratio<0,8)  coût moyen
champion                           0.71 [ 0.37 ;  0.97]           70%       105.0
threshold_optimizer_cout           0.86 [ 0.63 ;  0.99]           29%       120.0
```

| | Avant (champion) | Après (ThresholdOptimizer, coût) |
|---|---|---|
| Ratio d'acceptation, médiane | 0,71 | 0,86 |
| Intervalle de confiance à 95 % | [0,37 ; 0,97] | [0,63 ; 0,99] |
| **Probabilité de passer sous la règle des 4/5** | **70 %** | **29 %** |
| Coût métier moyen | 105 | 120 (+14 %) |

Le risque est donc chiffré (70 %) et réduit de plus de moitié (29 %), pour +14 % de coût. L'étape 4
annonçait un ratio de 0,97 pour l'atténuation : c'est le haut de la fourchette, pas la valeur
typique (0,86). Les chiffres ont été reportés dans la Model Card (section 7, « Robustesse de ces
écarts ») et dans le rapport de conformité (section 4).

`make check-m8` reste à 28/29 : le seul point rouge est la synchronisation du ServiceAccount de
production, qui attend la fusion de la PR (étape 9).

## 4. Les limites

- **Le risque n'est pas éliminé** : 29 % de chances de passer encore sous 0,8 ; avec 39 jeunes, aucun
  tirage ne peut être concluant. Il faudrait plus de données, pas plus de calcul.
- **Une seule atténuation testée** : `ExponentiatedGradient` (qui n'utilise pas l'attribut en
  production) n'est pas rééchantillonné ici ; ni `personal_status` ni `foreign_worker`, dont les
  groupes ont moins de 30 individus (le bootstrap n'y apprendrait rien).
- **L'atténuation n'est pas déployée** : le ThresholdOptimizer utilise `age` à la prédiction (un
  seuil par groupe), ce qui est une discrimination directe assumée seulement dans ce calcul.
  Déployer ce choix demande une décision juridique et une validation, pas seulement un chiffre.
- **Le bootstrap suppose les mêmes données** : il mesure l'incertitude d'échantillonnage, pas la
  dérive de la population (Lab 7) ni les erreurs de codage de `personal_status`.
- **Le tirage randomisé du ThresholdOptimizer est figé** (`random_state`) : cette source de
  variabilité n'est pas incluse dans l'intervalle.
- **Les 20 CVE Debian sans correctif** de l'image durcie restent ouvertes : elles ne se réduisent
  qu'avec une nouvelle base d'image.
