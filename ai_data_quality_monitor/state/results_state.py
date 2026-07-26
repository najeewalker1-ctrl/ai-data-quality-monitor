"""Loads a single QualityCheckRun (by dynamic route param) for the results page."""

import json
from typing import Any

import plotly.graph_objects as go
import reflex as rx

from ai_data_quality_monitor.analytics.events import capture_event
from ai_data_quality_monitor.models import Dataset, QualityCheckRun
from ai_data_quality_monitor.state.auth_state import AppAuthState


class ResultsState(AppAuthState):
    found: bool = False
    filename: str = ""
    status: str = ""
    error_message: str = ""
    explanation: str = ""
    row_count: int = 0
    column_count: int = 0
    duplicate_count: int = 0
    null_rates: dict[str, float] = {}
    outlier_counts: dict[str, int] = {}
    scatter_points: list[dict[str, Any]] = []

    @rx.event
    def load_run(self):
        self.ensure_user()
        run_id = self.router.page.params.get("run_id", "")
        owner_id = self.tokeninfo.get("sub", "")

        with rx.session() as session:
            run = session.get(QualityCheckRun, run_id)
            dataset = session.get(Dataset, run.dataset_id) if run else None

        if run is None or dataset is None or dataset.owner_id != owner_id:
            self.found = False
            return

        self.found = True
        self.filename = dataset.original_filename
        self.status = run.status
        self.error_message = run.error_message or ""
        self.explanation = run.claude_explanation

        summary = json.loads(run.summary_json)
        self.row_count = summary["row_count"]
        self.column_count = summary["column_count"]
        self.duplicate_count = len(summary["duplicate_row_indices"])
        self.null_rates = summary["null_rates"]
        self.outlier_counts = {col: len(rows) for col, rows in summary["outliers"].items()}
        self.scatter_points = json.loads(run.scatter_json)

        capture_event(owner_id, "quality_run_viewed", {"run_id": run_id, "status": run.status})

    @rx.var(cache=True)
    def scatter_figure(self) -> go.Figure:
        """3D scatter of rows in PCA space, colored by anomaly score.

        Sequential single-hue colorscale (light -> dark) since color here
        encodes magnitude (anomaly severity), not category.
        """
        points = self.scatter_points
        if not points:
            return go.Figure()

        fig = go.Figure(
            data=[
                go.Scatter3d(
                    x=[p["x"] for p in points],
                    y=[p["y"] for p in points],
                    z=[p["z"] for p in points],
                    mode="markers",
                    marker={
                        "size": 4,
                        "color": [p["anomaly_score"] for p in points],
                        "colorscale": "Oranges",
                        "colorbar": {"title": "Anomaly score"},
                        "showscale": True,
                    },
                    text=[f"Row {p['row_index']} (score {p['anomaly_score']:.2f})" for p in points],
                    hoverinfo="text",
                )
            ]
        )
        fig.update_layout(
            margin={"l": 0, "r": 0, "b": 0, "t": 0},
            scene={"xaxis_title": "PC1", "yaxis_title": "PC2", "zaxis_title": "PC3"},
        )
        return fig
