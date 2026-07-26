"""Server-side analytics via posthog-python. No-ops without a configured key."""

import os

import posthog

_POSTHOG_KEY = os.environ.get("POSTHOG_API_KEY", "")
if _POSTHOG_KEY:
    posthog.api_key = _POSTHOG_KEY
    posthog.host = os.environ.get("POSTHOG_HOST", "https://us.i.posthog.com")


def capture_event(distinct_id: str, event: str, properties: dict | None = None) -> None:
    if not _POSTHOG_KEY:
        return
    posthog.capture(distinct_id=distinct_id, event=event, properties=properties or {})
