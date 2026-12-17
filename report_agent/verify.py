"""Step 4b: check that every number in the AI's summary is real.

Language models sometimes produce numbers that sound right but aren't
("hallucinations"). In a business report that's worse than no report, so
every number in the summary must be a correct rounding of a calculated fact.
"""

from __future__ import annotations

import re

from .facts import all_fact_numbers

# A number, optionally with commas/decimals and a scale word after it.
_NUMBER = re.compile(
    r"(?<![\w.])(-?\d[\d,]*(?:\.\d+)?)\s*(k|m|bn|tn|thousand|million|billion|trillion)?\b",
    re.IGNORECASE,
)
_ISO_DATE = re.compile(r"\b\d{4}-\d{2}(?:-\d{2})?\b")
_SCALE = {
    "k": 1e3, "thousand": 1e3,
    "m": 1e6, "million": 1e6,
    "bn": 1e9, "billion": 1e9,
    "tn": 1e12, "trillion": 1e12,
}

# Small whole numbers ("the top 3 regions") are allowed without a matching fact.
SMALL_NUMBER_LIMIT = 10


def extract_numbers(text: str) -> list[tuple[str, float, float]]:
    """Return (as_written, value, tolerance) for every number in the text.

    The tolerance is half of the last digit shown, so "£1.2 million" matches
    anything from 1.15m to 1.25m, which is what a correct rounding means.
    """
    text = _ISO_DATE.sub(" ", text)  # month labels are checked as text, not numbers
    found = []
    for match in _NUMBER.finditer(text):
        digits, scale_word = match.group(1), match.group(2)
        decimals = len(digits.split(".")[1]) if "." in digits else 0
        scale = _SCALE.get(scale_word.lower(), 1) if scale_word else 1
        value = float(digits.replace(",", "")) * scale
        tolerance = 0.5 * 10 ** (-decimals) * scale
        found.append((match.group(0).strip(), value, tolerance))
    return found


def find_unsupported_numbers(summary: str, facts: dict) -> list[str]:
    """List every number in the summary that doesn't match a fact."""
    allowed = all_fact_numbers(facts)
    problems = []
    for written, value, tolerance in extract_numbers(summary):
        is_small_count = value.is_integer() and 0 <= value <= SMALL_NUMBER_LIMIT
        if is_small_count:  # scaled numbers like "7 trillion" are never small
            continue
        matches = any(
            abs(abs(value) - abs(fact)) <= tolerance + 1e-9 for fact in allowed
        )
        if not matches:
            problems.append(written)
    return problems
