"""Draws docs/flowchart.png with matplotlib.  Run:  python scripts/make_flowchart.py"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon

OUT = Path(__file__).resolve().parents[1] / "docs" / "flowchart.png"
COL = {"in": "#dbe7f5", "prep": "#e3f2e1", "design": "#fff1cc", "check": "#fde0dc",
       "stats": "#e8dff5", "ext": "#d9f0f0", "out": "#ffe3b8"}

fig, ax = plt.subplots(figsize=(11, 17))
ax.set_xlim(0, 11); ax.set_ylim(0, 17); ax.axis("off")


def box(x, y, w, h, title, sub, kind):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.15",
                                fc=COL[kind], ec="#333", lw=1.3))
    ax.text(x, y + 0.17, title, ha="center", va="center", fontsize=10.5, fontweight="bold")
    ax.text(x, y - 0.22, sub, ha="center", va="center", fontsize=8.2, color="#333")


def arrow(x1, y1, x2, y2, label=None):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", lw=1.5, color="#222"))
    if label:
        ax.text((x1 + x2) / 2 + 0.12, (y1 + y2) / 2, label, fontsize=9, fontweight="bold", color="#222")


X, W, H = 4.6, 6.6, 1.0
steps = [
    (16.1, "0. config/experiment.yaml", "hypothesis, alpha, power, MDE, guardrails   [config.py]", "in"),
    (14.7, "1. Load or generate data (CSV)", "one row per user   [data_generator.py, data_loader.py]", "in"),
    (13.3, "2. Clean data", "dedupe users, drop contaminated/invalid rows, count removals   [data_loader.py]", "prep"),
    (11.9, "3. Design: power & sample size", "required n per arm, runtime, power at actual n   [design.py]", "design"),
]
for y, t, s, k in steps:
    box(X, y, W, H, t, s, k)
for (y1, *_), (y2, *_) in zip(steps[:-1], steps[1:]):
    arrow(X, y1 - H / 2, X, y2 + H / 2)

# SRM diamond
dy = 10.45
ax.add_patch(Polygon([[X, dy + 0.8], [X + 2.2, dy], [X, dy - 0.8], [X - 2.2, dy]], closed=True,
                     fc=COL["check"], ec="#333", lw=1.3))
ax.text(X, dy + 0.12, "4. Randomisation OK?", ha="center", fontsize=10.5, fontweight="bold")
ax.text(X, dy - 0.22, "SRM + balance   [validation.py]", ha="center", fontsize=8.2)
arrow(X, 11.9 - H / 2, X, dy + 0.8)
box(9.4, dy, 3.0, 1.0, "INVALID TEST", "DON'T SHIP: fix bug & re-run", "check")
arrow(X + 2.2, dy, 7.9, dy, "FAIL")

rest = [
    (8.95, "5. Primary test + effect size + CI", "z-test (conversion), chi-square cross-check, Welch t (revenue)   [analysis.py]", "stats"),
    (7.55, "6. Guardrail metrics", "non-inferiority: page load, bounce, refunds   [guardrails.py]", "stats"),
    (6.15, "7. Sensitivity checks", "segments + Holm, bootstrap, outliers, novelty   [sensitivity.py, corrections.py]", "stats"),
    (4.75, "8. Sequential / peeking check", "O'Brien-Fleming & Pocock boundaries, interim replay   [sequential.py]", "ext"),
    (3.35, "9. Decision engine", "SHIP  /  DON'T SHIP  /  KEEP TESTING   [decision.py]", "design"),
    (1.95, "10. Outputs", "decision_memo.md, results.json, 6 figures   [report.py, plots.py]", "out"),
]
arrow(X, dy - 0.8, X, rest[0][0] + H / 2, "PASS")
for y, t, s, k in rest:
    box(X, y, W, H, t, s, k)
for (y1, *_), (y2, *_) in zip(rest[:-1], rest[1:]):
    arrow(X, y1 - H / 2, X, y2 + H / 2)
ax.text(X, 0.75, "Orchestrated by pipeline.py  |  CLI: run_analysis.py", ha="center", fontsize=10, style="italic")
# the INVALID branch jumps straight to the decision engine
ax.plot([9.4, 9.4], [dy - 0.5, 3.35], color="#b33", lw=1.5, ls="--")
ax.annotate("", xy=(X + W / 2, 3.35), xytext=(9.4, 3.35), arrowprops=dict(arrowstyle="-|>", lw=1.5, color="#b33", ls="--"))
fig.savefig(OUT, dpi=130, bbox_inches="tight")
print("saved", OUT)
