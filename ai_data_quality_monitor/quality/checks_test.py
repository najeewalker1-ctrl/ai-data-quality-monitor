import pandas as pd

from ai_data_quality_monitor.quality.checks import (
    compute_null_rates,
    detect_schema_drift,
    find_duplicate_row_indices,
    find_outliers_iqr,
    run_quality_checks,
)


def test_compute_null_rates_reports_fraction_missing_per_column():
    df = pd.DataFrame({"a": [1, None, 3, None], "b": [1, 2, 3, 4]})
    rates = compute_null_rates(df)
    assert rates["a"] == 0.5
    assert rates["b"] == 0.0


def test_find_duplicate_row_indices_flags_only_the_repeat_not_the_original():
    df = pd.DataFrame({"a": [1, 2, 1, 3], "b": ["x", "y", "x", "z"]})
    dupes = find_duplicate_row_indices(df)
    assert dupes == [2]


def test_find_duplicate_row_indices_returns_empty_when_no_duplicates():
    df = pd.DataFrame({"a": [1, 2, 3]})
    assert find_duplicate_row_indices(df) == []


def test_find_outliers_iqr_flags_a_clear_outlier():
    # Tight cluster around 10 plus one wildly distant point.
    df = pd.DataFrame({"value": [10, 11, 9, 10, 12, 9, 10, 11, 500]})
    outliers = find_outliers_iqr(df)
    assert outliers["value"] == [8]


def test_find_outliers_iqr_reports_no_outliers_for_uniform_data():
    df = pd.DataFrame({"value": [10, 11, 9, 10, 12, 9, 10, 11]})
    outliers = find_outliers_iqr(df)
    assert outliers["value"] == []


def test_find_outliers_iqr_skips_non_numeric_columns():
    df = pd.DataFrame({"value": [10, 11, 9, 500], "label": ["a", "b", "c", "d"]})
    outliers = find_outliers_iqr(df)
    assert "label" not in outliers


def test_detect_schema_drift_reports_added_removed_and_type_changed_columns():
    reference = {"id": "int64", "name": "object", "amount": "float64"}
    current = {"id": "object", "name": "object", "new_col": "int64"}
    drift = detect_schema_drift(current, reference)
    assert drift["added_columns"] == ["new_col"]
    assert drift["removed_columns"] == ["amount"]
    assert drift["type_changed_columns"] == {"id": {"was": "int64", "now": "object"}}


def test_detect_schema_drift_reports_no_drift_for_identical_schema():
    schema = {"id": "int64", "name": "object"}
    drift = detect_schema_drift(schema, schema)
    assert drift["added_columns"] == []
    assert drift["removed_columns"] == []
    assert drift["type_changed_columns"] == {}


def test_run_quality_checks_integrates_all_checks_into_one_summary():
    df = pd.DataFrame(
        {
            "id": [1, 2, 3, 3, 4],
            "amount": [10.0, None, 12.0, 12.0, 9999.0],
        }
    )
    summary = run_quality_checks(df)
    assert summary["row_count"] == 5
    assert summary["column_count"] == 2
    assert summary["null_rates"]["amount"] == 0.2
    assert summary["duplicate_row_indices"] == [3]
    assert summary["outliers"]["amount"] == [4]
    assert summary["schema_drift"] is None  # no reference schema provided
    assert summary["dtypes"] == {"id": "int64", "amount": "float64"}


def test_run_quality_checks_dtypes_are_reusable_as_a_future_reference_schema():
    reference_run = run_quality_checks(pd.DataFrame({"id": [1, 2], "amount": [1.0, 2.0]}))
    later_run = run_quality_checks(
        pd.DataFrame({"id": ["a", "b"], "amount": [1.0, 2.0]}),
        reference_schema=reference_run["dtypes"],
    )
    assert later_run["schema_drift"]["type_changed_columns"] == {"id": {"was": "int64", "now": "object"}}
