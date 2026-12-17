"""Mission M6 : le seuil de décision du modèle versionné reste cohérent avec la matrice de coûts."""

import json
from pathlib import Path

from src.dataset_config import load_config

ROOT = Path(__file__).resolve().parents[1]


def test_seuil_du_modele_versionne_coherent_avec_les_couts():
    """Un faux négatif coûte plus qu'un faux positif : le seuil ne peut pas être plus
    indulgent que 0,5, ni plus sévère que le seuil du coût métier (dataset.yaml)."""
    threshold = json.loads((ROOT / "packaging/model/metadata.json").read_text())["threshold"]
    low = load_config(ROOT / "dataset.yaml").cost_threshold()
    assert low <= threshold <= 0.5, (
        f"seuil {threshold} hors de [{low:.4f} ; 0.5] : "
        "incohérent avec la matrice de coûts de dataset.yaml"
    )
