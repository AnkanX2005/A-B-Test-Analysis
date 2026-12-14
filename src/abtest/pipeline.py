"""The ORCHESTRATOR: runs every step in order and passes results from one module to the next."""
from __future__ import annotations

from pathlib import Path
from typing import Dict

from . import (analysis, data_generator, data_loader, decision, design, guardrails, plots, report,
               sensitivity, sequential, validation)
from .config import Config, load_config


def run_pipeline(config_path: str | Path, verbose: bool = True) -> Dict[str, object]:
    log = print if verbose else (lambda *a, **k: None)
    cfg: Config = load_config(config_path)
    out_dir = cfg.path(cfg.output_dir)
    fig_dir = out_dir / "figures"

    # 0. data: generate synthetic data if the CSV is not there yet
    data_file = cfg.path(cfg.data_path)
    if not data_file.exists():
        log(f"[0] {data_file.name} not found -> generating synthetic data")
        data_file.parent.mkdir(parents=True, exist_ok=True)
        data_generator.generate_experiment_data(**cfg.generator).to_csv(data_file, index=False)

    # 1. load + clean
    raw = data_loader.load_data(data_file, cfg.time_col)
    df, clean_report = data_loader.clean_data(raw, cfg)
    cfg.path("data/processed").mkdir(parents=True, exist_ok=True)
    df.to_csv(cfg.path("data/processed/ab_test_clean.csv"), index=False)
    log(f"[1] cleaned data: {clean_report}")

    # 2. design
    n_arm = int(df[cfg.group_col].value_counts().min())
    des = design.design_summary(cfg, n_arm)
    log(f"[2] design: need {des['n_required_per_arm']:,}/arm, have {n_arm:,}/arm, power {des['power_at_actual_n']:.1%}")

    # 3. randomisation checks
    shares = {cfg.control_label: 1 - cfg.treatment_share, cfg.treatment_label: cfg.treatment_share}
    srm = validation.check_srm(df[cfg.group_col].value_counts(), shares, cfg.srm_alpha)
    balance = validation.check_covariate_balance(df, cfg.group_col, cfg.segment_cols)
    daily = validation.daily_srm(df, cfg)
    log(f"[3] SRM p = {srm.p_value:.4f} -> {'PASS' if srm.passed else 'FAIL'}; days flagged: {int(daily['flagged'].sum())}")

    # 4. primary + secondary tests
    primary = analysis.analyze_primary(df, cfg)
    revenue = analysis.analyze_secondary(df, cfg)
    z = primary["ztest"]
    log(f"[4] conversion {z.mean_control:.2%} -> {z.mean_treatment:.2%}, diff {z.abs_diff:+.4f}, p = {z.p_value:.3g}")

    # 5. guardrails
    guards = guardrails.evaluate_all(df, cfg)
    log("[5] guardrails: " + ", ".join(f"{g.name}={'PASS' if g.passed else 'FAIL'}" for g in guards))

    # 6. sensitivity
    sens = sensitivity.run_sensitivity(df, cfg)
    log("[6] sensitivity checks done")

    # 7. sequential / peeking
    interim = sequential.interim_analysis(df, cfg)
    peeking = sequential.peeking_simulation(cfg.n_looks, cfg.alpha, cfg.n_sims)
    log(f"[7] naive peeking false-positive rate = {peeking['false_positive_rate_naive_peeking']:.1%}")

    # 8. decision
    dec = decision.make_decision(cfg, srm, primary, guards, des, sens["novelty"])
    log(f"[8] DECISION: {dec.label} - {dec.headline}")

    # 9. outputs
    figs = {
        "power": plots.plot_power(cfg, des, fig_dir / "power_curve.png"),
        "conversion": plots.plot_conversion(df, cfg, fig_dir / "conversion.png"),
        "segments": plots.plot_segments(sens["segments"], primary, fig_dir / "segments.png"),
        "daily": plots.plot_daily(sens["novelty"], fig_dir / "daily_lift.png"),
        "sequential": plots.plot_sequential(interim, fig_dir / "sequential.png"),
        "peeking": plots.plot_peeking(peeking, fig_dir / "peeking.png"),
    }
    memo = report.render_memo(cfg, clean_report, des, srm, balance, primary, revenue, guards, sens,
                              interim, peeking, dec)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "decision_memo.md").write_text(memo)
    results = {"clean_report": clean_report, "design": des, "srm": srm, "balance": balance,
               "daily_srm": daily, "primary": primary, "revenue": revenue, "guardrails": guards,
               "sensitivity": sens, "interim": interim, "peeking": peeking, "decision": dec, "figures": figs}
    report.write_json(results, out_dir / "results.json")
    log(f"[9] wrote {out_dir/'decision_memo.md'}")
    results["memo"] = memo
    return results
