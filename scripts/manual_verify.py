"""One-off manual end-to-end verification script (not part of the app or CI).

Exercises the same code paths as UploadState.handle_upload, minus the
browser/OAuth layer: pandas checks -> PCA/anomaly scoring -> real Claude Fable
5 call -> persist to Postgres -> read back. Confirms the whole pipeline works
against real data before trusting the UI-driven flow (which needs a real
Google sign-in to test, left for the user after deploy).
"""

import json
import uuid

import pandas as pd
import reflex as rx

from ai_data_quality_monitor.ai.explain_quality import ExplainSuccess, explain_quality
from ai_data_quality_monitor.models import Dataset, QualityCheckRun, User
from ai_data_quality_monitor.quality.checks import run_quality_checks
from ai_data_quality_monitor.quality.pca import build_scatter_data

df = pd.read_csv("/tmp/seeded_quality.csv")
print(f"Loaded {len(df)} rows, {len(df.columns)} columns")

summary = run_quality_checks(df)
print("\n--- Computed summary ---")
print(json.dumps(summary, indent=2))

assert summary["row_count"] == 10
assert summary["duplicate_row_indices"] == [8], f"expected duplicate at index 8, got {summary['duplicate_row_indices']}"
assert summary["null_rates"]["amount"] == 0.1, f"expected 10% null rate, got {summary['null_rates']['amount']}"
assert summary["outliers"]["amount"] == [9], f"expected outlier at index 9, got {summary['outliers']['amount']}"
print("\nAll deterministic pandas checks match expected seeded issues.")

scatter = build_scatter_data(df)
assert len(scatter) == 10
assert scatter[9]["anomaly_score"] == max(p["anomaly_score"] for p in scatter), (
    "the seeded outlier row should have the highest anomaly score"
)
print("Scatter/anomaly scoring matches expected seeded outlier.")

print("\n--- Calling real Claude Fable 5 ---")
result = explain_quality("seeded_quality.csv", summary)
print(f"status: {result.status}")
if isinstance(result, ExplainSuccess):
    print(f"served_by_model: {result.served_by_model}")
    print(f"explanation:\n{result.explanation}")
else:
    raise SystemExit(f"Claude call did not succeed: {result}")

print("\n--- Persisting to Postgres ---")
dataset_id = str(uuid.uuid4())
run_id = str(uuid.uuid4())
with rx.session() as session:
    if session.get(User, "manual-verify-user") is None:
        session.add(User(id="manual-verify-user", email="verify@example.com", name="Manual Verify"))
        session.commit()
    session.add(
        Dataset(
            id=dataset_id,
            owner_id="manual-verify-user",
            original_filename="seeded_quality.csv",
            row_count=len(df),
            column_count=len(df.columns),
        )
    )
    session.add(
        QualityCheckRun(
            id=run_id,
            dataset_id=dataset_id,
            status="complete",
            summary_json=json.dumps(summary),
            scatter_json=json.dumps(scatter),
            claude_explanation=result.explanation,
        )
    )
    session.commit()

with rx.session() as session:
    read_back = session.get(QualityCheckRun, run_id)
    assert read_back is not None
    assert read_back.status == "complete"
    assert json.loads(read_back.summary_json)["duplicate_row_indices"] == [8]
    assert json.loads(read_back.scatter_json)[9]["row_index"] == 9

print("Read-back from Postgres matches what was written.")
print("\n=== END-TO-END VERIFICATION PASSED ===")
