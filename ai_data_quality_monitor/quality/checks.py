"""Deterministic, pandas-based data quality checks.

Pure functions, no I/O -- Claude is only ever shown the *output* of these
checks (see ai/explain_quality.py), never asked to compute statistics itself.
"""

from typing import Any

import pandas as pd


def compute_null_rates(df: pd.DataFrame) -> dict[str, float]:
    return (df.isna().mean()).to_dict()


def find_duplicate_row_indices(df: pd.DataFrame) -> list[int]:
    """Row indices (0-based) that repeat an earlier, identical row.

    The first occurrence of a repeated row is not flagged -- only the
    later duplicate(s) are, matching pandas' own `duplicated()` semantics.
    """
    return df.index[df.duplicated(keep="first")].tolist()


def find_outliers_iqr(df: pd.DataFrame, columns: list[str] | None = None) -> dict[str, list[int]]:
    """Per numeric column, row indices flagged by the standard 1.5*IQR rule."""
    numeric_columns = columns if columns is not None else df.select_dtypes(include="number").columns.tolist()
    result: dict[str, list[int]] = {}
    for column in numeric_columns:
        series = df[column]
        q1, q3 = series.quantile(0.25), series.quantile(0.75)
        iqr = q3 - q1
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        result[column] = series.index[(series < lower) | (series > upper)].tolist()
    return result


def detect_schema_drift(current_dtypes: dict[str, str], reference_dtypes: dict[str, str]) -> dict[str, Any]:
    added = sorted(set(current_dtypes) - set(reference_dtypes))
    removed = sorted(set(reference_dtypes) - set(current_dtypes))
    changed = {
        column: {"was": reference_dtypes[column], "now": current_dtypes[column]}
        for column in sorted(set(current_dtypes) & set(reference_dtypes))
        if current_dtypes[column] != reference_dtypes[column]
    }
    return {"added_columns": added, "removed_columns": removed, "type_changed_columns": changed}


def run_quality_checks(df: pd.DataFrame, reference_schema: dict[str, str] | None = None) -> dict[str, Any]:
    current_dtypes = {column: str(dtype) for column, dtype in df.dtypes.items()}
    return {
        "row_count": len(df),
        "column_count": len(df.columns),
        "null_rates": compute_null_rates(df),
        "duplicate_row_indices": find_duplicate_row_indices(df),
        "outliers": find_outliers_iqr(df),
        "schema_drift": detect_schema_drift(current_dtypes, reference_schema) if reference_schema is not None else None,
        # Stored alongside the rest of the summary so a later upload of the
        # same dataset can pass this back in as `reference_schema`.
        "dtypes": current_dtypes,
    }
