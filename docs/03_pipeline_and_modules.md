# 3. Pipeline, data flow, and every module/function

## 3.1 Folder structure
```
ab_test_analysis/
├── README.md                    quick start
├── requirements.txt             libraries to install
├── pytest.ini                   tells pytest where the source code is
├── run_analysis.py              THE command you run
├── config/experiment.yaml       all experiment settings (edit this)
├── templates/experiment_template.yaml   blank copy for new experiments
├── data/raw/ab_test_data.csv    input data (auto-generated if missing)
├── data/processed/ab_test_clean.csv     data after cleaning
├── src/abtest/                  the library (one file per job)
│   ├── config.py  data_generator.py  data_loader.py  design.py  validation.py
│   ├── analysis.py  guardrails.py  sensitivity.py  corrections.py  sequential.py
│   └── decision.py  report.py  plots.py  pipeline.py
├── scripts/                     demos: failure modes, multi-variant, peeking, flow chart
├── tests/                       34 automated tests
├── reports/decision_memo.md     the one-page memo (output)
├── reports/results.json         every number (output)
├── reports/figures/*.png        six charts (output)
└── docs/                        these documents
```

## 3.2 Running order (what `python run_analysis.py` does)
1. `run_analysis.py` parses `--config`, adds `src/` to Python's search path, calls `run_pipeline()`.
2. `pipeline.run_pipeline()` calls, in order: **config -> (generate) -> load -> clean -> design -> SRM/balance -> primary+secondary tests -> guardrails -> sensitivity -> sequential -> decision -> plots/memo/JSON**.
3. It prints one log line per step and returns a dict of everything.

## 3.3 Module by module

Legend: **IN** = inputs, **OUT** = outputs, **WHY** = reason it exists.

### config.py
* **WHY:** keep every experiment setting out of the code so the project is a reusable template; typos in settings fail loudly.
* `GuardrailSpec` (dataclass): one guardrail = name, column, `kind` ("mean" or "proportion"), `higher_is_worse`, `tolerance`, optional `subset_column` (e.g. refunds only among purchasers).
* `Config` (dataclass): ~30 fields (columns, labels, alpha, power, MDE, paths...). `Config.path(rel)` joins the project root to a relative path so the code works from any folder.
* `load_config(path)`: reads the YAML with `yaml.safe_load` -> dict, then builds a `Config`. The project root is the folder *above* `config/`.
* **IN:** path to YAML. **OUT:** `Config`.

### data_generator.py
* **WHY:** a self-contained dataset with a *known* truth, plus the ability to inject bugs for testing.
* `generate_experiment_data(...)`:
  1. `rng = np.random.default_rng(seed)` makes the randomness reproducible.
  2. Assigns each user a random arm, device (60 % mobile), user type (55 % new), day and time.
  3. Conversion probability = baseline x device multiplier x user-type multiplier x (1 + lift x heterogeneity). Mobile gets 1.2x of the lift, desktop 0.8x.
  4. `converted = rng.random(n) < p` (a biased coin flip per user).
  5. Revenue = log-normal order value if converted (right-skewed like real money), else 0.
  6. Page load = normal(1800, 700) ms, clipped at 200, plus a penalty for variant users. Bounce, refund are Bernoulli draws.
  7. Optional bugs: `srm_drop` deletes some treatment users; `novelty_decay_days` fades the lift over time.
  8. Optional dirt: 0.4 % duplicated rows and 0.5 % missing `page_load_ms`.
* **OUT:** DataFrame sorted by timestamp, one row per user.

### data_loader.py
* **WHY:** raw data is always dirty; every removal must be counted, not hidden.
* `load_data(path, time_col)`: `pd.read_csv(..., parse_dates=[time_col])` converts timestamp text to real datetimes.
* `clean_data(df, cfg)` returns `(clean_df, report)`. Steps: (1) required columns exist, else raise; (2) users appearing in *both* groups ("contaminated") are removed entirely; (3) duplicate `user_id`s keep the first row; (4) rows with missing group or primary metric are dropped; (5) only `control`/`treatment` labels and 0/1 conversion survive. The `report` dict records counts for each step.

### design.py
* **WHY:** sample size must be fixed *before* looking at results (see Concepts doc).
* `sample_size_proportions(p1, p2, alpha, power)`: classic formula  
  `n = (z_a*sqrt(2*pbar*(1-pbar)) + z_b*sqrt(p1(1-p1)+p2(1-p2)))^2 / (p2-p1)^2`  
  where `z_a = norm.ppf(1-alpha/2)` (1.96 for 5 %), `z_b = norm.ppf(power)` (0.84 for 80 %), `pbar` = average of p1 and p2. For 10 % -> 11 % this gives **14,751 users per arm**.
