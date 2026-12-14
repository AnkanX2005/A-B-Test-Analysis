from abtest.decision import make_decision
from abtest.pipeline import run_pipeline
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_pipeline_end_to_end():
    res = run_pipeline(ROOT / "config" / "experiment.yaml", verbose=False)
    assert res["decision"].label in {"SHIP", "DON'T SHIP", "KEEP TESTING"}
    assert (ROOT / "reports" / "decision_memo.md").exists()
    assert res["srm"].passed


def test_decision_logic_srm_gate(cfg):
    class S: passed = False; observed = {}; p_value = 1e-9
    d = make_decision(cfg, S(), {"ztest": None}, [], {}, {"flagged": False})
    assert d.label == "DON'T SHIP"
