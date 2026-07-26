"""Claude Fable 5 client -- same contract used across the portfolio's other apps.

Verified against the installed `anthropic` Python SDK (0.120.0) directly:
`client.beta.messages.create` accepts `betas`, `fallbacks`, and `output_config`
with identical field names to the TypeScript SDK (see
anthropic/types/beta/message_create_params.py in site-packages).
"""

import os

import anthropic

anthropic_client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

CHAT_MODEL = "claude-fable-5"

# Fable 5 requires org data retention >= 30 days -- a ZDR-configured org gets a
# 400 on every request regardless of payload. Check this once in the
# Anthropic Console, not per-request.
FALLBACK_MODEL = "claude-opus-4-8"
FALLBACK_BETA_HEADER = "server-side-fallback-2026-06-01"
