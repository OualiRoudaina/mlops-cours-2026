# ADR-0002 — Travailler en repo commun (option A)

- **Statut :** accepté
- **Date :** 2026-12-28
- **Auteur(s) :** @nourghouil
- **Relu par :** @OualiRoudaina
- **Périmètre :** socle (organisation du binôme)
- **Liens :** README, section « Organisation du binôme »

## Contexte

Le binôme construit le socle lab après lab et doit avoir un seul `main` suivi par Argo CD
(Lab 6). L'historique Git sert à la note individuelle.

## Options envisagées

| Option | Avantages | Inconvénients |
|---|---|---|
| A : un repo commun | Un seul `main`, un seul pipeline CI/GitOps, note commune | Production commune, MLflow propre à chaque cluster |
| B : deux repos coordonnés | Chacun maîtrise tout le socle | `dataset.yaml` et ADR à synchroniser |
| Ne rien décider | — | Le choix est obligatoire à J0 |

## Décision

Nous choisissons l'option A : repo `OualiRoudaina/mlops-cours-2026`, branches `lab/*` et
`ext/*` fusionnées par PR relue par le partenaire, chacun commitant depuis son compte.

## Conséquences

- **Positives :** coordination simple, CI et Argo CD uniques.
- **Négatives / dette acceptée :** le membre qui n'a pas piloté rejoue les labs sur son cluster
  avec `dvc repro`.
- **Vérification :** `make check-m10` (deux auteurs, PR relues avec `--gh`).
