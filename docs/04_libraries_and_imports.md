# 4. Every library and every import, explained

## 4.1 The libraries (installed with `pip install -r requirements.txt`)

| Library | What it is | What we use it for | Depends on |
|---|---|---|---|
| **NumPy** | fast arrays and maths | random numbers, vectorised maths, percentiles, bootstrap resampling | (none; the base of the stack) |
| **pandas** | spreadsheet-like tables (DataFrame) | reading CSV, filtering, grouping by day/segment, crosstabs | NumPy |
| **SciPy** (`scipy.stats`) | scientific functions | probability distributions (normal, t), chi-square, Mann-Whitney, regression | NumPy |
| **statsmodels** | classical statistics | power/sample-size calculators, effect size, Wilson CI; also the reference to test our code against | NumPy, SciPy, pandas |
| **Matplotlib** | plotting | the six PNG charts and the flow chart | NumPy |
| **PyYAML** | reads `.yaml` files | loading `config/experiment.yaml` | (none) |
| **pytest** | test runner | runs the 34 tests | (none) |

How they "work": NumPy stores numbers in compact C arrays and applies operations to a whole array at once (*vectorisation*) - that is why 100,000 simulations take seconds. pandas wraps NumPy arrays with labelled rows/columns. SciPy and statsmodels implement published statistical algorithms on top of NumPy.

## 4.2 Python standard-library imports (nothing to install)

| Import | Meaning | Where / why |
|---|---|---|
| `from __future__ import annotations` | lets type hints like `str \| Path` and forward references work on any Python 3.8+ | top of every module |
| `dataclasses` (`dataclass`, `field`, `asdict`, `is_dataclass`) | `@dataclass` auto-writes `__init__`/`__repr__` for a class that just holds data; `field(default_factory=...)` gives a safe default; `asdict` converts to a dict; `is_dataclass` tests for one | `Config`, `TestResult`, `SRMResult`, `GuardrailResult`, `Decision`; JSON export in `report.py` |
| `pathlib.Path` | object-style file paths that work on Windows/Mac/Linux (`root / "data"`) | config, loader, pipeline, report, plots |
| `typing` (`List`, `Dict`, `Optional`, `Tuple`, `Callable`) | type hints: documentation for humans and tools; they do not change behaviour | most modules |
| `math` (`sqrt`, `asin`, `sin`, `ceil`, `exp`, `log`) | scalar maths on single numbers (NumPy versions work on arrays) | `design.py`, `analysis.py`, `guardrails.py` |
| `json` | converts Python dicts to JSON text | `report.py` |
| `argparse` | reads command-line options like `--fresh` | `run_analysis.py` |
| `sys` | `sys.path.insert(0, ...)` tells Python where to find the `abtest` package | `run_analysis.py`, scripts, tests |

## 4.3 Imports module by module

### config.py
* `dataclass, field` - define the settings classes. `Path` - project-relative paths. `List, Optional` - hints. `yaml` - `yaml.safe_load(text)` parses YAML into dicts/lists (the *safe* loader refuses to run arbitrary code hidden in a file).

### data_generator.py
* `numpy as np` - `np.random.default_rng(seed)` (reproducible random-number generator), `rng.choice`, `rng.integers`, `rng.normal`, `rng.lognormal`, `np.where` (vectorised if/else), `np.clip` (limit values to a range), `np.exp`.
* `pandas as pd` - `pd.Timestamp`, `pd.to_timedelta` (build timestamps), `pd.DataFrame`, `pd.concat` (stack the duplicate rows on).
* `Dict, Optional` - hints.

### data_loader.py
* `pandas` - `read_csv(parse_dates=...)`, `groupby().nunique()`, `drop_duplicates`, `dropna`, `isin`.
* `Config` (from `.config`) - the dot means "from this same package".
* `Path, Dict, Tuple` - hints for paths and the `(df, report)` return type.

### design.py
* `math.asin, ceil, sin, sqrt` - arcsine transform and rounding up (you cannot recruit 0.3 of a user, so we always round *up*).
* `numpy` - array type for the power curve.
* `scipy.stats.norm` - normal distribution; `norm.ppf(q)` is the "percent-point function": the z-value with probability q below it (`norm.ppf(0.975) = 1.96`).
* `statsmodels.stats.power.NormalIndPower` - power calculator for a two-sample z-test: `.power(...)`, `.solve_power(...)` (give 3 of {effect size, n, alpha, power}, it finds the 4th).
* `statsmodels.stats.proportion.proportion_effectsize` - Cohen's h for two proportions.

