from abtest import sequential


def test_naive_peeking_inflates_false_positives():
    r = sequential.peeking_simulation(n_looks=5, alpha=0.05, n_sims=40000)
    assert r["false_positive_rate_naive_peeking"] > 0.10
    assert abs(r["false_positive_rate_obrien_fleming"] - 0.05) < 0.01


def test_obf_boundaries_are_stricter_early():
    b = sequential.boundaries(5, 0.05, "obf", n_sims=40000)
    assert b[0] > b[-1] > 1.9 and list(b) == sorted(b, reverse=True)
