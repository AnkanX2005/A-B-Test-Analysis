import numpy as np
import pytest
from statsmodels.stats.multitest import multipletests

from abtest import corrections
from abtest.data_generator import generate_experiment_data

P = np.array([0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.74])


@pytest.mark.parametrize("name,sm", [("bonferroni", "bonferroni"), ("holm", "holm"), ("fdr_bh", "fdr_bh")])
def test_matches_statsmodels(name, sm):
    mine = corrections._METHODS[name](P)
    ref = multipletests(P, method=sm)[1]
    assert mine == pytest.approx(ref)


def test_adjusted_never_smaller_than_raw():
    for f in corrections._METHODS.values():
        assert (f(P) >= P - 1e-12).all()


def test_multi_variant_only_real_winner_survives(cfg):
    raw = generate_experiment_data(n_users=60000, seed=9, dirty=False,
                                   relative_lifts={"control": 0, "B": 0.0, "C": 0.0, "D": 0.25})
    out = corrections.compare_variants(raw, cfg)
    winners = set(out.loc[out["significant_after_correction"], "variant"])
    assert "D" in winners and "B" not in winners and "C" not in winners
