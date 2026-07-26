"""Explain pandas-computed data quality findings in plain English via Claude Fable 5.

Claude is never asked to detect issues itself -- quality/checks.py is the sole
source of truth for statistics. Claude only explains, prioritizes, and drafts
remediation suggestions grounded in the numbers it's given.
"""

from dataclasses import dataclass
from typing import Any, Literal

from ai_data_quality_monitor.ai.anthropic_client import (
    CHAT_MODEL,
    FALLBACK_BETA_HEADER,
    FALLBACK_MODEL,
    anthropic_client,
)


@dataclass
class ExplainSuccess:
    status: Literal["success"]
    explanation: str
    served_by_model: str
    input_tokens: int
    output_tokens: int


@dataclass
class ExplainRefused:
    status: Literal["refused"]
    category: str | None


@dataclass
class ExplainError:
    status: Literal["error"]
    message: str


ExplainResult = ExplainSuccess | ExplainRefused | ExplainError


def _build_system_prompt() -> str:
    return (
        "You explain data quality findings from a CSV dataset in plain English. "
        "You are given only the computed statistics below (null rates, duplicate "
        "row counts, outlier counts per column, schema drift) -- these numbers are "
        "ground truth, already computed deterministically by pandas. Never invent "
        "or estimate a statistic that isn't given to you.\n\n"
        "For each real issue found: explain what it means in plain English, how "
        "severe it likely is, and suggest one or two concrete, practical fixes "
        "(e.g. imputation strategy, deduplication approach, whether an outlier "
        "looks like a data entry error vs. a real extreme value). If a category "
        "shows no issues (e.g. no nulls, no duplicates), don't invent a paragraph "
        "about it -- just skip it. Order findings by severity, worst first. Keep "
        "the whole response under 300 words."
    )


def _build_user_message(filename: str, summary: dict[str, Any]) -> str:
    lines = [f"Dataset: {filename}", f"Rows: {summary['row_count']}, Columns: {summary['column_count']}", ""]

    null_issues = {col: rate for col, rate in summary["null_rates"].items() if rate > 0}
    if null_issues:
        lines.append("Null rates (fraction missing) by column:")
        lines.extend(f"  - {col}: {rate:.1%}" for col, rate in null_issues.items())

    duplicate_count = len(summary["duplicate_row_indices"])
    if duplicate_count:
        lines.append(f"Duplicate rows: {duplicate_count} (row indices: {summary['duplicate_row_indices']})")

    outlier_issues = {col: rows for col, rows in summary["outliers"].items() if rows}
    if outlier_issues:
        lines.append("Outlier rows (1.5x IQR rule) by column:")
        lines.extend(f"  - {col}: {len(rows)} outlier row(s), indices {rows}" for col, rows in outlier_issues.items())

    drift = summary.get("schema_drift")
    if drift and (drift["added_columns"] or drift["removed_columns"] or drift["type_changed_columns"]):
        lines.append("Schema drift vs. the reference schema:")
        if drift["added_columns"]:
            lines.append(f"  - Added columns: {drift['added_columns']}")
        if drift["removed_columns"]:
            lines.append(f"  - Removed columns: {drift['removed_columns']}")
        if drift["type_changed_columns"]:
            lines.append(f"  - Type-changed columns: {drift['type_changed_columns']}")

    return "\n".join(lines)


def explain_quality(filename: str, summary: dict[str, Any]) -> ExplainResult:
    system_prompt = _build_system_prompt()
    user_message = _build_user_message(filename, summary)

    response = anthropic_client.beta.messages.create(
        model=CHAT_MODEL,
        max_tokens=1024,
        betas=[FALLBACK_BETA_HEADER],
        fallbacks=[{"model": FALLBACK_MODEL}],
        output_config={"effort": "medium"},
        system=[{"type": "text", "text": system_prompt, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user_message}],
    )

    # Must check before touching `content` -- a refusal is HTTP 200 with
    # empty or partial content, never an exception.
    if response.stop_reason == "refusal":
        category = response.stop_details.category if response.stop_details else None
        return ExplainRefused(status="refused", category=category)

    text_block = next((block for block in response.content if block.type == "text"), None)
    if text_block is None:
        return ExplainError(status="error", message="Model response contained no text content.")

    return ExplainSuccess(
        status="success",
        explanation=text_block.text,
        served_by_model=response.model,
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
    )
