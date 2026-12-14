"""Command-line entry point:   python run_analysis.py [--config config/experiment.yaml] [--fresh]"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from abtest.pipeline import run_pipeline  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description="Run the full A/B test analysis pipeline.")
    ap.add_argument("--config", default=str(ROOT / "config" / "experiment.yaml"))
    ap.add_argument("--fresh", action="store_true", help="delete the CSV first so synthetic data is regenerated")
    args = ap.parse_args()
    if args.fresh:
        (ROOT / "data" / "raw" / "ab_test_data.csv").unlink(missing_ok=True)
    res = run_pipeline(args.config)
    print("\n" + "=" * 70 + "\n" + res["memo"])


if __name__ == "__main__":
    main()
