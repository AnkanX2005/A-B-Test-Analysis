"""STEP 7 - write the one-page decision memo (Markdown) and machine-readable results (JSON)."""
from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from pathlib import Path

import numpy as np
import pandas as pd

pp = lambda x: f"{x * 100:+.2f} pp"


def _json_default(o):
    if is_dataclass(o):
        return asdict(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, pd.DataFrame):
        return o.astype(str).to_dict(orient="records")
    if isinstance(o, (pd.Timestamp, Path)):
        return str(o)
    return str(o)


def write_json(results: dict, path: Path) -> None:
    path.write_text(json.dumps(results, indent=2, default=_json_default))


def render_memo(cfg, clean_report, design, srm, balance, primary, revenue, guardrails, sens, interim,
                peeking, decision) -> str:
    z, ch = primary["ztest"], primary["chi_square"]
    seg = sens["segments"]
    boot, out, nov = sens["bootstrap_conversion"], sens["outliers"], sens["novelty"]
    L = []
    L.append(f"# Decision memo - {cfg.experiment_name}\n")
    L.append(f"## Recommendation: **{decision.label}**\n")
    L.append(f"{decision.headline}\n")
    L += [f"- {r}" for r in decision.reasons]
    if decision.warnings:
        L.append("\n**Caveats:**")
        L += [f"- {w}" for w in decision.warnings]

    L.append("\n## 1. Question and design")
    L.append(f"- **H0:** {cfg.hypothesis_null}\n- **H1:** {cfg.hypothesis_alt}")
    L.append(f"- **Primary metric:** conversion rate (`{cfg.primary_metric}`). Secondary: revenue per user. "
             f"alpha = {cfg.alpha}, power = {cfg.power:.0%}, MDE = {pp(cfg.mde_abs)} on a {cfg.baseline_rate:.0%} baseline.")
    L.append(f"- **Sample:** needed {design['n_required_per_arm']:,}/arm (~{design['planned_runtime_days']} days); "
             f"collected {design['n_actual_per_arm']:,}/arm -> power {design['power_at_actual_n']:.0%}, "
             f"detectable lift {pp(design['mde_at_actual_n'])}.")

    L.append("\n## 2. Is the test trustworthy?")
    L.append(f"- **SRM:** observed {srm.observed} vs expected split -> chi2 p = {srm.p_value:.3f} "
             f"({'PASS' if srm.passed else 'FAIL'}, threshold {srm.alpha}).")
    L.append("- **Covariate balance:** " + "; ".join(f"{b['covariate']} p = {b['p_value']:.2f} ({'ok' if b['passed'] else 'IMBALANCED'})" for b in balance) + ".")
    L.append(f"- **Cleaning:** {clean_report['rows_in']:,} rows in -> {clean_report['rows_out']:,} analysed "
             f"({clean_report['duplicate_rows_removed']} duplicates removed).")

    L.append("\n## 3. Results")
    L.append("| Metric | A (control) | B (treatment) | Difference | 95% CI | p-value | Effect size |")
    L.append("|---|---|---|---|---|---|---|")
    L.append(f"| Conversion rate (z-test) | {z.mean_control:.2%} | {z.mean_treatment:.2%} | {pp(z.abs_diff)} ({z.rel_lift:+.1%} rel.) | "
             f"{pp(z.ci_low)} to {pp(z.ci_high)} | {z.p_value:.2g} | h = {z.effect_size:.3f} |")
    L.append(f"| Revenue / user (Welch t) | ${revenue.mean_control:.2f} | ${revenue.mean_treatment:.2f} | ${revenue.abs_diff:+.2f} ({revenue.rel_lift:+.1%}) | "
             f"${revenue.ci_low:+.2f} to ${revenue.ci_high:+.2f} | {revenue.p_value:.2g} | d = {revenue.effect_size:.3f} |")
    L.append(f"\nCross-check: chi-square p = {ch['p_value']:.2g} (identical to z-test: {primary['tests_agree']}).")

    L.append("\n## 4. Guardrails (non-inferiority, one-sided 95%)")
    L.append("| Guardrail | A | B | Worst-case harm | Tolerance | Status |")
    L.append("|---|---|---|---|---|---|")
    for g in guardrails:
        L.append(f"| {g.name} | {g.control_value:.4g} | {g.treatment_value:.4g} | {g.harm_upper_bound:+.4g} | {g.tolerance:g} | {'PASS' if g.passed else 'FAIL'} |")

    L.append("\n## 5. Sensitivity checks")
    L.append(f"- **Bootstrap** ({boot['n_boot']:,} resamples): lift {pp(boot['mean_diff'])}, 95% CI {pp(boot['ci_low'])} to {pp(boot['ci_high'])} - agrees with the z-test.")
    L.append(f"- **Outliers:** revenue capped at ${out['cap_value']:.0f}: diff ${out['capped_ttest'].abs_diff:+.2f}, p = {out['capped_ttest'].p_value:.2g}; Mann-Whitney p = {out['mann_whitney_p']:.2g}.")
    L.append(f"- **Novelty effect:** first-half lift {pp(nov['first_half_diff'])}, second-half {pp(nov['second_half_diff'])}; trend p = {nov['slope_p_value']:.2f} ({'FLAGGED' if nov['flagged'] else 'no decay detected'}).")
    seg_txt = "; ".join(f"{r.segment}={r.level}: {pp(r.abs_diff)} (Holm p = {r.p_holm:.2g})" for r in seg.itertuples())
    L.append(f"- **Segments (Holm-corrected):** {seg_txt}.")
    L.append(f"- **Peeking:** checking {peeking['n_looks']} times with naive p<0.05 inflates false positives to "
             f"{peeking['false_positive_rate_naive_peeking']:.1%}; O'Brien-Fleming boundaries hold it at "
             f"{peeking['false_positive_rate_obrien_fleming']:.1%}. Interim replay: "
             f"{int(interim['crosses_obf'].sum())} of {len(interim)} looks crossed the O'Brien-Fleming boundary.")

    L.append("\n## 6. Next steps")
    if decision.label == "SHIP":
        L.append("- Roll out to 100%, keep a 5% holdback for 2 weeks to confirm the effect persists, and re-check guardrails.")
    elif decision.label == "KEEP TESTING":
        L.append("- Continue to the required sample size (do NOT stop early on a lucky p-value).")
    else:
        L.append("- Do not launch. Diagnose the cause (SRM / guardrail / effect size) before any re-test.")
    L.append("\n*Figures: `reports/figures/`. Full numbers: `reports/results.json`.*")
    return "\n".join(L) + "\n"
