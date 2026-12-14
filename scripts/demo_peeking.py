"""Peeking demo.  Run:  python scripts/demo_peeking.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from abtest.sequential import boundaries, peeking_simulation  # noqa: E402

for k in (1, 2, 5, 10, 20):
    r = peeking_simulation(k, 0.05, n_sims=100000)
    print(f"{k:>2} looks | naive peeking FPR = {r['false_positive_rate_naive_peeking']:.1%} | "
          f"O'Brien-Fleming = {r['false_positive_rate_obrien_fleming']:.1%} | Pocock = {r['false_positive_rate_pocock']:.1%}")
print("\nO'Brien-Fleming z-boundaries for 5 looks:", boundaries(5, 0.05, "obf").round(2))
print("Pocock z-boundaries for 5 looks         :", boundaries(5, 0.05, "pocock").round(2))
