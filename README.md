# Scoring de crédit — binôme Roudaina Ouali & Nour Ghouil

Modèle de scoring de crédit (Statlog German Credit) mis en production de bout en bout : données versionnées, pipeline orchestré, API servie, CI/CD GitOps, monitoring et gouvernance. Un refus est décidé à P(`bad`) ≥ 0,3182, seuil qui minimise le coût métier (faux négatif 5, faux positif 1).

## Organisation du binôme

Option A (repo commun) : https://github.com/OualiRoudaina/mlops-cours-2026
Décision : [ADR-0002](docs/adr/0002-repo-commun-option-a.md). Journal : [docs/journal.md](docs/journal.md).

## Projet en ligne

[À compléter : URL https:// du projet déployé, fournisseur, service, procédure de déploiement et de mise à jour du modèle]

## Démarrage rapide

```bash
git clone git@github.com:OualiRoudaina/mlops-cours-2026.git && cd mlops-cours-2026
cp .env.example .env && make up && make pf
uv sync && dvc repro && dvc push
uv run python packaging/sample_request.py > /tmp/request.json   # requête d'exemple pour /predict
make check-m10                                                  # pré-contrôle de rendu
```

Les énoncés des labs sont dans [labs/](labs/README.md) ; l'ancien README du cours est dans [docs/cours-README.md](docs/cours-README.md).

## Cas d'usage

Décision d'octroi de crédit à la consommation, cas à haut risque (AI Act, annexe III). Un faux négatif (crédit à un mauvais payeur) coûte 5, un faux positif 1.

## Données

German Credit (UCI, CC BY 4.0) : 1 000 demandes, 20 variables, cible `credit_risk` (`bad` = 30 %). Contrat dans `dataset.yaml`, fiche : [docs/dataset-card.md](docs/dataset-card.md).

## Architecture

DVC + MLflow (Labs 1-2) → pipeline KFP `scoring-pipeline` → gates GX/Evidently (Lab 3) → image `scoring-api` ONNX (Lab 4) → KServe (Lab 5) → CI GitHub Actions + Argo CD (Lab 6) → Prometheus/Grafana/Evidently (Lab 7) → Trivy, Fairlearn, SHAP (Lab 8). Décisions : [ADR-0001](docs/adr/0001-seuil-promotion-cout-metier.md), [ADR-0002](docs/adr/0002-repo-commun-option-a.md).

## Modèle et résultats

ROC AUC 0,803 et coût métier 105 sur le jeu de test (200 demandes). Détails, équité et limites : [model-card/model-card.md](model-card/model-card.md).

## Extensions

[À compléter : @OualiRoudaina → ext/<nom> (PR) · @nourghouil → ext/<nom> (PR)]

## Équipe

@OualiRoudaina (Roudaina Ouali), @nourghouil (Nour Ghouil).

## Livrables

Rapport : docs/rapport.pdf · Poster : docs/poster.pdf (à produire avant le tag `final`).
