# Rapport de conformité — AI Act et RGPD — `scoring-model` v9

Binôme : Ouali Roudaina et Nour GHouil · Date : 23/12/2026 · Système : API de scoring de crédit
(`scoring-api`, FastAPI + ONNX), InferenceService KServe `scoring-model`, namespace `scoring`,
déployée par Argo CD (Application `scoring-prod`)

## 1. Classification du risque

- **Usage pédagogique (le cas actuel)** : aucun système n'est mis sur le marché ni mis en service
  pour de vraies personnes : l'AI Act n'impose aucune obligation. Le RGPD ne s'applique pas non
  plus tant que le jeu de données (German Credit, 1994, anonymisé, CC BY 4.0) ne contient aucune
  donnée personnelle actuelle.
- **Usage réel visé (décider de vrais crédits)** : système d'IA **à haut risque**. L'annexe III
  du règlement (UE) 2024/1689, point 5 b, vise les systèmes destinés à évaluer la solvabilité des
  personnes physiques ou à établir leur score de crédit (sauf détection de fraude). Le projet de
  lignes directrices de la Commission du 19 mai 2026 précise qu'un système qui évalue la
  solvabilité reste à haut risque même s'il fait aussi autre chose.
- **Échéances** (calendrier de l'énoncé du lab, reprises ici telles quelles et **non revérifiées
  à la source**, à contrôler avant tout usage) : interdictions (art. 5) applicables depuis le
  2 février 2025 ; transparence (art. 50) depuis le 2 août 2026 ; obligations des systèmes à haut
  risque de l'annexe III **reportées au 2 décembre 2027** par le règlement « Digital Omnibus »
  (UE) 2026/1744 (publié le 24 juillet 2026).
