"""Orchestrates: CSV upload -> pandas checks -> PCA/anomaly scoring -> Claude
explanation -> persist. Single event handler, no intermediate yields -- fine
at the demo-scale file sizes this app targets (15MB cap)."""

import io
import json
import uuid
from typing import Any

import pandas as pd
import reflex as rx
from sqlmodel import select

from ai_data_quality_monitor.ai.explain_quality import explain_quality
from ai_data_quality_monitor.analytics.events import capture_event
from ai_data_quality_monitor.models import Dataset, QualityCheckRun
from ai_data_quality_monitor.quality.checks import run_quality_checks
from ai_data_quality_monitor.quality.pca import build_scatter_data
from ai_data_quality_monitor.state.auth_state import AppAuthState

MAX_UPLOAD_BYTES = 15 * 1024 * 1024


def _previous_reference_schema(session, owner_id: str, filename: str) -> dict[str, str] | None:
    """Dtypes from this user's most recent prior upload of the same filename, if any."""
    previous_dataset = session.exec(
        select(Dataset)
        .where(Dataset.owner_id == owner_id, Dataset.original_filename == filename)
        .order_by(Dataset.created_at.desc())
    ).first()
    if previous_dataset is None:
        return None
    previous_run = session.exec(
        select(QualityCheckRun)
        .where(QualityCheckRun.dataset_id == previous_dataset.id, QualityCheckRun.status == "complete")
        .order_by(QualityCheckRun.created_at.desc())
    ).first()
    if previous_run is None:
        return None
    return json.loads(previous_run.summary_json).get("dtypes")


class UploadState(AppAuthState):
    uploading: bool = False
    error: str = ""

    @rx.var(cache=False)
    def runs(self) -> list[dict[str, Any]]:
        """Uncached (not `cache=True`) so it re-reads the database on every
        render -- e.g. right after login, or right after a batch upload
        completes, neither of which change any var this computation would
        otherwise be keyed on."""
        if not self.token_is_valid:
            return []
        owner_id = self.tokeninfo.get("sub", "")
        with rx.session() as session:
            rows = session.exec(
                select(QualityCheckRun, Dataset)
                .join(Dataset, QualityCheckRun.dataset_id == Dataset.id)
                .where(Dataset.owner_id == owner_id)
                .order_by(QualityCheckRun.created_at.desc())
            ).all()
        return [
            {
                "id": run.id,
                "filename": dataset.original_filename,
                "status": run.status,
                "row_count": dataset.row_count,
                "created_at": run.created_at.strftime("%Y-%m-%d %H:%M"),
            }
            for run, dataset in rows
        ]

    def _process_one_file(self, owner_id: str, uploaded: rx.UploadFile) -> str:
        """Runs the full pipeline for a single file. Returns the new run_id.
        Raises on any failure -- the caller records it against this filename
        and moves on to the next file rather than aborting the whole batch."""
        filename = uploaded.name or "upload.csv"

        raw_bytes = uploaded.file.read()
        if len(raw_bytes) > MAX_UPLOAD_BYTES:
            raise ValueError("File too large (max 15MB).")

        try:
            df = pd.read_csv(io.BytesIO(raw_bytes))
        except Exception as exc:
            raise ValueError(f"Could not parse as CSV: {exc}") from exc

        dataset_id = str(uuid.uuid4())
        run_id = str(uuid.uuid4())

        with rx.session() as session:
            reference_schema = _previous_reference_schema(session, owner_id, filename)
            summary = run_quality_checks(df, reference_schema=reference_schema)
            scatter = build_scatter_data(df)

            session.add(
                Dataset(
                    id=dataset_id,
                    owner_id=owner_id,
                    original_filename=filename,
                    row_count=len(df),
                    column_count=len(df.columns),
                )
            )
            session.add(
                QualityCheckRun(
                    id=run_id,
                    dataset_id=dataset_id,
                    status="running",
                    summary_json=json.dumps(summary),
                    scatter_json=json.dumps(scatter),
                )
            )
            session.commit()

        capture_event(owner_id, "dataset_uploaded", {"row_count": len(df), "column_count": len(df.columns)})

        result = explain_quality(filename, summary)

        with rx.session() as session:
            run = session.get(QualityCheckRun, run_id)
            if result.status == "success":
                run.status = "complete"
                run.claude_explanation = result.explanation
                capture_event(owner_id, "quality_explanation_generated", {"served_by_model": result.served_by_model})
            elif result.status == "refused":
                run.status = "failed"
                run.error_message = f"The model declined to explain this dataset (category: {result.category})."
                capture_event(owner_id, "quality_explanation_refused", {"category": result.category})
            else:
                run.status = "failed"
                run.error_message = result.message
                capture_event(owner_id, "quality_explanation_error", {"message": result.message})
            session.add(run)
            session.commit()

        return run_id

    @rx.event
    async def handle_upload(self, files: list[rx.UploadFile]):
        if not self.token_is_valid or not files:
            return

        self.ensure_user()
        owner_id = self.tokeninfo.get("sub", "")

        self.uploading = True
        self.error = ""
        yield

        run_ids: list[str] = []
        failures: list[str] = []

        for uploaded in files:
            filename = uploaded.name or "upload.csv"
            try:
                run_ids.append(self._process_one_file(owner_id, uploaded))
            except Exception as exc:
                # Any failure here (bad CSV, DB hiccup, Claude call error) is
                # caught per-file so one bad file in a batch doesn't silently
                # swallow the rest, and is always surfaced to the UI rather
                # than failing the event handler with nothing shown.
                failures.append(f"{filename}: {exc}")

        self.uploading = False
        if failures:
            self.error = "; ".join(failures)

        if len(run_ids) == 1 and not failures:
            yield rx.redirect(f"/results/{run_ids[0]}")