* `sample_size_proportions_statsmodels(...)`: same answer via Cohen's h and `NormalIndPower().solve_power` - used as a cross-check (tests require agreement within 2 %).
* `sample_size_means(sd, delta, ...)`: `2*((z_a+z_b)*sd/delta)^2`, for numeric metrics.
* `achieved_power(n, p1, p2, alpha)`: probability of detecting the difference with n users - the inverse question.
* `minimum_detectable_effect(n, baseline, ...)`: the smallest lift detectable with n users. Solves for Cohen's h, then converts back with `p2 = sin^2(h/2 + asin(sqrt(p1)))`.
* `power_curve(...)`: power at many sample sizes (for the plot).
* `design_summary(cfg, n_actual)`: one dict with required n, runtime days (= total n / daily traffic, rounded up), power and MDE at the *actual* n, and `fully_powered`.

### validation.py
* **WHY:** randomisation checks decide whether the *experiment* is valid.
* `SRMResult` (dataclass): observed counts, expected counts, chi2, p-value, alpha, `passed`.
* `check_srm(counts, expected_shares, alpha)`: `scipy.stats.chisquare(observed, expected)`. Large p (>= 0.001) = split is plausible. The threshold is deliberately strict (0.001) because SRM alarms should only fire for real bugs, and the test is run on huge samples.
* `check_covariate_balance(df, group_col, cols)`: builds a group x category table with `pd.crosstab`, runs `chi2_contingency`. Random assignment should balance device and user-type mix (threshold 0.01).
* `daily_srm(df, cfg)`: repeats the SRM check for each calendar day, catching a bug that existed only on some days.

### analysis.py  (the statistical heart)
* `TestResult` (dataclass): one standard container for any test - counts, means, difference, relative lift, CI, statistic, p-value, effect size and its name. Property `significant` = `p_value < alpha`. `to_dict()` for JSON.
* `_p_value(stat, alternative, dist)`: converts a statistic to a p-value: two-sided = `2*sf(|stat|)`, "larger" = `sf(stat)`, "smaller" = `cdf(stat)`. (`sf` = survival function = 1 - cdf = tail probability.)
* `two_proportion_ztest(x_c, n_c, x_t, n_t, ...)`:
  * rates `p = x/n`; difference `diff = p_t - p_c`.
  * **p-value** uses pooled SE `sqrt(p_pool(1-p_pool)(1/n_c+1/n_t))` because under H0 both groups share one true rate. `z = diff/se_pool`.
  * **CI** uses unpooled SE `sqrt(p_c(1-p_c)/n_c + p_t(1-p_t)/n_t)`, because for estimation we no longer assume H0. `CI = diff +/- 1.96*se`.
  * **Relative lift CI** by the log risk-ratio (delta) method: `exp(log(p_t/p_c) +/- z*se_log) - 1`.
  * **Effect size** Cohen's h = `2asin(sqrt p_t) - 2asin(sqrt p_c)` (about 0.2 small, 0.5 medium, 0.8 large).
* `welch_ttest(control, treatment, ...)`: `dropna`, means, variances (`ddof=1` = sample variance), `se = sqrt(v_c/n_c + v_t/n_t)`, `t = diff/se`, Welch-Satterthwaite degrees of freedom, CI with the t critical value, Cohen's d = diff / pooled SD. Welch (not Student) because it does not assume equal variances - safer and costs nothing.
* `chi_square_test(...)`: 2x2 table [[B converted, B not], [A converted, A not]] -> `chi2_contingency(correction=False)`. For two groups `chi2 = z^2` exactly, so it is a built-in cross-check. Also returns phi (effect size).
* `split_groups(df, cfg)`: returns (control rows, treatment rows).
* `analyze_primary(df, cfg)`: sums conversions, runs z-test + chi-square, checks the p-values agree. `analyze_secondary`: Welch test on revenue per user (including zeros, because the business question is "revenue per *visitor*").

### guardrails.py
* **WHY:** a win that damages something else is not a win.
* `evaluate_guardrail(df, spec, cfg)`: takes the subset (if any), drops missing, computes the difference B - A and its SE (normal for proportions, Welch-t for means). `harm = diff` if higher is worse else `-diff`. `upper = harm + crit*se` is the one-sided 95 % upper bound on harm. **Pass only if `upper <= tolerance`.** This is *non-inferiority*: it is not enough to fail to find harm - we need evidence that harm is small. A noisy metric therefore fails, which is the safe behaviour.
* `evaluate_all` runs every guardrail in the config.

