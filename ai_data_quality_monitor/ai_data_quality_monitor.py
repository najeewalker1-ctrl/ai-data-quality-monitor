"""AI Data Quality Monitor -- entrypoint and page routing."""

import reflex as rx

from ai_data_quality_monitor.pages.dashboard import dashboard_page
from ai_data_quality_monitor.pages.login import index_page
from ai_data_quality_monitor.pages.results import results_page
from ai_data_quality_monitor.state.results_state import ResultsState

app = rx.App()
app.add_page(index_page, route="/")
app.add_page(dashboard_page, route="/dashboard")
app.add_page(results_page, route="/results/[run_id]", on_load=ResultsState.load_run)
