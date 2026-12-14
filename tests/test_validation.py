import pandas as pd
from abtest import validation
from abtest.data_generator import generate_experiment_data
from abtest.data_loader import clean_data


def test_srm_passes_on_balanced_split():
    r = validation.check_srm(pd.Series({"control": 5000, "treatment": 5010}), {"control": .5, "treatment": .5})
    assert r.passed


def test_srm_detects_broken_split():
    r = validation.check_srm(pd.Series({"control": 5000, "treatment": 4500}), {"control": .5, "treatment": .5})
    assert not r.passed


def test_srm_on_generated_bug(cfg):
    df, _ = clean_data(generate_experiment_data(n_users=40000, seed=5, srm_drop=0.08), cfg)
    shares = {"control": .5, "treatment": .5}
    assert not validation.check_srm(df["group"].value_counts(), shares, 0.001).passed


def test_cleaning_removes_duplicates(cfg):
    raw = generate_experiment_data(n_users=5000, seed=2)
    clean, rep = clean_data(raw, cfg)
    assert clean["user_id"].is_unique and rep["duplicate_rows_removed"] > 0


def test_cleaning_drops_contaminated_users(cfg):
    raw = generate_experiment_data(n_users=2000, seed=2, dirty=False)
    twin = raw.iloc[[0]].copy()
    twin["group"] = "treatment" if raw.iloc[0]["group"] == "control" else "control"
    clean, rep = clean_data(pd.concat([raw, twin]), cfg)
    assert rep["contaminated_users_removed"] == 1 and raw.iloc[0]["user_id"] not in set(clean["user_id"])


def test_balance_check_runs(df_clean, cfg):
    res = validation.check_covariate_balance(df_clean, "group", cfg.segment_cols)
    assert all(r["passed"] for r in res)
