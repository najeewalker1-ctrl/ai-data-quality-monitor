import reflex as rx
from reflex_google_auth import GoogleAuthState, require_google_login

from ai_data_quality_monitor.state.upload_state import UploadState


def _status_badge(status: rx.Var[str]) -> rx.Component:
    return rx.badge(
        status,
        color_scheme=rx.cond(status == "complete", "green", rx.cond(status == "failed", "red", "gray")),
    )


def _runs_table() -> rx.Component:
    return rx.cond(
        UploadState.runs.length() > 0,
        rx.table.root(
            rx.table.header(
                rx.table.row(
                    rx.table.column_header_cell("Dataset"),
                    rx.table.column_header_cell("Rows"),
                    rx.table.column_header_cell("Status"),
                    rx.table.column_header_cell("Uploaded"),
                )
            ),
            rx.table.body(
                rx.foreach(
                    UploadState.runs,
                    lambda run: rx.table.row(
                        rx.table.cell(
                            rx.link(run["filename"], href=f"/results/{run['id']}")
                        ),
                        rx.table.cell(run["row_count"]),
                        rx.table.cell(_status_badge(run["status"])),
                        rx.table.cell(run["created_at"]),
                    ),
                )
            ),
            width="100%",
        ),
        rx.text("No datasets uploaded yet.", color="var(--gray-10)"),
    )


@require_google_login
def dashboard_page() -> rx.Component:
    return rx.container(
        rx.vstack(
            rx.hstack(
                rx.heading("Your datasets", size="7"),
                rx.spacer(),
                rx.text(GoogleAuthState.user_email, size="2", color="var(--gray-10)"),
                width="100%",
                align="center",
            ),
            rx.upload(
                rx.vstack(
                    rx.icon("upload", size=24),
                    rx.text("Drop one or more CSVs here, or click to choose"),
                    align="center",
                    spacing="2",
                    padding="2em",
                ),
                accept={"text/csv": [".csv"]},
                max_files=10,
                multiple=True,
                # Fires immediately with the dropped file(s) -- no separate
                # submit button needed for an auto-process flow. Each file in
                # the batch is processed and reported independently in
                # UploadState.handle_upload, so one bad file doesn't block
                # the rest.
                on_drop=UploadState.handle_upload,
                border="2px dashed var(--gray-8)",
                border_radius="12px",
                width="100%",
            ),
            rx.cond(UploadState.uploading, rx.text("Processing... this can take a few seconds per file.")),
            rx.cond(UploadState.error != "", rx.text(UploadState.error, color="red")),
            _runs_table(),
            spacing="5",
            width="100%",
            padding_y="2em",
        ),
        max_width="60em",
    )
