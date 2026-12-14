"""STEP 6 - turn the numbers into ONE of three recommendations.

SHIP            : real, practically meaningful win, experiment valid, guardrails safe
DON'T SHIP      : invalid test, harmful, guardrail broken, or effect too small to matter
KEEP TESTING    : inconclusive - the data cannot yet rule in or out a meaningful effect
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


@dataclass
class Decision:
    label: str
    headline: str
    reasons: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def make_decision(cfg, srm, primary, guardrails, design, novelty) -> Decision:
    pp = lambda x: f"{x * 100:+.2f} pp"
    warnings: List[str] = []

    # Gate 1: if randomisation is broken nothing else matters
    if not srm.passed:
        return Decision("DON'T SHIP", "The experiment is invalid (Sample Ratio Mismatch) - fix and re-run.",
                        [f"Group sizes {srm.observed} differ from the planned split (SRM p = {srm.p_value:.2e})."])

    z = primary["ztest"]
    ci_txt = f"95% CI {pp(z.ci_low)} to {pp(z.ci_high)}"

    failed = [g for g in guardrails if not g.passed]
    if novelty["flagged"]:
        warnings.append("Daily lift is trending down - a novelty effect may inflate the average; monitor after launch.")
    if not design["fully_powered"]:
        warnings.append(f"Sample ({design['n_actual_per_arm']:,}/arm) is below the planned "
                        f"{design['n_required_per_arm']:,}/arm.")

    # Gate 2: significant and positive
    if z.significant and z.abs_diff > 0:
        reasons = [f"Conversion {z.mean_control:.2%} -> {z.mean_treatment:.2%} ({pp(z.abs_diff)}, "
                   f"{z.rel_lift:+.1%} relative; {ci_txt}; p = {z.p_value:.2g})."]
        if failed:
            reasons += [f"Guardrail breached: {g.name} (worst-case harm {g.harm_upper_bound:+.4g} > tolerance {g.tolerance:g})."
                        for g in failed]
            return Decision("DON'T SHIP", "B wins on conversion but breaks a guardrail.", reasons, warnings)
        if z.abs_diff < cfg.practical_min_abs:
            reasons.append(f"Lift is below the practical minimum of {pp(cfg.practical_min_abs)}.")
            return Decision("DON'T SHIP", "Statistically real but too small to be worth shipping.", reasons, warnings)
        reasons.append(f"All {len(guardrails)} guardrails are within tolerance.")
        if z.ci_low < cfg.practical_min_abs:
            warnings.append(f"Lower end of the CI ({pp(z.ci_low)}) is under the practical minimum - true lift may be modest.")
        return Decision("SHIP", "Version B is a real, meaningful, safe improvement.", reasons, warnings)

    # Gate 3: significantly worse
    if z.significant and z.abs_diff < 0:
        return Decision("DON'T SHIP", "Version B is significantly worse than A.",
                        [f"Conversion {pp(z.abs_diff)} ({ci_txt}; p = {z.p_value:.2g})."], warnings)

    # Gate 4: not significant
    reasons = [f"Difference {pp(z.abs_diff)} is not statistically significant ({ci_txt}; p = {z.p_value:.2g})."]
    if z.ci_high < cfg.practical_min_abs:
        reasons.append(f"Even the optimistic end of the CI is below the practical minimum {pp(cfg.practical_min_abs)}.")
        return Decision("DON'T SHIP", "No meaningful effect - stop spending traffic on this idea.", reasons, warnings)
    reasons.append("The CI still includes effects worth shipping, so the test cannot rule them out.")
    return Decision("KEEP TESTING", "Inconclusive - collect more data.", reasons, warnings)
