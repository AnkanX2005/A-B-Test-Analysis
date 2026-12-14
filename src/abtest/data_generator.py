"""Creates a realistic SYNTHETIC e-commerce A/B-test dataset.

Why synthetic?  We know the true effect we planted (+12 % relative lift), so we can
check that the analysis recovers it.  The generator can also deliberately BREAK the
experiment (SRM bug, fading "novelty" effect) so the safety checks can be tested.
Any real CSV with the same columns can replace it - see README.
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np
import pandas as pd


def generate_experiment_data(
    n_users: int = 32000,
    seed: int = 42,
    baseline_rate: float = 0.10,
    relative_lifts: Optional[Dict[str, float]] = None,
    days: int = 14,
    load_penalty_ms: float = 25.0,
    srm_drop: float = 0.0,
    novelty_decay_days: Optional[float] = None,
    dirty: bool = True,
    start: str = "2026-11-01",
) -> pd.DataFrame:
    """Return one row per user.

    relative_lifts  : {arm_name: relative lift on conversion}; the arm with lift 0 is control.
    srm_drop        : fraction of NON-control users silently lost (simulates a logging bug).
    novelty_decay_days : if set, the lift fades as exp(-day / this) (novelty effect).
    dirty           : add a few duplicate rows and missing values, like real data.
    """
    if relative_lifts is None:
        relative_lifts = {"control": 0.0, "treatment": 0.12}
    rng = np.random.default_rng(seed)
    arms = list(relative_lifts.keys())

    # --- who is each user? -------------------------------------------------
    group = rng.choice(arms, size=n_users)                      # random assignment
    device = rng.choice(["mobile", "desktop"], size=n_users, p=[0.6, 0.4])
    user_type = rng.choice(["new", "returning"], size=n_users, p=[0.55, 0.45])
    day = rng.integers(0, days, size=n_users)
    seconds = rng.integers(0, 86400, size=n_users)
    ts = pd.Timestamp(start) + pd.to_timedelta(day * 86400 + seconds, unit="s")

    # --- conversion probability --------------------------------------------
    base_p = baseline_rate * np.where(device == "mobile", 0.85, 1.20) \
                           * np.where(user_type == "new", 0.78, 1.30)
    lift = np.array([relative_lifts[g] for g in group])
    is_variant = lift != 0                                      # True for every non-control user
    heterogeneity = np.where(device == "mobile", 1.2, 0.8)      # mobile benefits more
    if novelty_decay_days:
        lift = lift * np.exp(-day / novelty_decay_days)
    p = np.clip(base_p * (1 + lift * heterogeneity), 0, 0.95)
    converted = rng.random(n_users) < p

    # --- other metrics ------------------------------------------------------
    revenue = np.where(converted, rng.lognormal(3.7, 0.6, n_users), 0.0).round(2)
    page_load = np.clip(rng.normal(1800, 700, n_users), 200, None) + load_penalty_ms * is_variant
    bounced = (rng.random(n_users) < 0.35) & ~converted
    refunded = converted & (rng.random(n_users) < 0.05)

    df = pd.DataFrame({
        "user_id": [f"U{i:06d}" for i in range(n_users)],
        "group": group,
        "timestamp": ts,
        "device": device,
        "user_type": user_type,
        "converted": converted.astype(int),
        "revenue": revenue,
        "page_load_ms": page_load.round(0),
        "bounced": bounced.astype(int),
        "refunded": refunded.astype(int),
    })

    # --- optional bug: lose some treatment users (-> Sample Ratio Mismatch) --
    if srm_drop > 0:
        lose = (df["group"] != arms[0]) & (rng.random(len(df)) < srm_drop)
        df = df[~lose]

    # --- optional "dirt": duplicates + missing values -----------------------
    if dirty:
        dupes = df.sample(frac=0.004, random_state=seed)
        df = pd.concat([df, dupes], ignore_index=True)
        miss = rng.random(len(df)) < 0.005
        df.loc[miss, "page_load_ms"] = np.nan

    return df.sort_values("timestamp").reset_index(drop=True)
