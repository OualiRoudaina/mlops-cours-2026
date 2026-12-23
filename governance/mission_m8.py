"""Mission Lab 8 : le risque « sous la règle des 4/5 » sur l'âge, avant et après atténuation.

Sur un seul jeu de test (39 jeunes sur 200), un ratio d'acceptation de 0,70 ou de 0,97 peut être
un hasard. On rééchantillonne le jeu de test (bootstrap) pour chiffrer, avant (champion) et
après (ThresholdOptimizer, objectif coût), la probabilité de passer SOUS la règle des 4/5 et le
coût métier. Le ThresholdOptimizer est appris sur le jeu d'entraînement, comme à l'étape 4.

Usage (racine du repo) :
    uv run python -m governance.mission_m8 | tee reports/mission_m8_bootstrap.txt
"""

import numpy as np
from fairlearn.postprocessing import ThresholdOptimizer

from governance.fairness_analysis import FOUR_FIFTHS, fairness_indicators, load_champion
from governance.fairness_mitigation import cost_weighted
from src.dataset_config import load_config
from src.train import TEST_CSV, TRAIN_CSV

N_BOOT = 500
ATTRIBUTE = "age"


def main() -> None:
    cfg = load_config()
    model, threshold, version = load_champion()
    X_train, y_train = cfg.read_xy(TRAIN_CSV)
    X_test, y_test = cfg.read_xy(TEST_CSV)
    column = dict(
        zip([a.column for a in cfg.sensitive], cfg.sensitive_frame(X_test).columns, strict=True)
    )[ATTRIBUTE]
    g_train, g_test = cfg.sensitive_frame(X_train)[column], cfg.sensitive_frame(X_test)[column]

    champion = (model.predict_proba(X_test)[:, 1] >= threshold).astype(int)
    to = ThresholdOptimizer(
        estimator=model,
        constraints="equalized_odds",
        objective="accuracy_score",
        prefit=True,
        predict_method="predict_proba",
    )
    Xw, yw, gw = cost_weighted(cfg, X_train, y_train, g_train)
    to.fit(Xw, yw, sensitive_features=gw)
    mitigated = np.asarray(
        to.predict(X_test, sensitive_features=g_test, random_state=cfg.random_state)
    ).astype(int)

    y, g = y_test.to_numpy(), g_test.to_numpy()
    rng = np.random.default_rng(cfg.random_state)
    results = {"champion": ([], []), "threshold_optimizer_cout": ([], [])}
    preds = {"champion": champion, "threshold_optimizer_cout": mitigated}
    for _ in range(N_BOOT):
        idx = rng.integers(0, len(y), len(y))
        for name, pred in preds.items():
            ratio = fairness_indicators(y[idx], pred[idx], g[idx])["acceptance_rate_ratio"]
            results[name][0].append(ratio)
            results[name][1].append(cfg.business_cost(y[idx], pred[idx]))

    print(
        f"Champion v{version} · attribut {ATTRIBUTE} · {N_BOOT} rééchantillonnages du jeu de test"
    )
    print(f"Règle des 4/5 : ratio d'acceptation >= {FOUR_FIFTHS}")
    print(
        f"{'stratégie':26s} {'ratio médian':>12s} {'IC 95 % ratio':>18s} "
        f"{'P(ratio<0,8)':>13s} {'coût moyen':>11s}"
    )
    for name, (ratios, costs) in results.items():
        r = np.array(ratios)
        low, high = np.percentile(r, [2.5, 97.5])
        print(
            f"{name:26s} {np.median(r):12.2f} [{low:5.2f} ; {high:5.2f}] "
            f"{(r < FOUR_FIFTHS).mean():13.0%} {np.mean(costs):11.1f}"
        )


if __name__ == "__main__":
    main()
