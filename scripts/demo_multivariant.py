"""A/B/n demo: 4 variants vs control, with multiple-comparison correction.
Run:  python scripts/demo_multivariant.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
from abtest.config import load_config  # noqa: E402
from abtest.corrections import benjamini_hochberg, bonferroni, compare_variants, holm  # noqa: E402
from abtest.data_generator import generate_experiment_data  # noqa: E402

cfg = load_config(ROOT / "config" / "experiment.yaml")
df = generate_experiment_data(n_users=100000, seed=21, dirty=False,
                              relative_lifts={"control": 0, "B": 0.0, "C": 0.04, "D": 0.0, "E": 0.15})
print(compare_variants(df, cfg, "holm").round(4).to_string(index=False))

p = compare_variants(df, cfg)["p_raw"].to_numpy()
print("\nraw p      :", np.round(p, 4))
print("bonferroni :", np.round(bonferroni(p), 4))
print("holm       :", np.round(holm(p), 4))
print("fdr_bh     :", np.round(benjamini_hochberg(p), 4))
print("\nFamily-wise false-alarm chance with m tests at alpha=.05 and no correction:")
for m in (1, 4, 10, 20):
    print(f"   m={m:>2}: {1 - 0.95 ** m:.0%}")