### corrections.py
* **WHY:** many tests -> many chances of a fluke (20 tests at 5 % -> 64 % chance of at least one false positive).
* `bonferroni(p)`: `min(p*m, 1)`. Strictest, simplest.
* `holm(p)`: sort p ascending; multiply the i-th smallest by `(m - i)`; take a running maximum so order is preserved; cap at 1. Never worse than Bonferroni, same guarantee (controls the family-wise error rate).
* `benjamini_hochberg(p)`: multiply the i-th smallest by `m/i`, then a running *minimum* from the largest end. Controls the false discovery rate (expected share of fake wins among declared wins) - more powerful, suited to screening many variants.
* `adjust_pvalues(...)`: table of raw p, adjusted p, reject flag. `compare_variants(df, cfg, method)`: A/B/n test - each variant vs control; CIs are widened to `alpha/m` so all intervals are simultaneously valid; p-values adjusted.

### sensitivity.py
* `segment_analysis`: z-test inside each level of each segment column, Holm-corrected across *all* segment tests; for 2-level columns also a heterogeneity z-test on the difference of lifts.
* `bootstrap_diff`: resample each group with replacement `n_boot` times (in chunks of 250 to save memory), compute the mean difference each time; the 2.5th and 97.5th percentiles are a 95 % CI that needs no formula.
* `outlier_robustness`: caps revenue at the 99th percentile of purchases and re-runs Welch; also Mann-Whitney U (rank-based, immune to huge outliers).
* `novelty_effect_check`: daily lift per day, then `linregress` of lift vs day index. Flagged if slope < 0 and its p < alpha.
* `run_sensitivity` bundles all four.

### sequential.py
* `_null_z_paths`: simulates z-scores at equally spaced looks when there is no effect (Brownian motion: independent normal increments `N(0, 1/K)`, cumulative sum `B`, then `z_k = B_k / sqrt(t_k)`).
* `calibrate_boundary_constant`: finds the constant `c` so the chance of *ever* crossing is exactly alpha: it is the (1-alpha) quantile of `max_k |z_k| * weight_k`, with weight `sqrt(t_k)` for O'Brien-Fleming (boundary `c/sqrt(t_k)`) or 1 for Pocock (boundary `c`).
* `boundaries(...)`: the resulting list of z-thresholds. For 5 looks, alpha 0.05: OBF = 4.52, 3.20, 2.61, 2.26, 2.02; Pocock = 2.41 everywhere.
* `peeking_simulation`: false-positive rate with no real effect for naive peeking vs OBF vs Pocock (14.0 % vs ~5 % for 5 looks).
* `interim_analysis`: replays the real dataset: at 20 %, 40 %... of users, what was z, and did it cross the naive or OBF boundary?

### decision.py
* `Decision` (dataclass): label, headline, reasons, warnings.
* `make_decision(...)` gates, in order:
  1. SRM failed -> **DON'T SHIP (invalid)**.
  2. Significant and positive: guardrail failed -> **DON'T SHIP**; lift below practical minimum -> **DON'T SHIP**; else **SHIP** (warn if CI lower bound is below practical minimum, if novelty flagged, or if under-powered).
  3. Significant and negative -> **DON'T SHIP**.
  4. Not significant: even the CI's upper end below practical minimum -> **DON'T SHIP** (no meaningful effect); else **KEEP TESTING**.

### report.py
* `render_memo(...)` builds the Markdown memo from all result objects with f-strings and tables. `write_json` saves every number; `_json_default` teaches `json.dumps` how to store numpy numbers, dataclasses, DataFrames and timestamps.

### plots.py
* Six functions, each saves a PNG: power curve, conversion bars with Wilson CIs, segment forest plot, daily-lift line, sequential boundaries, peeking bar chart. `matplotlib.use("Agg")` lets it draw without a screen.

### pipeline.py
* `run_pipeline(config_path, verbose=True)`: the conductor. It never does statistics itself - it only calls the modules above in order and wires outputs to inputs (see section 2 table).

## 3.4 Test files
| File | What it proves |
|---|---|
| test_design.py | sample-size formula = textbook 14,750; matches statsmodels; power round-trips |
| test_analysis.py | z-test = statsmodels; chi2 = z^2; Welch = scipy; 2,000 A/A tests give ~5 % false positives |
| test_validation.py | SRM passes balanced / fails broken split; duplicates and contaminated users removed |
| test_corrections.py | Bonferroni/Holm/BH match statsmodels; only the real winner of 4 variants survives correction |
| test_sequential.py | naive peeking > 10 % false positives; OBF ~5 % and stricter early |
| test_decision.py | SHIP, guardrail-blocked, harmful, inconclusive and precise-null cases |
| test_pipeline.py | the whole pipeline runs end-to-end and writes the memo |
