"""STEP 4 - guardrail metrics: "did B win by breaking something else?"

Guardrails are tested with a NON-INFERIORITY logic: we require evidence that any harm
is SMALLER than a tolerance we chose in advance.  Uncertain (wide interval) = not safe.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import sqrt
from typing import List

import pandas as pd
from scipy import stats

from .config import GuardrailSpec
from .analysis import split_groups


@dataclass
class GuardrailResult:
    name: str
    control_value: float
    treatment_value: float
    diff: float
    harm: float            # diff, sign-flipped so that positive always means "worse"
    harm_upper_bound: float
    tolerance: float
    p_value: float         # H0: harm >= tolerance   vs   H1: harm < tolerance
    passed: bool


def evaluate_guardrail(df: pd.DataFrame, spec: GuardrailSpec, cfg) -> GuardrailResult:
    sub = df[df[spec.subset_column] == 1] if spec.subset_column else df
    c, t = split_groups(sub, cfg)
    c, t = c[spec.column].dropna(), t[spec.column].dropna()
    n_c, n_t = len(c), len(t)
    m_c, m_t = c.mean(), t.mean()
    diff = m_t - m_c

    if spec.kind == "proportion":
        se = sqrt(m_c * (1 - m_c) / n_c + m_t * (1 - m_t) / n_t)
        dist = stats.norm
    else:  # "mean": Welch standard error and degrees of freedom
        v_c, v_t = c.var(ddof=1), t.var(ddof=1)
        se = sqrt(v_c / n_c + v_t / n_t)
        df_w = (v_c / n_c + v_t / n_t) ** 2 / ((v_c / n_c) ** 2 / (n_c - 1) + (v_t / n_t) ** 2 / (n_t - 1))
        dist = stats.t(df_w)

    sign = 1 if spec.higher_is_worse else -1
    harm = sign * diff
    upper = harm + dist.ppf(1 - cfg.alpha) * se          # one-sided (1-alpha) upper bound on harm
    p_val = float(dist.cdf((harm - spec.tolerance) / se))
    return GuardrailResult(spec.name, float(m_c), float(m_t), float(diff), float(harm), float(upper),
                           spec.tolerance, p_val, bool(upper <= spec.tolerance))


def evaluate_all(df: pd.DataFrame, cfg) -> List[GuardrailResult]:
    return [evaluate_guardrail(df, g, cfg) for g in cfg.guardrails]
