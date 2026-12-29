# ADR-0001 — Fixer le seuil de promotion à partir de la matrice de coûts

- **Statut :** accepté
- **Date :** 2026-12-28
- **Auteur(s) :** @OualiRoudaina
- **Relu par :** @nourghouil
- **Périmètre :** socle (Labs 1, 5, 6)
- **Liens :** `dataset.yaml` (`promotion_threshold`), `model-card/model-card.md`

## Contexte

Sur German Credit, accorder un crédit à un mauvais payeur (faux négatif) coûte 5 fois plus que
refuser un bon payeur (faux positif). Le modèle `scoring-model@champion` n'est promu que s'il
passe une gate ; le seuil de décision de l'API doit refléter la même asymétrie.

## Options envisagées

| Option | Avantages | Inconvénients |
|---|---|---|
| Accuracy, seuil 0,5 | Simple | Ignore l'asymétrie 5:1 ; classe `bad` à 30 % seulement |
| ROC AUC pour la gate, seuil de décision minimisant le coût attendu | Gate indépendante du seuil, décision alignée sur le coût métier | Seuil à recalibrer si les données dérivent |
| Ne rien figer (statu quo) | Aucun travail | Décision non défendable devant le jury |

## Décision

Nous promouvons sur le ROC AUC (`promotion_threshold: 0.70` dans `dataset.yaml`) et nous
fixons le seuil de décision de l'API en minimisant le coût attendu (FN = 5, FP = 1), soit un
seuil théorique de 1/6 sur P(`bad`). Le seuil retenu, 0,3182, est celui mesuré
sur le jeu de validation (run MLflow, `decision_threshold`), coût métier 105 sur le jeu de test (model card).

## Conséquences

- **Positives :** gate stable, décision cohérente avec le coût métier.
- **Négatives / dette acceptée :** plus de refus de bons payeurs ; seuil à rouvrir si le drift
  (Lab 7) déplace la proportion de `bad`.
- **Vérification :** `make check-m5`, `make check-m7` et le calcul de coût dans la model card.