### validation.py
* `pandas` - `crosstab`, `groupby` on dates. `scipy.stats.chisquare` (goodness-of-fit: observed vs expected counts) and `chi2_contingency` (independence in a table). `dataclass`; `Dict, List`.

### analysis.py
* `asdict` - dataclass -> dict. `asin, exp, log, sqrt` - Cohen's h, relative-lift CI, standard errors. `numpy`, `pandas` - arrays/Series, `dropna`. `scipy.stats as stats` - `stats.norm` (z p-values and critical values), `stats.t(df)` (t distribution), `stats.chi2_contingency`. `Dict, Optional`.
  * Used methods: `.sf(x)` = survival function (right-tail probability = 1 - cdf), `.cdf(x)` = left-tail probability, `.ppf(q)` = inverse cdf.

### guardrails.py
* `GuardrailSpec` (config) - the guardrail description; `split_groups` (analysis) - reuse instead of rewriting; `sqrt`; `pandas`; `scipy.stats` (normal / t distributions); `dataclass`; `List`.

### corrections.py
* `numpy` - `np.argsort` (indices that would sort), `np.maximum.accumulate` / `np.minimum.accumulate` (running max/min - needed so adjusted p-values never get out of order), `np.minimum` (cap at 1). `pandas` - result table. `two_proportion_ztest` - reuse in `compare_variants`.

### sensitivity.py
* `Callable` - hint for the `stat` argument (a function such as `np.mean`). `numpy` - `rng.integers` for resampling indices, `np.quantile`, `np.percentile`. `pandas` - `groupby`, `.dt.floor("D")` to round times down to days. `scipy.stats` - `linregress` (straight-line fit and its p-value), `mannwhitneyu`, `norm`. `holm` and the test functions from sibling modules.

### sequential.py
* `numpy` - `standard_normal`, `cumsum`, `quantile`, `.any(axis=1)` ("did any look cross?"). `scipy.stats.norm` - the naive 1.96 threshold. `pandas` - the interim-look table. `two_proportion_ztest` reused.

### decision.py
* only `dataclass, field, List` - it is pure logic (if/else) with no maths library.

### report.py
* `json` - write results. `asdict, is_dataclass`, `Path`, `numpy` (recognise `np.integer/np.floating/np.bool_`), `pandas` (recognise DataFrame/Timestamp) - all for `_json_default`, the translator that lets `json.dumps` store objects it does not natively understand.

### plots.py
* `matplotlib` then `matplotlib.use("Agg")` (non-interactive backend: write files, no window) **before** `import matplotlib.pyplot as plt` (the drawing interface: `plt.subplots`, `ax.bar`, `ax.errorbar`, `fig.savefig`). `numpy` for axes; `proportion_confint(..., method="wilson")` for bar-chart error bars (Wilson intervals behave better than simple +/-1.96*SE near 0 or 1); `power_curve` reused.

### pipeline.py
* `from . import (analysis, data_generator, ...)` imports sibling modules so they can be called as `analysis.analyze_primary(...)`. `Config, load_config`. `Path, Dict`.

### run_analysis.py
* `argparse` (options), `sys` + `Path` (make `src/` importable), then `from abtest.pipeline import run_pipeline`. The `# noqa: E402` comment tells code-style checkers "this import is intentionally after other code".

### tests/conftest.py
* `pytest` - `@pytest.fixture(scope="session")` builds `cfg` and a clean DataFrame *once* and shares them across tests. Test files also import `pytest.approx` (compare floats with a tolerance), `proportions_ztest` and `multipletests` from statsmodels (the trusted reference answers), and `scipy.stats` for Welch.

## 4.4 Python syntax a novice will meet
* `@dataclass` - decorator that generates boilerplate.
* `-> Dict[str, object]` - "this function returns a dictionary".
* `lambda x: f"{x*100:+.2f} pp"` - tiny anonymous function; `f"..."` is a formatted string; `:+.2f` means "always show sign, 2 decimals".
* `df[df["group"] == "control"]` - boolean filtering: keep rows where the condition is True.
* `x_c / n_c` - successes divided by trials = rate.
* `__init__.py` - its presence makes the folder an importable *package*.
* `if __name__ == "__main__":` - run `main()` only when the file is executed directly, not when imported.
