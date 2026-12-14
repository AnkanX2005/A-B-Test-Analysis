"""Load the CSV and clean it, keeping a written record of everything removed."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

import pandas as pd

from .config import Config


def load_data(path: str | Path, time_col: str) -> pd.DataFrame:
    """Read the CSV; `parse_dates` turns the timestamp text into real datetimes."""
    return pd.read_csv(path, parse_dates=[time_col])


def clean_data(df: pd.DataFrame, cfg: Config) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Return (clean_df, report).  Every removal is counted so nothing disappears silently."""
    report: Dict[str, int] = {"rows_in": len(df)}

    # 1. required columns must exist
    needed = [cfg.user_col, cfg.group_col, cfg.time_col, cfg.primary_metric, cfg.revenue_col]
    missing_cols = [c for c in needed if c not in df.columns]
    if missing_cols:
        raise ValueError(f"CSV is missing required columns: {missing_cols}")

    # 2. users that appear in BOTH groups are contaminated -> drop all their rows
    groups_per_user = df.groupby(cfg.user_col)[cfg.group_col].nunique()
    contaminated = groups_per_user[groups_per_user > 1].index
    report["contaminated_users_removed"] = len(contaminated)
    df = df[~df[cfg.user_col].isin(contaminated)]

    # 3. exact duplicates of the same user -> keep the first row
    before = len(df)
    df = df.drop_duplicates(subset=cfg.user_col, keep="first")
    report["duplicate_rows_removed"] = before - len(df)

    # 4. rows without a group or primary metric cannot be analysed
    before = len(df)
    df = df.dropna(subset=[cfg.group_col, cfg.primary_metric])
    report["rows_missing_key_fields"] = before - len(df)

    # 5. only the two labels we expect; primary metric must be 0/1
    before = len(df)
    df = df[df[cfg.group_col].isin([cfg.control_label, cfg.treatment_label])]
    df = df[df[cfg.primary_metric].isin([0, 1])]
    report["rows_invalid_label_or_metric"] = before - len(df)

    report["rows_out"] = len(df)
    return df.reset_index(drop=True), report
