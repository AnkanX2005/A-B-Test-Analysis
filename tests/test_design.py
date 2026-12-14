import pytest
from abtest import design


def test_sample_size_matches_known_value():
    # 10% -> 11%, alpha .05, power .8  ->  about 14,750 per arm (textbook value)
    assert design.sample_size_proportions(0.10, 0.11) == pytest.approx(14750, abs=60)


def test_manual_formula_agrees_with_statsmodels():
    a = design.sample_size_proportions(0.10, 0.11)
    b = design.sample_size_proportions_statsmodels(0.10, 0.11)
    assert abs(a - b) / a < 0.02


def test_power_at_required_n_is_about_target():
    n = design.sample_size_proportions(0.10, 0.11)
    assert design.achieved_power(n, 0.10, 0.11) == pytest.approx(0.80, abs=0.01)


def test_mde_roundtrip():
    n = design.sample_size_proportions(0.10, 0.11)
    assert design.minimum_detectable_effect(n, 0.10) == pytest.approx(0.01, abs=0.0006)


def test_bigger_effect_needs_fewer_users():
    assert design.sample_size_proportions(0.1, 0.13) < design.sample_size_proportions(0.1, 0.11)


def test_sample_size_means():
    assert design.sample_size_means(sd=10, delta=1) == pytest.approx(1568, abs=3)
