import numpy as np
import pytest
from scipy import stats
from statsmodels.stats.proportion import proportions_ztest

from abtest import analysis


def test_ztest_matches_statsmodels():
    r = analysis.two_proportion_ztest(1000, 10000, 1100, 10000)
    z, p = proportions_ztest([1100, 1000], [10000, 10000])
    assert r.statistic == pytest.approx(z, rel=1e-9)
    assert r.p_value == pytest.approx(p, rel=1e-9)


def test_chi_square_equals_z_squared():
    r = analysis.two_proportion_ztest(900, 9000, 1000, 9000)
    c = analysis.chi_square_test(900, 9000, 1000, 9000)
    assert c["chi2"] == pytest.approx(r.statistic ** 2, rel=1e-9)
    assert c["p_value"] == pytest.approx(r.p_value, rel=1e-9)


def test_ci_contains_point_estimate_and_matches_significance():
    r = analysis.two_proportion_ztest(1000, 10000, 1100, 10000)
    assert r.ci_low < r.abs_diff < r.ci_high
    assert r.significant == (r.ci_low > 0 or r.ci_high < 0)


def test_no_difference_gives_large_p():
    r = analysis.two_proportion_ztest(1000, 10000, 1000, 10000)
    assert r.abs_diff == 0 and r.p_value == pytest.approx(1.0)


def test_one_sided_p_is_half_of_two_sided():
    two = analysis.two_proportion_ztest(1000, 10000, 1100, 10000)
    one = analysis.two_proportion_ztest(1000, 10000, 1100, 10000, alternative="larger")
    assert one.p_value == pytest.approx(two.p_value / 2, rel=1e-9)


def test_welch_matches_scipy():
    rng = np.random.default_rng(0)
    a, b = rng.normal(10, 2, 500), rng.normal(10.5, 4, 700)
    r = analysis.welch_ttest(a, b)
    s = stats.ttest_ind(b, a, equal_var=False)
    assert r.statistic == pytest.approx(s.statistic, rel=1e-9)
    assert r.p_value == pytest.approx(s.pvalue, rel=1e-9)


def test_false_positive_rate_is_about_alpha():
    """Run 2000 A/A tests (no real effect): about 5 % should be 'significant'."""
    rng = np.random.default_rng(3)
    x = rng.binomial(5000, 0.1, size=(2000, 2))
    hits = sum(analysis.two_proportion_ztest(a, 5000, b, 5000).significant for a, b in x)
    assert 0.035 < hits / 2000 < 0.065


def test_primary_pipeline_function(df_clean, cfg):
    out = analysis.analyze_primary(df_clean, cfg)
    assert out["tests_agree"] is True
    assert out["ztest"].abs_diff > 0
