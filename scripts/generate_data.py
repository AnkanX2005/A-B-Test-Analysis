"""Write a fresh synthetic CSV.  Run:  python scripts/generate_data.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from abtest.config import load_config  # noqa: E402
from abtest.data_generator import generate_experiment_data  # noqa: E402

cfg = load_config(ROOT / "config" / "experiment.yaml")
out = cfg.path(cfg.data_path)
out.parent.mkdir(parents=True, exist_ok=True)
generate_experiment_data(**cfg.generator).to_csv(out, index=False)
print("wrote", out)
