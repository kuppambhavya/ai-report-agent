"""The agent: runs every step, and checks its own work before answering.

    clean -> find anomalies -> calculate facts -> write summary -> verify
                                                       ^              |
                                                       +-- retry -----+
                                              (with the exact numbers that failed)

If the AI still can't produce a fully verified summary after a few tries,
the agent falls back to the template summary rather than show unchecked numbers.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from .anomalies import find_anomalies
from .cleaning import CleaningResult, clean_dataframe
from .facts import compute_facts
from .summary import LLM, SYSTEM_PROMPT, anthropic_llm, build_user_message, template_summary
from .verify import find_unsupported_numbers

MAX_ATTEMPTS = 3


@dataclass
class SummaryResult:
    text: str
    source: str  # "ai" or "template"
    attempts: int = 0
    rejected: list[list[str]] = field(default_factory=list)  # bad numbers per failed try


@dataclass
class Report:
    cleaning: CleaningResult
    anomalies: list[dict]
    facts: dict
    summary: SummaryResult

    def to_markdown(self) -> str:
        s = self.summary
        if s.source == "ai":
            note = f"Written by AI and verified against the data (attempt {s.attempts})."
        elif s.attempts:
            note = (
                f"AI summary failed number checks {s.attempts} time(s); "
                "showing the template summary instead."
            )
        else:
            note = "Template summary (no AI key set)."
        parts = ["# Data Report", "", "## Summary", s.text, "", f"_{note}_", ""]
        parts += ["## What was cleaned"] + [f"- {line}" for line in self.cleaning.log] + [""]
        parts.append("## Anomalies")
        if self.anomalies:
            parts += ["| Row | Column | Value | Reason |", "|---|---|---|---|"]
            parts += [
                f"| {a['row']} | {a['column']} | {a['value']:,.2f} | {a['reason']} |"
                for a in self.anomalies
            ]
        else:
            parts.append("None found.")
        return "\n".join(parts) + "\n"


def write_verified_summary(
    facts: dict,
    anomalies: list[dict],
    cleaning_log: list[str],
    llm: LLM | None,
    max_attempts: int = MAX_ATTEMPTS,
) -> SummaryResult:
    if llm is None:
        return SummaryResult(template_summary(facts), source="template")

    messages = [{"role": "user", "content": build_user_message(facts, anomalies, cleaning_log)}]
    rejected: list[list[str]] = []

    for attempt in range(1, max_attempts + 1):
        draft = llm(SYSTEM_PROMPT, messages)
        bad_numbers = find_unsupported_numbers(draft, facts)
        if not bad_numbers:
            return SummaryResult(draft, source="ai", attempts=attempt, rejected=rejected)

        # Tell the model exactly what was wrong, and ask it to fix only that.
        rejected.append(bad_numbers)
        messages += [
            {"role": "assistant", "content": draft},
            {
                "role": "user",
                "content": (
                    "These numbers in your summary are not in FACTS: "
                    + ", ".join(bad_numbers)
                    + ". Rewrite the summary using only numbers from FACTS."
                ),
            },
        ]

    return SummaryResult(
        template_summary(facts), source="template", attempts=max_attempts, rejected=rejected
    )


def analyse(
    raw: pd.DataFrame,
    metric: str | None = None,
    llm: LLM | None = None,
    use_ai: bool = True,
) -> Report:
    """Run the whole pipeline on a raw table."""
    cleaning = clean_dataframe(raw)
    anomalies = find_anomalies(cleaning.data, cleaning.numeric_columns)
    facts = compute_facts(
        cleaning.data,
        cleaning.numeric_columns,
        cleaning.date_columns,
        cleaning.category_columns,
        anomalies,
        metric=metric,
    )
    if llm is None and use_ai:
        llm = anthropic_llm()
    summary = write_verified_summary(facts, anomalies, cleaning.log, llm)
    return Report(cleaning, anomalies, facts, summary)
