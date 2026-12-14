"""STEP 1 - experiment design: how many users do we need, and for how long?

Done BEFORE looking at results.  Deciding sample size after peeking at the data
is one of the most common ways people fool themselves.
"""
from __future__ import annotations

from math import asin, ceil, sin, sqrt
from typing import Dict

import numpy as np
from scipy.stats import norm
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import proportion_effectsize


def sample_size_proportions(p1: float, p2: float, alpha: float = 0.05, power: float = 0.8,
                            alternative: str = "two-sided") -> int:
    """Users needed PER ARM to tell conversion rate p1 from p2 (classic pooled formula).

        n = ( z_a * sqrt(2 * pbar * (1-pbar))  +  z_b * sqrt(p1(1-p1) + p2(1-p2)) )^2 / (p2-p1)^2
    """
    z_a = norm.ppf(1 - alpha / 2) if alternative == "two-sided" else norm.ppf(1 - alpha)
    z_b = norm.ppf(power)
    pbar = (p1 + p2) / 2
    numerator = (z_a * sqrt(2 * pbar * (1 - pbar)) + z_b * sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
    return ceil(numerator / (p2 - p1) ** 2)


def sample_size_proportions_statsmodels(p1: float, p2: float, alpha: float = 0.05,
                                        power: float = 0.8) -> int:
    """Same question answered with statsmodels (Cohen's h).  Used as a cross-check."""
    h = proportion_effectsize(p2, p1)
    n = NormalIndPower().solve_power(effect_size=h, alpha=alpha, power=power, ratio=1.0,
                                     alternative="two-sided")
    return ceil(n)


def sample_size_means(sd: float, delta: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Users per arm to detect a difference `delta` in a MEAN (e.g. revenue/user) with std-dev `sd`."""
    z_a, z_b = norm.ppf(1 - alpha / 2), norm.ppf(power)
    return ceil(2 * ((z_a + z_b) * sd / delta) ** 2)


def achieved_power(n_per_arm: int, p1: float, p2: float, alpha: float = 0.05) -> float:
    """Probability of detecting the true difference p1 -> p2 with n_per_arm users per arm."""
    h = proportion_effectsize(p2, p1)
    return float(NormalIndPower().power(effect_size=h, nobs1=n_per_arm, alpha=alpha, ratio=1.0))


def minimum_detectable_effect(n_per_arm: int, baseline: float, alpha: float = 0.05,
                              power: float = 0.8) -> float:
    """Smallest ABSOLUTE lift we could reliably detect with n_per_arm users per arm."""
    h = NormalIndPower().solve_power(effect_size=None, nobs1=n_per_arm, alpha=alpha,
                                     power=power, ratio=1.0)
    p2 = sin(h / 2 + asin(sqrt(baseline))) ** 2        # invert h = 2asin(sqrt p2) - 2asin(sqrt p1)
    return float(p2 - baseline)


def power_curve(baseline: float, mde_abs: float, alpha: float, n_grid: np.ndarray) -> np.ndarray:
    """Power at each sample size in n_grid (used for the power plot)."""
    return np.array([achieved_power(int(n), baseline, baseline + mde_abs, alpha) for n in n_grid])


def design_summary(cfg, n_actual_per_arm: int) -> Dict[str, float]:
    """All design numbers in one dict for the report."""
    p1, p2 = cfg.baseline_rate, cfg.baseline_rate + cfg.mde_abs
    n_req = sample_size_proportions(p1, p2, cfg.alpha, cfg.power, cfg.alternative)
    return {
        "baseline_rate": p1,
        "target_rate": p2,
        "mde_abs": cfg.mde_abs,
        "mde_rel": cfg.mde_abs / p1,
        "alpha": cfg.alpha,
        "power_target": cfg.power,
        "n_required_per_arm": n_req,
        "n_required_per_arm_statsmodels": sample_size_proportions_statsmodels(p1, p2, cfg.alpha, cfg.power),
        "n_required_total": 2 * n_req,
        "planned_runtime_days": ceil(2 * n_req / cfg.daily_traffic),
        "n_actual_per_arm": n_actual_per_arm,
        "power_at_actual_n": achieved_power(n_actual_per_arm, p1, p2, cfg.alpha),
        "mde_at_actual_n": minimum_detectable_effect(n_actual_per_arm, p1, cfg.alpha, cfg.power),
        "fully_powered": n_actual_per_arm >= n_req,
    }
