"""Reads the YAML config file and turns it into typed Python objects."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import yaml


@dataclass
class GuardrailSpec:
    """Describes ONE guardrail metric (a metric that must not get worse)."""
    name: str
    column: str
    kind: str                      # "mean" or "proportion"
    higher_is_worse: bool
    tolerance: float               # largest harm we accept (same units as the metric)
    subset_column: Optional[str] = None   # e.g. only look at rows where converted == 1


@dataclass
class Config:
    """Everything the pipeline needs to know, in one object."""
    root: Path
    experiment_name: str
    hypothesis_null: str
    hypothesis_alt: str
    group_col: str
    user_col: str
    time_col: str
    primary_metric: str
    revenue_col: str
    segment_cols: List[str]
    control_label: str
    treatment_label: str
    alpha: float
    power: float
    baseline_rate: float
    mde_abs: float
    practical_min_abs: float
    alternative: str
    treatment_share: float
    srm_alpha: float
    daily_traffic: int
    guardrails: List[GuardrailSpec]
    n_boot: int
    seed: int
    n_looks: int
    n_sims: int
    data_path: str
    output_dir: str
    generator: dict = field(default_factory=dict)

    def path(self, relative: str) -> Path:
        """Turn a project-relative path into an absolute one."""
        return self.root / relative


def load_config(config_path: str | Path) -> Config:
    """Load config/experiment.yaml (project root = the folder above config/)."""
    config_path = Path(config_path).resolve()
    root = config_path.parent.parent
    raw = yaml.safe_load(config_path.read_text())

    ex, col, lab, de = raw["experiment"], raw["columns"], raw["labels"], raw["design"]
    guardrails = [GuardrailSpec(**g) for g in raw.get("guardrails", [])]
    return Config(
        root=root,
        experiment_name=ex["name"],
        hypothesis_null=ex["hypothesis_null"],
        hypothesis_alt=ex["hypothesis_alt"],
        group_col=col["group"],
        user_col=col["user"],
        time_col=col["time"],
        primary_metric=col["primary_metric"],
        revenue_col=col["revenue"],
        segment_cols=list(col.get("segments", [])),
        control_label=lab["control"],
        treatment_label=lab["treatment"],
        alpha=de["alpha"],
        power=de["power"],
        baseline_rate=de["baseline_rate"],
        mde_abs=de["mde_abs"],
        practical_min_abs=de["practical_min_abs"],
        alternative=de["alternative"],
        treatment_share=de["treatment_share"],
        srm_alpha=de["srm_alpha"],
        daily_traffic=de["daily_traffic"],
        guardrails=guardrails,
        n_boot=raw["sensitivity"]["n_boot"],
        seed=raw["sensitivity"]["seed"],
        n_looks=raw["sequential"]["n_looks"],
        n_sims=raw["sequential"]["n_sims"],
        data_path=raw["paths"]["data"],
        output_dir=raw["paths"]["output"],
        generator=raw.get("generator", {}),
    )
