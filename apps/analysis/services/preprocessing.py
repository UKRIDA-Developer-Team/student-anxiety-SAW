"""
Preprocessing utilities for mining dataset.
For now only profiling/validation - no destructive cleaning.
"""
from __future__ import annotations

import csv
import io
from typing import Any

import pandas as pd

from apps.analysis.services import saw


def read_csv(file_obj_or_path) -> pd.DataFrame:
    """
    Read CSV with UTF-8/BOM tolerance, strip column whitespace, lowercase column names.
    Reject empty files.
    """
    if hasattr(file_obj_or_path, "read"):
        # File-like object
        content = file_obj_or_path.read()
        if isinstance(content, bytes):
            # Try utf-8-sig first for BOM
            try:
                text = content.decode("utf-8-sig")
            except Exception:
                text = content.decode("utf-8", errors="replace")
        else:
            text = str(content)
        # Reset pointer if possible
        try:
            file_obj_or_path.seek(0)
        except Exception:
            pass
        df = pd.read_csv(io.StringIO(text))
    else:
        # Path
        try:
            df = pd.read_csv(file_obj_or_path, encoding="utf-8-sig")
        except Exception:
            df = pd.read_csv(file_obj_or_path, encoding="utf-8")

    if df.empty:
        raise ValueError("EMPTY_DATASET")

    # Normalize column names
    df.columns = [str(c).strip().lower() for c in df.columns]
    return df


def profile_frame(df: pd.DataFrame) -> dict:
    """Profile frame for preview/validation."""
    columns = list(df.columns)
    row_count = int(len(df))
    # Duplicate count (full rows)
    duplicate_count = int(df.duplicated().sum())

    missing = {}
    for col in columns:
        try:
            missing[col] = int(df[col].isna().sum())
        except Exception:
            missing[col] = 0

    out_of_range = {}
    # Check against known ranges
    ranges = dict(saw.DEFAULT_CRITERION_RANGES)
    # Also add symptom scales
    symptom_scales = {
        "anxiety_score": (0, 21),
        "burnout_score": (0, 10),
        "stress_level": (1, 10),
    }
    all_ranges = {**ranges, **symptom_scales}

    for col in columns:
        if col in all_ranges:
            mn, mx = all_ranges[col]
            try:
                # Convert to numeric for checking
                series = pd.to_numeric(df[col], errors="coerce")
                # Count out of range (and not NA)
                mask = series.notna() & ((series < mn) | (series > mx))
                out_of_range[col] = int(mask.sum())
            except Exception:
                out_of_range[col] = 0
        else:
            out_of_range[col] = 0

    # Preview first 50 rows as JSON-safe
    preview_df = df.head(50).copy()
    preview = []
    for _, row in preview_df.iterrows():
        item = {}
        for col in columns:
            val = row[col]
            # Convert numpy types to native python
            try:
                if pd.isna(val):
                    item[col] = None
                elif hasattr(val, "item"):
                    item[col] = val.item()
                else:
                    # Try to convert
                    if isinstance(val, (int, float)) and not isinstance(val, bool):
                        item[col] = val
                    else:
                        item[col] = str(val)
            except Exception:
                item[col] = str(val)
        preview.append(item)

    warnings = []
    if "anxiety_score" not in [c.lower() for c in columns]:
        warnings.append("MISSING_TARGET")
    # Check for unknown columns vs expected
    expected = set(saw.RISK_FACTORS) | {"anxiety_score", "burnout_score", "stress_level"}
    unknown = [c for c in columns if c not in expected]
    if unknown:
        warnings.append("UNKNOWN_COLUMNS")
    if row_count == 0:
        warnings.append("EMPTY_DATASET")

    return {
        "columns": columns,
        "row_count": row_count,
        "duplicate_count": duplicate_count,
        "missing": missing,
        "out_of_range": out_of_range,
        "preview": preview,
        "warnings": warnings,
    }
