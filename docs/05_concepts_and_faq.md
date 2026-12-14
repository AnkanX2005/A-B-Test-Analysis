# 5. Concepts and FAQ - answers a novice should be able to give

## 5.1 Glossary
* **A/B test** - randomly split users into A (control, old) and B (treatment, new) and compare an outcome.
* **Randomisation** - assigning users by chance, so the groups differ *only* in the change being tested.
* **Hypothesis (H0 / H1)** - H0 "no difference"; H1 "there is a difference". We never *prove* H1; we check whether the data is too surprising under H0.
* **Primary metric** - the single success measure chosen in advance. **Secondary** - extra context. **Guardrail** - must not get worse.
* **p-value** - *if H0 were true*, the probability of seeing a difference at least this big by chance. p = 0.0066 means about a 0.7 % chance of such a gap from luck alone. It is **not** "the probability B is better" and **not** the probability H0 is true.
* **alpha (significance level)** - our pre-set cut-off (0.05). If p < alpha we call the result "statistically significant". It equals the false-positive rate we accept (**Type I error**).
* **Type II error / power** - failing to detect a real effect. Power = 1 - Type II rate. 80 % power = a real MDE-sized effect is caught 4 times in 5.
* **MDE (minimum detectable effect)** - the smallest improvement the test is designed to detect reliably; it drives sample size.
* **Effect size** - how big the difference is, independent of sample size (absolute difference, relative lift, Cohen's h/d).
* **Confidence interval (CI)** - a range built so that, over many repeated experiments, 95 % of such intervals contain the true value. Practical reading: "plausible values for the true effect". If a 95 % CI excludes 0, the two-sided p < 0.05.
* **Statistical vs practical significance** - with huge samples even +0.01 pp becomes "significant"; we also require the lift to beat the **practical minimum**.
* **SRM** - sample ratio mismatch: group sizes differ from the plan more than chance allows -> experiment is broken.
* **Pooled vs unpooled SE** - pooled assumes H0 (used for the p-value), unpooled does not (used for the CI).
* **Non-inferiority** - proving harm is *smaller than a tolerance*, rather than merely not detecting harm.
* **Family-wise error rate (FWER)** - chance of >= 1 false positive among many tests (Bonferroni, Holm). **False discovery rate (FDR)** - expected share of false positives among the "discoveries" (Benjamini-Hochberg).
* **Peeking** - checking results repeatedly and stopping at the first significant one. **Sequential test** - a design that allows planned early looks with adjusted boundaries.
* **Novelty effect** - a temporary lift just because something is new.
* **Bootstrap** - estimating uncertainty by resampling your own data.

## 5.2 Which test do I use?
| Metric type | Example | Test | Function |
|---|---|---|---|
| yes/no per user | converted | two-proportion z-test (or chi-square; identical for 2 groups) | `two_proportion_ztest`, `chi_square_test` |
| numeric per user | revenue, page load | Welch t-test (t-test that allows unequal variances) | `welch_ttest` |
| numeric, extreme outliers | revenue | Mann-Whitney U as a robustness check | `outlier_robustness` |
| categories (device mix) | balance check | chi-square independence | `check_covariate_balance` |
| planned vs observed group sizes | SRM | chi-square goodness-of-fit | `check_srm` |

## 5.3 FAQ

**Q1. Why not just compare 10.18 % and 11.11 %?**  Because random sampling alone moves those numbers around by about +/-0.6 pp at this sample size. The test measures whether the gap exceeds that noise (here it does: p = 0.0066).

**Q2. Why calculate sample size first?**  Power depends on n. Too small = miss real effects; and picking n or the stopping time after seeing data inflates false positives. We compute 14,751 per arm for 10 % -> 11 % at alpha 5 %, power 80 %.

**Q3. Why round the sample size up?**  Rounding down would give slightly less than the target power.

**Q4. Why is the SRM threshold 0.001 and not 0.05?**  An SRM alarm should fire only for genuine bugs. With 0.05 you would get false alarms in 1 of 20 healthy tests. Practitioners commonly use 0.001.

**Q5. SRM failed - can't I still look at the result?**  You can look to diagnose, but you cannot trust or ship it. The users who went missing are probably not random, so the groups are no longer comparable.

**Q6. Why is the z-test p-value built with a pooled SE and the CI with an unpooled SE?**  The p-value answers "how surprising is the data if there is no difference", so both groups share one rate. The CI estimates the real difference, where the groups may differ.

**Q7. Why Welch and not Student's t-test?**  Student's assumes equal variances; Welch does not and loses almost nothing when they are equal.

**Q8. Revenue is very skewed - is a t-test valid?**  With thousands of users per group the Central Limit Theorem makes the *mean* approximately normal. We still check with a capped version, Mann-Whitney, and a bootstrap.

**Q9. What does a CI of +0.26 to +1.61 pp mean?**  The true lift is plausibly anywhere in that range; zero is excluded (so significant); the low end is under our +0.5 pp practical bar, so we ship with a caveat and a holdback.

**Q10. Does p = 0.0066 mean 99.3 % chance B is better?**  No. It is P(data this extreme | H0), not P(H0 | data).

**Q11. Why do guardrails use a one-sided bound and a tolerance?**  We only care about harm in one direction, and "no significant harm found" is weak evidence when data is noisy. Requiring the *worst plausible* harm to be below a tolerance is the standard safe approach.

**Q12. Why correct p-values for segments?**  Testing 4 segments gives 4 chances at a fluke. Holm keeps the overall false-alarm rate at 5 %. Note that after correction desktop and new-user lifts are not individually significant while mobile and returning are - consistent with (not proof of) the heterogeneity we planted.

**Q13. Holm vs Bonferroni vs BH?**  Bonferroni: simplest, most conservative. Holm: uniformly more powerful, same guarantee - the default here. BH: controls the false discovery rate - use when screening many variants and some false leads are acceptable.

**Q14. What is the peeking problem?**  A 5 % false-positive rate holds only if you look once. Looking 5 times and stopping at the first p < 0.05 gives ~14 % (our simulation), 10 looks ~19 %, 20 looks ~25 %.

**Q15. How does O'Brien-Fleming fix it?**  It demands very strong evidence early (z > 4.52 at 20 % of the data) and almost the normal 1.96-ish at the end (2.02), keeping total false positives at 5 %. Pocock uses the same z (2.41) at every look - easier to stop early, harsher at the end.

**Q16. What is a novelty effect and how do we detect it?**  Early excitement fades. We fit a line through daily lift; a significantly negative slope raises a warning.

**Q17. What if the result is not significant?**  Either "KEEP TESTING" (CI still includes useful effects) or "DON'T SHIP" (CI's upper end is below the practical minimum - the idea does not matter). Never "prove" no effect from a non-significant p alone; look at the CI.

**Q18. How would I use this on another experiment?**  Copy `templates/experiment_template.yaml`, set columns, baseline, MDE, guardrails; put the CSV in `data/raw/`; run `python run_analysis.py --config config/my_test.yaml`.

**Q19. How do I know the code is right?**  34 tests compare our hand-written formulas with statsmodels/scipy, simulate 2,000 A/A tests to confirm ~5 % false positives, and check each decision outcome.

**Q20. What would you add next?**  CUPED variance reduction using pre-experiment behaviour; ratio metrics via the delta method; Bayesian analysis (probability B > A, expected loss); always-valid sequential tests (mSPRT); cluster-robust SEs; automated novelty/holdback follow-up.

**Q21. Why `random seed`?**  A seed makes "random" numbers repeatable so results and tests are reproducible.

**Q22. Why is the mean of the 'daily lift' noisy?**  Each day has only ~1,100 users per arm, so single-day differences are noisy; the regression over 14 days averages this out.

**Q23. What is "heterogeneity"?**  The effect differs across groups (mobile benefits more). We report it but do not ship per segment unless it was pre-planned, to avoid fishing.

**Q24. What does the decision engine do if everything is fine but the test is under-powered?**  If significant it can still SHIP with a warning that the sample was below plan; if not significant, KEEP TESTING.
