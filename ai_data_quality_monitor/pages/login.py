import reflex as rx
from reflex_google_auth import GoogleAuthState, google_login, google_oauth_provider


def index_page() -> rx.Component:
    return google_oauth_provider(
        rx.center(
            rx.vstack(
                rx.heading("AI Data Quality Monitor", size="8"),
                rx.text(
                    "Upload a CSV. Get real, pandas-computed data quality checks, "
                    "a plain-English explanation from Claude, and a 3D view of "
                    "which rows are the problem.",
                    color="var(--gray-11)",
                    size="4",
                    max_width="32em",
                    text_align="center",
                ),
                rx.cond(
                    GoogleAuthState.token_is_valid,
                    rx.link(rx.button("Go to dashboard", size="3"), href="/dashboard"),
                    google_login(),
                ),
                spacing="5",
                align="center",
            ),
            min_height="90vh",
        )
    )
