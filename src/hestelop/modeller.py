"""Modeller og tidsbasert evaluering.

Gate 3 (forhåndsregistrert i docs/gates.md): primærmodellen (gradient boosting,
form + marked) må ha lavere log-loss enn markedet (normalisert tote-implied)
på holdout-delen. Form-modell uten marked rapporteres separat — den er den som
kan brukes med kun historikk-features.
"""
from __future__ import annotations

import math
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .features import FORM_FEATURES, MARKET_FEATURE

MODELLER = {
    "logistikk_form": ("logreg", FORM_FEATURES),
    "logistikk_form_marked": ("logreg", FORM_FEATURES + [MARKET_FEATURE]),
    "gb_form": ("hgb", FORM_FEATURES),
    "gb_form_marked": ("hgb", FORM_FEATURES + [MARKET_FEATURE]),
}
PRIMAER = "gb_form_marked"


def temporal_split(df: pd.DataFrame, test_andel: float = 0.25):
    dates = np.sort(df["dato"].dropna().unique())
    if len(dates) < 8:
        raise SystemExit("For få datoer til tidsbasert split.")
    cutoff_idx = int(len(dates) * (1 - test_andel))
    cutoff = str(dates[cutoff_idx])
    train = df[df["dato"] < cutoff].copy()
    test = df[df["dato"] >= cutoff].copy()
    return train, test, cutoff


def _normalize(df: pd.DataFrame, col: str, out: str) -> pd.DataFrame:
    df = df.copy()
    s = df.groupby("race_key")[col].transform("sum")
    df[out] = df[col] / s.where(s > 0, 1.0)
    df[out] = df[out].fillna(0.0)
    grp_sum = df.groupby("race_key")[out].transform("sum")
    zero = grp_sum <= 0
    if zero.any():
        n = df.groupby("race_key")["vant"].transform("count")
        df.loc[zero, out] = 1.0 / n[zero]
    return df


def race_metrics(df: pd.DataFrame, prob_col: str) -> dict:
    """Log-loss per løp (normaliserte sannsynligheter), topp1-treff."""
    eps = 1e-12
    winners = df[df["vant"] == 1]
    ll = -np.log(winners[prob_col].clip(lower=eps)).mean()
    top = df.loc[df.groupby("race_key")[prob_col].idxmax()]
    return {
        "log_loss": float(ll),
        "topp1_andel": float(top["vant"].mean()),
        "n_loep": int(df["race_key"].nunique()),
        "n_startere": int(len(df)),
    }


def brier(df: pd.DataFrame, prob_col: str) -> float:
    p = df[prob_col].clip(0, 1)
    return float(((p - df["vant"]) ** 2).mean())


def make_model(kind: str):
    if kind == "logreg":
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=1000, C=1.0)),
            ]
        )
    return HistGradientBoostingClassifier(
        max_iter=300,
        learning_rate=0.06,
        max_leaf_nodes=31,
        min_samples_leaf=40,
        random_state=42,
    )


def train_evaluate(df: pd.DataFrame) -> tuple[dict, dict, pd.DataFrame]:
    train, test, cutoff = temporal_split(df)
    results: dict = {
        "cutoff_dato": cutoff,
        "train_rader": int(len(train)),
        "test_rader": int(len(test)),
        "train_fra_til": [str(train["dato"].min()), str(train["dato"].max())],
        "test_fra_til": [str(test["dato"].min()), str(test["dato"].max())],
        "marked_proxy": "tote-odds-implied normalisert per løp (sluttodds)",
        "modeller": {},
    }
    test = test.copy()
    test["p_marked"] = test[MARKET_FEATURE]
    results["modeller"]["marked"] = {
        **race_metrics(test, "p_marked"),
        "brier": brier(test, "p_marked"),
    }
    fitted = {}
    for name, (kind, feats) in MODELLER.items():
        model = make_model(kind)
        model.fit(train[feats], train["vant"])
        raw_col = f"p_{name}_raw"
        test[raw_col] = model.predict_proba(test[feats])[:, 1]
        norm_col = f"p_{name}"
        test = _normalize(test, raw_col, norm_col)
        results["modeller"][name] = {
            **race_metrics(test, norm_col),
            "brier": brier(test, norm_col),
            "features": feats,
        }
        fitted[name] = {"model": model, "features": feats}
    marked_ll = results["modeller"]["marked"]["log_loss"]
    primary_ll = results["modeller"][PRIMAER]["log_loss"]
    results["gate3"] = {
        "primaermodell": PRIMAER,
        "kriterium": "primærmodell log-loss < marked log-loss på holdout",
        "passert": bool(primary_ll < marked_ll),
        "margin_log_loss": float(marked_ll - primary_ll),
    }
    return results, fitted, test


def save_models(fitted: dict, path: Path, cutoff: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        pickle.dump({"modeller": fitted, "cutoff": cutoff}, f)
