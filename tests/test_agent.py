"""Tests for the full agent, using a fake AI so no API key or internet is needed."""

from pathlib import Path

import pandas as pd

from report_agent import analyse
from report_agent.verify import find_unsupported_numbers

SAMPLE = Path(__file__).parent.parent / "data" / "messy_sales.csv"


def fake_llm(replies):
    """A pretend AI that returns the given replies in order, and records the conversation."""
    calls = []

    def llm(system, messages):
        calls.append(list(messages))
        return replies[len(calls) - 1]

    llm.calls = calls
    return llm


def sample_report(**kwargs):
    return analyse(pd.read_csv(SAMPLE), **kwargs)


def test_full_pipeline_on_messy_sample():
    report = sample_report(use_ai=False)
    assert report.facts["metric"] == "revenue"
    assert report.facts["row_count"] == 300  # 303 rows minus 3 duplicates
    assert report.cleaning.data["region"].nunique() == 5
    flagged = {a["value"] for a in report.anomalies}
    assert 48_500 in flagged and -4 in flagged


def test_flagged_rows_do_not_distort_totals():
    report = sample_report(use_ai=False)
    data, facts = report.cleaning.data, report.facts
    clean_rows = data[~data["revenue"].isin([48_500, -98])]
    assert facts["rows_excluded_from_totals"] == 2
    assert facts["columns"]["revenue"]["total"] == round(clean_rows["revenue"].sum(), 2)
    assert facts["revenue_total_including_flagged_rows"] == round(data["revenue"].sum(), 2)
    # With the £48,500 typo removed, no single region has half of all revenue
    assert facts["breakdowns"]["region"][0]["share_percent"] < 30


def test_template_summary_passes_its_own_number_check():
    report = sample_report(use_ai=False)
    assert report.summary.source == "template"
    assert find_unsupported_numbers(report.summary.text, report.facts) == []


def test_agent_retries_when_ai_invents_a_number():
    base = sample_report(use_ai=False)
    rows = base.facts["row_count"]
    llm = fake_llm([f"- We had {rows} rows and revenue grew 99.9%.", f"- We had {rows} rows."])

    report = sample_report(llm=llm)

    assert report.summary.source == "ai"
    assert report.summary.attempts == 2
    assert report.summary.rejected == [["99.9"]]
    # The second request told the AI exactly which number was wrong
    assert "99.9" in llm.calls[1][-1]["content"]


def test_agent_falls_back_to_template_if_ai_keeps_failing():
    llm = fake_llm(["Revenue was £7 trillion."] * 3)
    report = sample_report(llm=llm)
    assert report.summary.source == "template"
    assert report.summary.attempts == 3
    assert "trillion" not in report.summary.text
