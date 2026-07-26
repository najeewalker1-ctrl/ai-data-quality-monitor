import os

import reflex as rx

config = rx.Config(
    app_name="ai_data_quality_monitor",
    db_url=os.environ.get("DATABASE_URL", "sqlite:///reflex.db"),
    plugins=[
        rx.plugins.SitemapPlugin(),
        rx.plugins.TailwindV4Plugin(),
        rx.plugins.RadixThemesPlugin(),
    ],
)