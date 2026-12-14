"""All charts.  Each function saves a PNG and returns its path."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")          # draw to files, no screen needed
import matplotlib.pyplot as plt
import numpy as np
from statsmodels.stats.proportion import proportion_confint

from .design import power_curve

C_CTRL, C_TREAT = "#8d99ae", "#2a9d8f"


def _save(fig, path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return str(path)


def plot_power(cfg, design, out: Path) -> str:
    n = np.linspace(500, max(design["n_required_per_arm"] * 1.6, design["n_actual_per_arm"] * 1.2), 80)
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    ax.plot(n, power_curve(cfg.baseline_rate, cfg.mde_abs, cfg.alpha, n), color=C_TREAT, lw=2)
    ax.axhline(cfg.power, ls="--", color="grey", lw=1)
    ax.axvline(design["n_required_per_arm"], ls=":", color="crimson", label=f"required n = {design['n_required_per_arm']:,}")
    ax.axvline(design["n_actual_per_arm"], ls=":", color="navy", label=f"actual n = {design['n_actual_per_arm']:,}")
    ax.set(xlabel="Users per arm", ylabel="Power", title=f"Power to detect +{cfg.mde_abs*100:.1f} pp", ylim=(0, 1.02))
    ax.legend(loc="lower right")
    return _save(fig, out)


def plot_conversion(df, cfg, out: Path) -> str:
    fig, ax = plt.subplots(figsize=(5, 3.6))
    for i, (lab, col) in enumerate([(cfg.control_label, C_CTRL), (cfg.treatment_label, C_TREAT)]):
        s = df[df[cfg.group_col] == lab][cfg.primary_metric]
        p = s.mean()
        lo, hi = proportion_confint(int(s.sum()), len(s), alpha=cfg.alpha, method="wilson")
        ax.bar(i, p, color=col, width=0.55)
        ax.errorbar(i, p, yerr=[[p - lo], [hi - p]], color="black", capsize=6)
        ax.text(i, hi + 0.002, f"{p:.2%}", ha="center", fontweight="bold")
    ax.set_xticks([0, 1], [f"A ({cfg.control_label})", f"B ({cfg.treatment_label})"])
    ax.set(ylabel="Conversion rate", title="Conversion by version (95% CI)")
    ax.set_ylim(0, ax.get_ylim()[1] * 1.1)
    return _save(fig, out)


def plot_segments(seg, primary, out: Path) -> str:
    z = primary["ztest"]
    labels = ["OVERALL"] + [f"{r.segment}={r.level}" for r in seg.itertuples()]
    d = [z.abs_diff] + list(seg["abs_diff"])
    lo = [z.ci_low] + list(seg["ci_low"])
    hi = [z.ci_high] + list(seg["ci_high"])
    y = np.arange(len(labels))[::-1]
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    ax.errorbar(np.array(d) * 100, y, xerr=[(np.array(d) - lo) * 100, (np.array(hi) - d) * 100], fmt="o",
                color=C_TREAT, ecolor="grey", capsize=4)
    ax.axvline(0, color="crimson", ls="--")
    ax.set_yticks(y, labels)
    ax.set(xlabel="Lift in conversion (percentage points)", title="Effect by segment (95% CI)")
    return _save(fig, out)


def plot_daily(novelty, out: Path) -> str:
    daily = novelty["daily"]
    fig, ax = plt.subplots(figsize=(6.5, 3.4))
    ax.plot(daily["day_index"] + 1, daily["diff"] * 100, marker="o", color=C_TREAT)
    ax.axhline(0, color="crimson", ls="--")
    ax.set(xlabel="Experiment day", ylabel="Daily lift (pp)", title="Daily lift (novelty-effect check)")
    return _save(fig, out)


def plot_sequential(interim, out: Path) -> str:
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    ax.plot(interim["info_fraction"], interim["z"], "o-", color=C_TREAT, label="observed z")
    ax.plot(interim["info_fraction"], interim["obf_boundary"], "--", color="crimson", label="O'Brien-Fleming boundary")
    ax.plot(interim["info_fraction"], -interim["obf_boundary"], "--", color="crimson")
    ax.axhline(interim["naive_boundary"].iloc[0], color="grey", ls=":", label="naive 1.96")
    ax.axhline(-interim["naive_boundary"].iloc[0], color="grey", ls=":")
    ax.set(xlabel="Fraction of planned sample", ylabel="z statistic", title="Interim looks vs stopping boundaries")
    ax.legend(fontsize=8)
    return _save(fig, out)


def plot_peeking(sim, out: Path) -> str:
    names = ["Single look", "Naive peeking", "O'Brien-Fleming", "Pocock"]
    vals = [sim["alpha_nominal"], sim["false_positive_rate_naive_peeking"],
            sim["false_positive_rate_obrien_fleming"], sim["false_positive_rate_pocock"]]
    fig, ax = plt.subplots(figsize=(6, 3.4))
    ax.bar(names, np.array(vals) * 100, color=["#8d99ae", "crimson", C_TREAT, C_TREAT])
    for i, v in enumerate(vals):
        ax.text(i, v * 100 + 0.2, f"{v:.1%}", ha="center")
    ax.set(ylabel="False-positive rate (%)", title=f"Peeking {sim['n_looks']} times when there is NO effect")
    return _save(fig, out)
