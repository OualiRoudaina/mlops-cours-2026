# Runbook : ScoringGroupRejectionShift

## ScoringGroupRejectionShift

**Signification** : le taux de décisions positives (refus) d'un groupe sensible (`attribute`,
`group`) s'écarte de plus de 10 points de sa moyenne des 6 dernières heures, alors que le
taux global peut rester stable. Risque : biais ou dégradation qui touche une population.

**Confirmer** : dashboard `scoring-overview`, panneau « Taux de décisions positives par groupe
sensible » ; requête `ml_predictions_by_group_total{attribute="…",group="…"}` ; échantillon de
prédictions du groupe dans Loki.

**Agir** : chercher une cause amont (variable déformée ou vide, changement de collecte,
campagne qui modifie la population) ; comparer le drift (`ml_drift_score`) ; si le modèle est
en cause, évaluer un ré-entraînement ou revenir à la version précédente par Git.
