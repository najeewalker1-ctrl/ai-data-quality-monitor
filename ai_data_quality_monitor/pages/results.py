import reflex as rx
from reflex_google_auth import require_google_login

from ai_data_quality_monitor.components.quality_scene import quality_scene
from ai_data_quality_monitor.state.results_state import ResultsState


def _stat_tile(label: str, value: rx.Var) -> rx.Component:
    return rx.vstack(
        rx.text(label, size="2", color="var(--gray-10)"),
        rx.heading(value, size="6"),
        align="start",
        spacing="1",
        padding="1em",
        border="1px solid var(--gray-6)",
        border_radius="10px",
        min_width="10em",
    )


def _breakdown_table() -> rx.Component:
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                rx.table.column_header_cell("Column"),
                rx.table.column_header_cell("Null rate"),
                rx.table.column_header_cell("Outliers"),
            )
        ),
        rx.table.body(
            rx.foreach(
                ResultsState.null_rates.keys(),
                lambda col: rx.table.row(
                    rx.table.cell(col),
                    rx.table.cell(f"{ResultsState.null_rates[col] * 100:.1f}%"),
                    rx.table.cell(ResultsState.outlier_counts.get(col, 0)),
                ),
            )
        ),
        width="100%",
    )


@require_google_login
def results_page() -> rx.Component:
    return rx.container(
        rx.cond(
            ResultsState.found,
            rx.vstack(
                rx.link("← All datasets", href="/dashboard", size="2", color="var(--gray-10)"),
                rx.heading(ResultsState.filename, size="7"),
                rx.hstack(
                    _stat_tile("Rows", ResultsState.row_count),
                    _stat_tile("Columns", ResultsState.column_count),
                    _stat_tile("Duplicate rows", ResultsState.duplicate_count),
                    spacing="4",
                    wrap="wrap",
                ),
                rx.cond(
                    ResultsState.status == "complete",
                    rx.vstack(
                        rx.heading("Embedding space of rows (colored by anomaly score)", size="4"),
                        quality_scene(),
                        rx.heading("Claude's explanation", size="4"),
                        rx.text(ResultsState.explanation, white_space="pre-wrap"),
                        rx.heading("Per-column breakdown", size="4"),
                        _breakdown_table(),
                        spacing="4",
                        width="100%",
                    ),
                    rx.text(f"Run failed: {ResultsState.error_message}", color="red"),
                ),
                spacing="5",
                width="100%",
                padding_y="2em",
            ),
            rx.center(rx.text("Dataset not found."), min_height="50vh"),
        ),
        max_width="60em",
    )
