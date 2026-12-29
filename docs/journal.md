# Journal de bord du binôme

<!--
Mode d'emploi (à garder en tête du fichier) :
- Une entrée par séance (et par session de travail importante hors séance), la plus récente en bas.
- 3 à 5 lignes : qui a piloté, ce qui a été fait, ce qui a bloqué ou ce qui a été appris,
  la prochaine étape. Pas de roman : c'est un outil de pilotage, pas un rapport.
- Titre d'entrée au format exact « ## S<n> — AAAA-MM-JJ — <sujet> » (date réelle) :
  le pré-contrôle de rendu (make check-m10) compte les entrées datées.
- Liez les PR, issues et ADR (#12, docs/adr/0003-...). Les problèmes non résolus restent
  visibles : c'est précisément ce qui aide l'enseignant à vous débloquer.
- L'entrée d'exemple ci-dessous (date AAAA-MM-JJ) n'est pas comptée ; supprimez-la
  quand vous aurez écrit la vôtre.
-->

**Binôme :** @OualiRoudaina (Roudaina Ouali), @nourghouil (Nour Ghouil), option A, repo commun
**Repo :** https://github.com/OualiRoudaina/mlops-cours-2026
**Dataset :** german-credit (fil rouge, Statlog German Credit UCI)
**Extensions :** à déclarer avant la fin de S5 (une par membre, différentes)

<!-- Vos entrées commencent ici. Modèle :

## S1 — AAAA-MM-JJ — Lab 0 : setup

- **Pilote / copilote :**
- **Fait :**
- **Bloqué / appris :**
- **Prochaine étape :**

-->

## S9 — 2026-12-28 — Lab 10 : mini-projet, état des lieux

- **Pilote / copilote :** @OualiRoudaina / @nourghouil
- **Fait :** Lab 9 intégré dans `main` (PR #19) ; pré-contrôle `check.sh --sans-cluster` lancé : socle M0-M8 en place, manquent ADR, dataset card, README projet, tags, extensions, rapport, poster, déploiement cloud.
- **Bloqué / appris :** extensions pas encore déclarées (une par membre, deux différentes).
- **Prochaine étape :** ADR 0001-0003, dataset card, README projet, déclarer les extensions.

## S9 — 2026-12-28 — J0 : organisation, ADR et dataset card

- **Pilote / copilote :** @OualiRoudaina / @nourghouil
- **Fait :** option A déclarée dans le README et ADR-0002 ; ADR-0001 (seuil de promotion et coût) ; dataset card complétée (hash DVC, GX, drift Lab 7).
- **Bloqué / appris :** `load_config` ne s'exécute pas sur Windows sans `uv sync` : contrôles du socle à lancer dans la VM.
- **Prochaine étape :** `make check-m10 JALON=j0` dans la VM, puis tag `j0`.

## S9 — 2026-12-29 — Lab 10 : README projet

- **Pilote / copilote :** @OualiRoudaina / @nourghouil
- **Fait :** README remplacé par celui du projet (ancien README dans `docs/cours-README.md`) ; ADR-0001 passé à « accepté » avec le seuil 0,3182 de la model card.
- **Bloqué / appris :** sections « Projet en ligne » et « Extensions » à compléter ; fournisseur cloud non choisi.
- **Prochaine étape :** choisir fournisseur cloud et extensions, tags `j0`/`j1` après `make check-m10` dans la VM.
