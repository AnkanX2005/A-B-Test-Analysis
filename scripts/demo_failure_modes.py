"""Shows the pipeline catching 4 different situations (uses temp data, never touches your real files).
Run:  python scripts/demo_failure_modes.py"""
import sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from abtest import analysis, data_loader, decision, design, guardrails, sensitivity, validation  # noqa: E402
from abtest.config import load_config  # noqa: E402
from abtest.data_generator import generate_experiment_data  # noqa: E402

cfg = load_config(ROOT / "config" / "experiment.yaml")
SCENARIOS = {
    "1. Real +12% lift (the base case)": dict(n_users=32000, seed=42),
    "2. No real effect (A/A-like)": dict(n_users=32000, seed=3, relative_lifts={"control": 0, "treatment": 0.0}),
    "3. SRM bug: 8% of B users lost": dict(n_users=32000, seed=42, srm_drop=0.08),
    "4. Win that breaks page load (+400 ms)": dict(n_users=32000, seed=42, load_penalty_ms=400),
    "5. Under-powered (4,000 users)": dict(n_users=4000, seed=42),
}

for title, kw in SCENARIOS.items():
    df, _ = data_loader.clean_data(generate_experiment_data(**kw), cfg)
    shares = {"control": .5, "treatment": .5}
    srm = validation.check_srm(df["group"].value_counts(), shares, cfg.srm_alpha)
    des = design.design_summary(cfg, int(df["group"].value_counts().min()))
    primary = analysis.analyze_primary(df, cfg)
    guards = guardrails.evaluate_all(df, cfg)
    nov = sensitivity.novelty_effect_check(df, cfg)
    d = decision.make_decision(cfg, srm, primary, guards, des, nov)
    print(f"\n{title}\n   -> {d.label}: {d.headline}")
    for r in d.reasons:
        print("      *", r)
