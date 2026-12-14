"""Check each of the three outcomes of the decision engine using hand-made inputs."""
from types import SimpleNamespace as NS

from abtest.analysis import two_proportion_ztest
from abtest.decision import make_decision
from abtest.guardrails import GuardrailResult

OK = NS(passed=True, observed={}, p_value=0.5)
DESIGN = {"fully_powered": True, "n_actual_per_arm": 20000, "n_required_per_arm": 14751}
CALM = {"flagged": False}


def _z(x_c, x_t, n=20000):
    return {"ztest": two_proportion_ztest(x_c, n, x_t, n)}


def _guard(passed):
    return GuardrailResult("g", 1, 1, 0, 0, 0.5 if not passed else 0, 0.1, 0.5, passed)


def test_ship(cfg):
    assert make_decision(cfg, OK, _z(2000, 2400), [_guard(True)], DESIGN, CALM).label == "SHIP"


def test_guardrail_breach_blocks_ship(cfg):
    assert make_decision(cfg, OK, _z(2000, 2400), [_guard(False)], DESIGN, CALM).label == "DON'T SHIP"


def test_harmful_is_dont_ship(cfg):
    assert make_decision(cfg, OK, _z(2400, 2000), [_guard(True)], DESIGN, CALM).label == "DON'T SHIP"


def test_inconclusive_is_keep_testing(cfg):
    assert make_decision(cfg, OK, _z(200, 220, n=2000), [], DESIGN, CALM).label == "KEEP TESTING"


def test_precise_null_is_dont_ship(cfg):
    assert make_decision(cfg, OK, _z(20000, 20010, n=200000), [], DESIGN, CALM).label == "DON'T SHIP"
