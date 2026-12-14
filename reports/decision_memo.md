# Decision memo - Checkout page redesign (Version B)

## Recommendation: **SHIP**

Version B is a real, meaningful, safe improvement.

- Conversion 10.18% -> 11.11% (+0.94 pp, +9.2% relative; 95% CI +0.26 pp to +1.61 pp; p = 0.0066).
- All 3 guardrails are within tolerance.

**Caveats:**
- Lower end of the CI (+0.26 pp) is under the practical minimum - true lift may be modest.

## 1. Question and design
- **H0:** Version B has the same purchase conversion rate as Version A (difference = 0).
- **H1:** Version B's purchase conversion rate differs from Version A's (difference != 0).
- **Primary metric:** conversion rate (`converted`). Secondary: revenue per user. alpha = 0.05, power = 80%, MDE = +1.00 pp on a 10% baseline.
- **Sample:** needed 14,751/arm (~13 days); collected 15,991/arm -> power 83%, detectable lift +0.96 pp.

## 2. Is the test trustworthy?
- **SRM:** observed {'control': 16009, 'treatment': 15991} vs expected split -> chi2 p = 0.920 (PASS, threshold 0.001).
- **Covariate balance:** device p = 0.66 (ok); user_type p = 0.90 (ok).
- **Cleaning:** 32,128 rows in -> 32,000 analysed (128 duplicates removed).

## 3. Results
| Metric | A (control) | B (treatment) | Difference | 95% CI | p-value | Effect size |
|---|---|---|---|---|---|---|
| Conversion rate (z-test) | 10.18% | 11.11% | +0.94 pp (+9.2% rel.) | +0.26 pp to +1.61 pp | 0.0066 | h = 0.030 |
| Revenue / user (Welch t) | $4.94 | $5.41 | $+0.47 (+9.5%) | $+0.07 to $+0.87 | 0.022 | d = 0.026 |

Cross-check: chi-square p = 0.0066 (identical to z-test: True).

## 4. Guardrails (non-inferiority, one-sided 95%)
| Guardrail | A | B | Worst-case harm | Tolerance | Status |
|---|---|---|---|---|---|
| Page load time (ms) | 1805 | 1832 | +39.65 | 100 | PASS |
| Bounce rate | 0.3148 | 0.3064 | +4.626e-05 | 0.01 | PASS |
| Refund rate (purchasers) | 0.05709 | 0.04727 | +0.002749 | 0.02 | PASS |

## 5. Sensitivity checks
- **Bootstrap** (2,000 resamples): lift +0.94 pp, 95% CI +0.29 pp to +1.63 pp - agrees with the z-test.
- **Outliers:** revenue capped at $163: diff $+0.45, p = 0.022; Mann-Whitney p = 0.0073.
- **Novelty effect:** first-half lift +0.56 pp, second-half +1.31 pp; trend p = 0.14 (no decay detected).
- **Segments (Holm-corrected):** device=desktop: +0.68 pp (Holm p = 0.37); device=mobile: +1.10 pp (Holm p = 0.032); user_type=new: +0.55 pp (Holm p = 0.37); user_type=returning: +1.42 pp (Holm p = 0.039).
- **Peeking:** checking 5 times with naive p<0.05 inflates false positives to 14.0%; O'Brien-Fleming boundaries hold it at 5.1%. Interim replay: 1 of 5 looks crossed the O'Brien-Fleming boundary.

## 6. Next steps
- Roll out to 100%, keep a 5% holdback for 2 weeks to confirm the effect persists, and re-check guardrails.

*Figures: `reports/figures/`. Full numbers: `reports/results.json`.*
