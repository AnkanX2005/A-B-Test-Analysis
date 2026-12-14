"""SCALABILITY - the PEEKING problem and sequential testing.

A fixed-sample test is only valid if you look at the result ONCE, at the planned end.
Checking every day and stopping at the first p < 0.05 makes false positives explode.
Group-sequential designs fix this by demanding stronger evidence at early looks.
"""
from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd
from scipy.stats import norm

from .analysis import two_proportion_ztest


def _null_z_paths(n_looks: int, n_sims: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Simulate z-statistics at equally spaced looks when there is NO true effect
    (a Brownian motion: independent normal increments, rescaled)."""
    rng = np.random.default_rng(seed)
    t = np.arange(1, n_looks + 1) / n_looks                     # information fractions
    increments = rng.standard_normal((n_sims, n_looks)) * np.sqrt(1.0 / n_looks)
    brownian = np.cumsum(increments, axis=1)
    return brownian / np.sqrt(t), t                              # z_k = B(t_k) / sqrt(t_k)


def calibrate_boundary_constant(n_looks: int, alpha: float, shape: str = "obf",
                                n_sims: int = 100000, seed: int = 7) -> float:
    """Find c so that the chance of EVER crossing the boundary under H0 equals alpha.
       'obf'    : boundary_k = c / sqrt(t_k)   (O'Brien-Fleming: very strict early, ~1.96 at the end)
       'pocock' : boundary_k = c               (same strictness at every look)"""
    z, t = _null_z_paths(n_looks, n_sims, seed)
    weight = np.sqrt(t) if shape == "obf" else np.ones_like(t)
    return float(np.quantile((np.abs(z) * weight).max(axis=1), 1 - alpha))


def boundaries(n_looks: int, alpha: float, shape: str = "obf", **kw) -> np.ndarray:
    c = calibrate_boundary_constant(n_looks, alpha, shape, **kw)
    t = np.arange(1, n_looks + 1) / n_looks
    return c / np.sqrt(t) if shape == "obf" else np.full(n_looks, c)


def peeking_simulation(n_looks: int, alpha: float, n_sims: int = 100000, seed: int = 11) -> Dict[str, float]:
    """How often do we declare a (false) winner when there is NO effect and we peek n_looks times?"""
    z, _ = _null_z_paths(n_looks, n_sims, seed)
    naive = float((np.abs(z) > norm.ppf(1 - alpha / 2)).any(axis=1).mean())
    obf = boundaries(n_looks, alpha, "obf", n_sims=n_sims)
    pocock = boundaries(n_looks, alpha, "pocock", n_sims=n_sims)
    return {"n_looks": n_looks, "alpha_nominal": alpha,
            "false_positive_rate_naive_peeking": naive,
            "false_positive_rate_obrien_fleming": float((np.abs(z) > obf).any(axis=1).mean()),
            "false_positive_rate_pocock": float((np.abs(z) > pocock).any(axis=1).mean())}


def interim_analysis(df: pd.DataFrame, cfg) -> pd.DataFrame:
    """Replay the experiment: what would z have been at each planned look (by users enrolled)?"""
    d = df.sort_values(cfg.time_col).reset_index(drop=True)
    bounds = boundaries(cfg.n_looks, cfg.alpha, "obf", n_sims=cfg.n_sims)
    rows = []
    for k in range(1, cfg.n_looks + 1):
        sub = d.iloc[: int(round(len(d) * k / cfg.n_looks))]
        c = sub[sub[cfg.group_col] == cfg.control_label]
        t = sub[sub[cfg.group_col] == cfg.treatment_label]
        r = two_proportion_ztest(int(c[cfg.primary_metric].sum()), len(c),
                                 int(t[cfg.primary_metric].sum()), len(t), cfg.alpha)
        rows.append({"look": k, "info_fraction": k / cfg.n_looks, "n_users": len(sub), "z": r.statistic,
                     "naive_boundary": float(norm.ppf(1 - cfg.alpha / 2)),
                     "obf_boundary": float(bounds[k - 1]),
                     "crosses_naive": abs(r.statistic) > norm.ppf(1 - cfg.alpha / 2),
                     "crosses_obf": abs(r.statistic) > bounds[k - 1]})
    return pd.DataFrame(rows)
