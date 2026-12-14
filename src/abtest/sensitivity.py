"""STEP 5 - sensitivity checks: does the conclusion survive when we look at it differently?"""
from __future__ import annotations

from typing import Callable, Dict, List

import numpy as np
import pandas as pd
from scipy import stats

from .analysis import split_groups, two_proportion_ztest, welch_ttest
from .corrections import holm


def segment_analysis(df: pd.DataFrame, cfg) -> pd.DataFrame:
    """Repeat the conversion test inside each segment (device, new/returning ...).
    Because we run many tests, p-values are Holm-adjusted.  Segments EXPLAIN a result;
    they should never be mined to RESCUE a failed one."""
    rows = []
    for col in cfg.segment_cols:
        level_rows = []
        for level, sub in df.groupby(col):
            c, t = split_groups(sub, cfg)
            r = two_proportion_ztest(int(c[cfg.primary_metric].sum()), len(c),
                                     int(t[cfg.primary_metric].sum()), len(t), cfg.alpha)
            level_rows.append({"segment": col, "level": level, "n": len(sub),
                               "control_rate": r.mean_control, "treatment_rate": r.mean_treatment,
                               "abs_diff": r.abs_diff, "ci_low": r.ci_low, "ci_high": r.ci_high,
                               "p_raw": r.p_value, "_se": (r.ci_high - r.ci_low) / (2 * stats.norm.ppf(1 - cfg.alpha / 2))})
        # heterogeneity test (only when the column has exactly two levels)
        if len(level_rows) == 2:
            a, b = level_rows
            z = (a["abs_diff"] - b["abs_diff"]) / np.sqrt(a["_se"] ** 2 + b["_se"] ** 2)
            het_p = float(2 * stats.norm.sf(abs(z)))
            for r_ in level_rows:
                r_["heterogeneity_p"] = het_p
        rows.extend(level_rows)
    out = pd.DataFrame(rows).drop(columns="_se")
    out["p_holm"] = holm(out["p_raw"].to_numpy())
    out["significant_after_holm"] = out["p_holm"] < cfg.alpha
    return out


def bootstrap_diff(control: np.ndarray, treatment: np.ndarray, n_boot: int = 2000,
                   seed: int = 42, alpha: float = 0.05, stat: Callable = np.mean,
                   chunk: int = 250) -> Dict[str, float]:
    """Non-parametric bootstrap: resample users WITH replacement many times and watch how the
    difference in means wobbles.  Needs no formula, so it checks the z/t results independently."""
    rng = np.random.default_rng(seed)
    control, treatment = np.asarray(control, float), np.asarray(treatment, float)
    diffs: List[np.ndarray] = []
    done = 0
    while done < n_boot:
        k = min(chunk, n_boot - done)
        ci = rng.integers(0, len(control), size=(k, len(control)))
        ti = rng.integers(0, len(treatment), size=(k, len(treatment)))
        diffs.append(stat(treatment[ti], axis=1) - stat(control[ci], axis=1))
        done += k
    d = np.concatenate(diffs)
    return {"mean_diff": float(d.mean()), "ci_low": float(np.quantile(d, alpha / 2)),
            "ci_high": float(np.quantile(d, 1 - alpha / 2)), "n_boot": int(n_boot)}


def outlier_robustness(df: pd.DataFrame, cfg) -> Dict[str, object]:
    """Revenue is heavy-tailed: a few huge orders can fake a win.  Re-test with
    (a) revenue capped at the 99th percentile of purchases and (b) rank-based Mann-Whitney U."""
    c, t = split_groups(df, cfg)
    rev = df[cfg.revenue_col]
    cap = float(np.percentile(rev[rev > 0], 99))
    capped = welch_ttest(c[cfg.revenue_col].clip(upper=cap).to_numpy(),
                         t[cfg.revenue_col].clip(upper=cap).to_numpy(), cfg.alpha,
                         metric="revenue per user (capped at p99)")
    u = stats.mannwhitneyu(t[cfg.revenue_col], c[cfg.revenue_col], alternative="two-sided")
    return {"cap_value": cap, "capped_ttest": capped, "mann_whitney_p": float(u.pvalue)}


def novelty_effect_check(df: pd.DataFrame, cfg) -> Dict[str, object]:
    """Users often click on anything NEW at first.  If the daily lift trends downward the
    long-run effect is smaller than the average we measured."""
    d = df.assign(day=df[cfg.time_col].dt.floor("D"))
    rows = []
    for day, sub in d.groupby("day"):
        c, t = split_groups(sub, cfg)
        rows.append({"day": day, "n": len(sub),
                     "diff": t[cfg.primary_metric].mean() - c[cfg.primary_metric].mean()})
    daily = pd.DataFrame(rows)
    daily["day_index"] = np.arange(len(daily))
    reg = stats.linregress(daily["day_index"], daily["diff"])
    half = len(daily) // 2
    return {"daily": daily, "slope_per_day": float(reg.slope), "slope_p_value": float(reg.pvalue),
            "first_half_diff": float(daily["diff"][:half].mean()),
            "second_half_diff": float(daily["diff"][half:].mean()),
            "flagged": bool(reg.slope < 0 and reg.pvalue < cfg.alpha)}


def run_sensitivity(df: pd.DataFrame, cfg) -> Dict[str, object]:
    c, t = split_groups(df, cfg)
    return {
        "segments": segment_analysis(df, cfg),
        "bootstrap_conversion": bootstrap_diff(c[cfg.primary_metric].to_numpy(),
                                               t[cfg.primary_metric].to_numpy(),
                                               cfg.n_boot, cfg.seed, cfg.alpha),
        "outliers": outlier_robustness(df, cfg),
        "novelty": novelty_effect_check(df, cfg),
    }
