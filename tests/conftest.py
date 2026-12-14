import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from abtest.config import load_config  # noqa: E402
from abtest.data_generator import generate_experiment_data  # noqa: E402


@pytest.fixture(scope="session")
def cfg():
    return load_config(ROOT / "config" / "experiment.yaml")


@pytest.fixture(scope="session")
def df_clean(cfg):
    from abtest.data_loader import clean_data
    raw = generate_experiment_data(n_users=20000, seed=1)
    return clean_data(raw, cfg)[0]