- **Textes déjà applicables** : RGPD, article 22 (décision fondée exclusivement sur un traitement
  automatisé, droit à une intervention humaine) depuis 2018 ; directive (UE) 2023/2225 sur le crédit
  aux consommateurs, applicable à partir du 20 novembre 2026 (intervention humaine en cas
  d'évaluation automatisée de la solvabilité). Le Cyber Resilience Act (règlement (UE) 2024/2847)
  vise les produits logiciels vendus, pas un service interne de la banque : à mentionner si le
  modèle était commercialisé.

## 2. Checklist AI Act

| Obligation (système à haut risque) | Comment le projet y répond | Preuve |
|---|---|---|
| Gestion des risques (art. 9) | Audit complet avant déploiement : sécurité de l'image et du modèle, équité par groupe, atténuations chiffrées, risques d'usage listés. Le risque principal (discrimination) est mesuré, pas éliminé. | `reports/trivy_*.txt`, `reports/modelscan_*`, `reports/fairness_*`, Model Card sections 7 à 9 |
| Données et gouvernance des données (art. 10) | Contrat de données `dataset.yaml` versionné, suite de validation (Lab 3), attributs sensibles déclarés, groupes sous 30 individus signalés. Limite : données de 1973-1975, un attribut mal codé. | `dataset.yaml`, `reports/fairness_baseline.txt`, Model Card sections 5 et 6 |
| Documentation technique (art. 11) | Model Card en 11 sections, versionnée dans Git avec le code et les manifestes ; traçabilité modèle, run, image et commit. | `model-card/model-card.md`, `packaging/model/metadata.json` |
| Journalisation (art. 12) | Chaque version du modèle et chaque décision de déploiement sont tracées (MLflow, commits GitOps, historique Argo CD) ; l'API expose `/version` et `/metadata`. Les décisions individuelles ne sont pas conservées à ce stade. | `git log -- k8s/overlays/prod`, Registry MLflow |
| Transparence (art. 13) | Seuil de décision et sa justification (matrice de coûts) documentés ; explications locales SHAP d'un refus, avec test contrefactuel sur les attributs sensibles. | `reports/explanations_local.md`, `reports/shap_*.png`, Model Card sections 1 et 7 |
| Contrôle humain (art. 14) | Non implémenté : aucune file de revue des refus, la décision est un simple seuil. La Model Card interdit toute décision entièrement automatique. | Model Card section 2 (usages interdits) |
| Exactitude, robustesse, cybersécurité (art. 15) | ROC AUC 0,803, coût métier 105 contre 140 (tout refuser) ; ré-entraînement sous gate de promotion ; image durcie sans shell, ModelScan, RBAC minimal, secrets synchronisés par un opérateur. | `reports/trivy_distroless.txt`, `reports/modelscan_pickle.txt`, `k8s/rbac-scoring.yaml`, `k8s/mlflow-creds-source.yaml` |

## 3. Preuves produites

| Fichier | Ce qu'il prouve |
|---|---|
| `reports/trivy_full.txt`, `trivy_critical.txt`, `trivy_distroless.txt` | CVE de l'image du Lab 4 (274, dont 64 HIGH, 0 CRITICAL) et de l'image durcie (21 HIGH, 0 CRITICAL) |
| `reports/modelscan_pickle.txt`, `modelscan_pickle.json`, `modelscan_onnx.txt` | un pickle piégé est détecté (CRITICAL, `posix.system`) ; l'ONNX est déclaratif ; skops n'exige que `numpy.dtype` |
| `reports/fairness_baseline.txt` et `.json` | métriques par groupe et indicateurs d'équité, pour les trois attributs sensibles, au seuil de décision réel |
| `reports/fairness_mitigated.txt` et `.json` | comparaison chiffrée de quatre atténuations par attribut, et test de proxy |
| `reports/shap_summary_bar.png`, `shap_beeswarm.png`, `shap_importance.json` | importance globale, rang des attributs sensibles |
| `reports/shap_waterfall_*.png`, `explanations_local.md` | trois explications locales (refus net, accord net, cas limite contrefactuel) |
| `model-card/model-card.md` | documentation technique du modèle |
| `k8s/rbac-scoring.yaml`, `k8s/overlays/prod/kustomization.yaml` | identité minimale de l'API de production, sans jeton d'API monté |
| `k8s/mlflow-creds-source.yaml` | identifiants S3 synchronisés par External Secrets, sans valeur dans Git |
| `packaging/Dockerfile.distroless` | image de serving durcie, reproductible |

## 4. Écarts identifiés

- **Contrôle humain (art. 14)** : rien n'oblige une personne à relire un refus. Impossible à
  prouver automatiquement : c'est un processus de la banque, pas du code.
- **Comité d'éthique, analyse d'impact, conservation de la documentation 10 ans** : non traités
  ici ; la Model Card est dans Git, ce qui aide mais ne remplace pas une politique de conservation.
- **Équité mesurée** : les trois attributs passent sous la règle des 4/5 (ratio d'acceptation de
  0,70 pour `age`, 0,61 pour `personal_status` et `foreign_worker`), mais seul `age` repose sur des
  effectifs exploitables. Trois groupes ont moins de 30 demandes : rien n'est concluant pour
  eux. Aucune atténuation n'est déployée. Pour `age`, le bootstrap de la mission donne 70 % de
  chances de passer sous la règle des 4/5 avec le champion, et 29 % avec un ThresholdOptimizer
  (+14 % de coût) : le risque de discrimination reste réel même après atténuation.
- **Qualité des données** : données de 1973-1975, une seule banque, attribut `personal_status`
  mal codé d'après Grömping (2019). Les résultats d'équité sont des ordres de grandeur.
- **Cybersécurité** : l'image durcie garde 21 CVE HIGH (dont `libc6`), sans correctif pour
  beaucoup d'entre elles ; aucune signature d'image (Cosign) ni SBOM.
- **Journalisation** : les décisions individuelles ne sont pas conservées ; impossible d'auditer
  a posteriori pourquoi une personne précise a été refusée.
- **Dates réglementaires** : reprises de l'énoncé du lab, à vérifier à la source.

## 5. Recommandations

Pour un usage réel à haut risque :
1. Une **AIPD** (RGPD, article 35) et l'**analyse d'impact sur les droits fondamentaux** (AI Act,
   article 27, obligatoire pour les déployeurs d'un système de scoring de crédit).
2. Une supervision humaine documentée des refus, avec l'explication SHAP locale remise à la
   personne et un canal de contestation (RGPD article 22, directive 2023/2225).
3. Des données actuelles, représentatives, correctement codées, et un jeu d'évaluation d'au moins
   30 personnes par groupe ; choisir et valider une atténuation (par exemple
   ExponentiatedGradient) plutôt que de la déployer sans contrôle.
4. Journaliser les décisions individuelles (entrées, version du modèle, seuil, explication) avec une
   durée de conservation définie ; conserver la documentation technique 10 ans.
5. Enregistrer le système dans la base de données de l'UE ; programmer un audit annuel d'équité et
   de sécurité, et un monitoring de dérive (Lab 7).
6. Signer les images (Cosign), produire un SBOM, faire échouer la CI sur une CVE CRITICAL
   corrigeable, et gérer les secrets dans un vrai coffre.

## Sources

- Règlement (UE) 2024/1689 (AI Act), annexe III point 5 b, articles 9 à 15, 27 et 50 :
  https://eur-lex.europa.eu/eli/reg/2024/1689/oj
- Règlement (UE) 2026/1744 « Digital Omnibus » (report des échéances) : synthèse de Cooley,
  https://cdp.cooley.com/digital-ai-omnibus-delays-key-deadlines-introduces-new-rules/
- Classification à haut risque dans les services financiers (projet de lignes directrices,
  19 mai 2026) : analyse de William Fry,
  https://www.williamfry.com/knowledge/high-risk-ai-in-financial-services/
- Règlement (UE) 2016/679 (RGPD), articles 22 et 35 : https://eur-lex.europa.eu/eli/reg/2016/679/oj
- Directive (UE) 2023/2225 sur les contrats de crédit aux consommateurs :
  https://eur-lex.europa.eu/eli/dir/2023/2225/oj
- Règlement (UE) 2024/2847 (Cyber Resilience Act) : https://ncsc.gov.ie/cra/
- Mitchell et al. (2019), *Model Cards for Model Reporting*, FAT*.
- Chouldechova (2017), *Fair prediction with disparate impact* (théorème d'impossibilité).
- Grömping, U. (2019), *South German Credit Data: Correcting a Widely Used Data Set*, UCI 522.
- Aqua Security, compromission de Trivy (mars 2026, CVE-2026-33634) :
  https://www.aquasec.com/blog/trivy-supply-chain-attack-what-you-need-to-know
