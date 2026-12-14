"""STEP 3 - the statistical tests that answer "is B really different from A?".

Everything is written out by hand (not hidden inside a library call) so each formula
can be read and learned.  Unit tests cross-check every function against statsmodels/scipy.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from math import asin, exp, log, sqrt
from typing import Dict, Optional

import numpy as np
import pandas as pd
from scipy import stats


@dataclass
class TestResult:
    metric: str
    test: str
    n_control: int
    n_treatment: int
    mean_control: float
    mean_treatment: float
    abs_diff: float                 # treatment - control
    rel_lift: float                 # abs_diff / control mean
    ci_low: float                   # (1-alpha) confidence interval for abs_diff
    ci_high: float
    ci_level: float
    statistic: float                # z or t
    p_value: float
    effect_size: float
    effect_size_name: str
    alpha: float
    alternative: str
    rel_ci_low: Optional[float] = None
    rel_ci_high: Optional[float] = None

    @property
    def significant(self) -> bool:
        return self.p_value < self.alpha

    def to_dict(self) -> dict:
        d = asdict(self)
        d["significant"] = self.significant
        return d


def _p_value(stat: float, alternative: str, dist) -> float:
    """Turn a test statistic into a p-value for the chosen alternative hypothesis."""
    if alternative == "two-sided":
        return float(2 * dist.sf(abs(stat)))
    if alternative == "larger":
        return float(dist.sf(stat))
    if alternative == "smaller":
        return float(dist.cdf(stat))
    raise ValueError("alternative must be 'two-sided', 'larger' or 'smaller'")


def two_proportion_ztest(x_c: int, n_c: int, x_t: int, n_t: int, alpha: float = 0.05,
                         alternative: str = "two-sided", metric: str = "conversion") -> TestResult:
    """Two-proportion z-test (the right test for a yes/no metric such as 'converted').

    * p-value uses the POOLED standard error (valid under H0: both rates equal).
    * confidence interval uses the UNPOOLED standard error (we no longer assume H0).
    """
    p_c, p_t = x_c / n_c, x_t / n_t
    diff = p_t - p_c
    p_pool = (x_c + x_t) / (n_c + n_t)
    se_pool = sqrt(p_pool * (1 - p_pool) * (1 / n_c + 1 / n_t))
    z = diff / se_pool
    p_val = _p_value(z, alternative, stats.norm)

    se_unpooled = sqrt(p_c * (1 - p_c) / n_c + p_t * (1 - p_t) / n_t)
    z_crit = stats.norm.ppf(1 - alpha / 2)
    ci = (diff - z_crit * se_unpooled, diff + z_crit * se_unpooled)

    # relative lift CI: log risk-ratio (delta method)
    rel_ci = (None, None)
    if x_c > 0 and x_t > 0:
        se_log_rr = sqrt((1 - p_t) / x_t + (1 - p_c) / x_c)
        rr = log(p_t / p_c)
        rel_ci = (exp(rr - z_crit * se_log_rr) - 1, exp(rr + z_crit * se_log_rr) - 1)

    cohen_h = 2 * asin(sqrt(p_t)) - 2 * asin(sqrt(p_c))
    return TestResult(metric, "two-proportion z-test", n_c, n_t, p_c, p_t, diff,
                      diff / p_c if p_c else float("nan"), ci[0], ci[1], 1 - alpha, z, p_val,
                      cohen_h, "Cohen's h", alpha, alternative, rel_ci[0], rel_ci[1])


def welch_ttest(control: np.ndarray, treatment: np.ndarray, alpha: float = 0.05,
                alternative: str = "two-sided", metric: str = "revenue per user") -> TestResult:
    """Welch's t-test for a numeric metric (does NOT assume equal variances)."""
    c = pd.Series(control).dropna().to_numpy(dtype=float)
    t = pd.Series(treatment).dropna().to_numpy(dtype=float)
    n_c, n_t = len(c), len(t)
    m_c, m_t = c.mean(), t.mean()
    v_c, v_t = c.var(ddof=1), t.var(ddof=1)
    se = sqrt(v_c / n_c + v_t / n_t)
    diff = m_t - m_c
    t_stat = diff / se
    # Welch-Satterthwaite degrees of freedom
    df = (v_c / n_c + v_t / n_t) ** 2 / ((v_c / n_c) ** 2 / (n_c - 1) + (v_t / n_t) ** 2 / (n_t - 1))
    dist = stats.t(df)
    p_val = _p_value(t_stat, alternative, dist)
    t_crit = dist.ppf(1 - alpha / 2)
    ci = (diff - t_crit * se, diff + t_crit * se)
    pooled_sd = sqrt(((n_c - 1) * v_c + (n_t - 1) * v_t) / (n_c + n_t - 2))
    d = diff / pooled_sd if pooled_sd else float("nan")
    rel = diff / m_c if m_c else float("nan")
    # approximate relative CI: divide abs CI by control mean (ignores uncertainty in the denominator)
    rel_ci = (ci[0] / m_c, ci[1] / m_c) if m_c else (None, None)
    return TestResult(metric, "Welch t-test", n_c, n_t, m_c, m_t, diff, rel, ci[0], ci[1], 1 - alpha,
                      t_stat, p_val, d, "Cohen's d", alpha, alternative, rel_ci[0], rel_ci[1])


def chi_square_test(x_c: int, n_c: int, x_t: int, n_t: int) -> Dict[str, float]:
    """Chi-square test of independence on the 2x2 table (group x converted/not).
    For 2 groups it is mathematically identical to the two-sided z-test (chi2 = z^2)."""
    table = np.array([[x_t, n_t - x_t], [x_c, n_c - x_c]])
    chi2, p, dof, _ = stats.chi2_contingency(table, correction=False)
    return {"chi2": float(chi2), "p_value": float(p), "dof": int(dof),
            "phi": float(sqrt(chi2 / table.sum()))}


# ---- convenience wrappers that work on the DataFrame -------------------------------
def split_groups(df: pd.DataFrame, cfg) -> tuple[pd.DataFrame, pd.DataFrame]:
    return (df[df[cfg.group_col] == cfg.control_label],
            df[df[cfg.group_col] == cfg.treatment_label])


def analyze_primary(df: pd.DataFrame, cfg) -> Dict[str, object]:
    """Primary metric = conversion.  z-test is the official result; chi-square is a cross-check."""
    c, t = split_groups(df, cfg)
    x_c, n_c = int(c[cfg.primary_metric].sum()), len(c)
    x_t, n_t = int(t[cfg.primary_metric].sum()), len(t)
    z = two_proportion_ztest(x_c, n_c, x_t, n_t, cfg.alpha, cfg.alternative, "conversion rate")
    chi = chi_square_test(x_c, n_c, x_t, n_t)
    agree = abs(z.p_value - chi["p_value"]) < 1e-9 if cfg.alternative == "two-sided" else None
    return {"ztest": z, "chi_square": chi, "tests_agree": agree}


def analyze_secondary(df: pd.DataFrame, cfg) -> TestResult:
    """Secondary metric = revenue per user (zeros included), Welch t-test."""
    c, t = split_groups(df, cfg)
    return welch_ttest(c[cfg.revenue_col].to_numpy(), t[cfg.revenue_col].to_numpy(),
                       cfg.alpha, "two-sided", "revenue per user")
