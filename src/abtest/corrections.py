"""SCALABILITY - testing many things at once inflates false positives.

If you run 20 independent tests at alpha = 0.05, the chance of at least one false
alarm is 1 - 0.95^20 = 64 %.  These functions correct the p-values.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .analysis import two_proportion_ztest


def bonferroni(p: np.ndarray) -> np.ndarray:
    """Multiply every p by the number of tests m (simple, strict, controls FWER)."""
    p = np.asarray(p, dtype=float)
    return np.minimum(p * len(p), 1.0)


def holm(p: np.ndarray) -> np.ndarray:
    """Holm step-down: always at least as powerful as Bonferroni, same FWER guarantee."""
    p = np.asarray(p, dtype=float)
    m = len(p)
    order = np.argsort(p)
    adj_sorted = np.minimum(np.maximum.accumulate((m - np.arange(m)) * p[order]), 1.0)
    out = np.empty(m)
    out[order] = adj_sorted
    return out


def benjamini_hochberg(p: np.ndarray) -> np.ndarray:
    """BH procedure: controls the False Discovery Rate (share of 'wins' that are fake)."""
    p = np.asarray(p, dtype=float)
    m = len(p)
    order = np.argsort(p)
    ranked = p[order] * m / (np.arange(m) + 1)
    adj_sorted = np.minimum(np.minimum.accumulate(ranked[::-1])[::-1], 1.0)
    out = np.empty(m)
    out[order] = adj_sorted
    return out


_METHODS = {"bonferroni": bonferroni, "holm": holm, "fdr_bh": benjamini_hochberg}


def adjust_pvalues(pvals, method: str = "holm", alpha: float = 0.05) -> pd.DataFrame:
    """Return a table with raw p, adjusted p, and the reject / don't-reject decision."""
    pvals = np.asarray(pvals, dtype=float)
    adj = _METHODS[method](pvals)
    return pd.DataFrame({"p_raw": pvals, "p_adj": adj, "reject": adj < alpha})


def compare_variants(df: pd.DataFrame, cfg, method: str = "holm") -> pd.DataFrame:
    """A/B/n test: every variant vs control on conversion, with multiple-comparison correction.
    Confidence intervals are Bonferroni-widened (alpha/m) so ALL intervals hold together."""
    variants = [g for g in sorted(df[cfg.group_col].unique()) if g != cfg.control_label]
    c = df[df[cfg.group_col] == cfg.control_label]
    x_c, n_c = int(c[cfg.primary_metric].sum()), len(c)
    m = len(variants)
    rows = []
    for v in variants:
        t = df[df[cfg.group_col] == v]
        r = two_proportion_ztest(x_c, n_c, int(t[cfg.primary_metric].sum()), len(t), cfg.alpha / m)
        rows.append({"variant": v, "n": len(t), "rate": r.mean_treatment, "control_rate": r.mean_control,
                     "abs_diff": r.abs_diff, "ci_low_simultaneous": r.ci_low,
                     "ci_high_simultaneous": r.ci_high, "p_raw": r.p_value})
    out = pd.DataFrame(rows)
    adj = adjust_pvalues(out["p_raw"].to_numpy(), method, cfg.alpha)
    out["p_adj"], out["significant_after_correction"] = adj["p_adj"], adj["reject"]
    return out
