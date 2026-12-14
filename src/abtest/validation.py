"""STEP 2 - is the experiment itself trustworthy?  (randomisation checks)

If the traffic split is not what we planned (Sample Ratio Mismatch, SRM), something is
broken - bucketing bug, bot filter hitting one side, logging loss - and NO result
from that test can be trusted, however significant it looks.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import pandas as pd
from scipy.stats import chi2_contingency, chisquare


@dataclass
class SRMResult:
    observed: Dict[str, int]
    expected: Dict[str, float]
    chi2: float
    p_value: float
    alpha: float
    passed: bool


def check_srm(counts: pd.Series, expected_shares: Dict[str, float], alpha: float = 0.001) -> SRMResult:
    """Chi-square goodness-of-fit: do the observed group sizes match the planned split?"""
    labels = list(expected_shares.keys())
    observed = [int(counts.get(l, 0)) for l in labels]
    total = sum(observed)
    expected = [expected_shares[l] * total for l in labels]
    chi2, p = chisquare(f_obs=observed, f_exp=expected)
    return SRMResult(dict(zip(labels, observed)), dict(zip(labels, expected)),
                     float(chi2), float(p), alpha, bool(p >= alpha))


def check_covariate_balance(df: pd.DataFrame, group_col: str, cols: List[str],
                            alpha: float = 0.01) -> List[dict]:
    """Randomisation should give both groups the same mix of device, user type, etc.
    Chi-square test of independence between group and each category column."""
    out = []
    for col in cols:
        table = pd.crosstab(df[group_col], df[col])
        chi2, p, _, _ = chi2_contingency(table)
        out.append({"covariate": col, "chi2": float(chi2), "p_value": float(p), "passed": bool(p >= alpha)})
    return out


def daily_srm(df: pd.DataFrame, cfg) -> pd.DataFrame:
    """Run the SRM test separately for each day (catches bugs that appear only on some days)."""
    shares = {cfg.control_label: 1 - cfg.treatment_share, cfg.treatment_label: cfg.treatment_share}
    rows = []
    for day, sub in df.groupby(df[cfg.time_col].dt.date):
        r = check_srm(sub[cfg.group_col].value_counts(), shares, cfg.srm_alpha)
        rows.append({"day": day, "n": len(sub), "p_value": r.p_value, "flagged": not r.passed})
    return pd.DataFrame(rows)
