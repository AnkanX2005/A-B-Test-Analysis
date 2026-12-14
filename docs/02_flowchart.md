# 2. Flow chart

![Pipeline flow chart](flowchart.png)

(Re-draw with `python scripts/make_flowchart.py`.)  
Note: when SRM fails the pipeline still *runs* the later steps (useful for diagnosis) but the decision engine overrides everything with **DON'T SHIP - invalid test**.

## Same chart as Mermaid (renders on GitHub)

```mermaid
flowchart TD
    A[config/experiment.yaml] --> B[Load or generate CSV]
    B --> C[Clean data<br/>dedupe, drop invalid]
    C --> D[Design: power and sample size]
    D --> E{SRM and balance OK?}
    E -- FAIL --> X[INVALID TEST]
    X --> K
    E -- PASS --> F[Primary test<br/>z-test, chi-square, CI, effect size]
    F --> G[Guardrails<br/>non-inferiority]
    G --> H[Sensitivity<br/>segments+Holm, bootstrap, outliers, novelty]
    H --> I[Sequential / peeking check]
    I --> K{Decision engine}
    K --> S[SHIP]
    K --> N[DON'T SHIP]
    K --> T[KEEP TESTING]
    S --> O[Outputs: memo, JSON, figures]
    N --> O
    T --> O
```

## How the data flows (what object travels between steps)

| From -> To | Object passed | Type |
|---|---|---|
| YAML -> everything | `cfg` | `Config` dataclass |
| CSV -> cleaning | `raw` | pandas DataFrame |
| cleaning -> every later step | `df` (clean) + `clean_report` | DataFrame + dict |
| design -> decision/report | `des` | dict of design numbers |
| validation -> decision/report | `srm` (+ `balance`, `daily`) | `SRMResult` + list + DataFrame |
| analysis -> guardrail-free steps, decision, report | `primary = {"ztest","chi_square","tests_agree"}`, `revenue` | `TestResult`, dict |
| guardrails -> decision/report | `guards` | list of `GuardrailResult` |
| sensitivity -> decision/report/plots | `sens = {segments, bootstrap_conversion, outliers, novelty}` | dict of DataFrames/dicts |
| sequential -> report/plots | `interim`, `peeking` | DataFrame, dict |
| decision -> report | `dec` | `Decision` dataclass |
| report/plots -> disk | memo.md, results.json, PNGs | files |
