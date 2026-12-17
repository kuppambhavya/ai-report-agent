"""Step 4a: turn the facts into a short written summary.

Two ways to write it:
  * with an AI model (if an API key is set), for natural, readable prose
  * with a fixed template, which needs no API key and can never be wrong

The template is also the safety net if the AI keeps failing verification.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable

# An "LLM" here is any function that takes a system prompt and a list of
# chat messages and returns text. Keeping it this simple means the tests can
# pass in a fake model, and switching AI provider only touches this file.
LLM = Callable[[str, list[dict]], str]

SYSTEM_PROMPT = """You are a careful business analyst writing a short report summary.

Rules:
- Use ONLY numbers that appear in the FACTS JSON. Do not calculate new numbers
  (no new percentages, differences or averages). You may round a number, e.g.
  1234567.89 can be written as 1,234,568 or 1.23 million.
- Write 4 to 6 bullet points, then one line starting "Next step:" with a
  practical recommendation.
- Mention data-quality issues if there are anomalies. If FACTS has
  rows_excluded_from_totals, say that the totals leave those rows out.
- Plain English for a manager, no jargon, under 170 words."""


def build_user_message(facts: dict, anomalies: list[dict], cleaning_log: list[str]) -> str:
    return (
        "FACTS:\n" + json.dumps(facts, indent=2)
        + "\n\nANOMALIES (first 10):\n" + json.dumps(anomalies[:10], indent=2)
        + "\n\nCLEANING LOG:\n" + "\n".join(f"- {line}" for line in cleaning_log)
    )


def template_summary(facts: dict) -> str:
    """A plain summary built only from facts. Used without an API key, or as a fallback."""
    lines = []
    metric = facts.get("metric")
    lines.append(f"- The cleaned dataset has {facts['row_count']:,} rows.")
    excluded = facts.get("rows_excluded_from_totals")
    if excluded:
        lines.append(
            f"- {excluded} flagged row(s) are left out of the totals below "
            "until they are checked."
        )

    if "date_range" in facts:
        dr = facts["date_range"]
        lines.append(f"- It covers {dr['start']} to {dr['end']}.")

    if metric and metric in facts["columns"]:
        stats = facts["columns"][metric]
        lines.append(
            f"- Total {metric} is {stats['total']:,.2f} "
            f"(average {stats['average']:,.2f} per row)."
        )

    for col, groups in facts.get("breakdowns", {}).items():
        top = groups[0]
        share = ""
        if top["share_percent"] is not None:
            share = f" ({top['share_percent']}% of the total)"
        lines.append(f"- Highest {metric} by {col}: {top['name']} with {top['total']:,.2f}{share}.")

    if "monthly" in facts:
        m = facts["monthly"]
        lines.append(f"- Best month: {m['best_month']}; weakest month: {m['worst_month']}.")

    count = facts["anomaly_count"]
    if count:
        lines.append(f"- {count} value(s) look unusual and should be checked (see Anomalies).")
        lines.append("Next step: check the flagged rows with whoever owns the source data.")
    else:
        lines.append("Next step: no data issues found; this data is ready to share.")
    return "\n".join(lines)


def anthropic_llm(model: str | None = None) -> LLM | None:
    """Return a function that calls Claude, or None if no API key is set."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    import anthropic  # imported here so the project runs without it installed

    client = anthropic.Anthropic()
    model = model or os.environ.get("REPORT_AGENT_MODEL", "claude-haiku-5-5")

    def call(system: str, messages: list[dict]) -> str:
        response = client.messages.create(
            model=model, max_tokens=600, system=system, messages=messages
        )
        return "".join(block.text for block in response.content if block.type == "text").strip()

    return call
