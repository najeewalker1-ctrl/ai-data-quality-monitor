"""3D scatter of a dataset's rows, colored by anomaly score."""

import reflex as rx

from ai_data_quality_monitor.state.results_state import ResultsState


def quality_scene() -> rx.Component:
    return rx.plotly(data=ResultsState.scatter_figure, width="100%", height="500px", use_resize_handler=True)
