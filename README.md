# A/B Test Analysis - "Version B looks better" is not evidence

A complete, tested pipeline that decides **SHIP / DON'T SHIP / KEEP TESTING** for an A/B test:
hypothesis -> power & sample size -> randomisation (SRM) checks -> z / t / chi-square tests -> effect size + CI -> guardrails -> sensitivity checks -> one-page decision memo.
Extras: multiple-comparison corrections, sequential-testing (peeking) simulation, reusable YAML template.

## Quick start
```bash
pip install -r requirements.txt
python run_analysis.py            # generates data if needed, writes reports/decision_memo.md
pytest                            # 34 tests
python scripts/demo_failure_modes.py   # SRM bug, null effect, guardrail breach, under-powered
python scripts/demo_multivariant.py    # A/B/n with Holm / Bonferroni / BH
python scripts/demo_peeking.py         # false-positive inflation vs O'Brien-Fleming / Pocock
python scripts/make_flowchart.py       # redraw docs/flowchart.png
```

## Use your own experiment
1. Put a CSV (one row per user) in `data/raw/ab_test_data.csv`.
2. Copy `templates/experiment_template.yaml` -> `config/my_test.yaml`; set column names, baseline, MDE, guardrails.
3. `python run_analysis.py --config config/my_test.yaml`

## Documentation (read in order)
1. `docs/01_project_explained.md` - why, how, dataset, results, limitations
2. `docs/02_flowchart.md` + `docs/flowchart.png` - flow chart and data flow
3. `docs/03_pipeline_and_modules.md` - every module and function
4. `docs/04_libraries_and_imports.md` - every library and import
5. `docs/05_concepts_and_faq.md` - glossary and 24 Q&As

Outputs: `reports/decision_memo.md`, `reports/results.json`, `reports/figures/*.png`.
