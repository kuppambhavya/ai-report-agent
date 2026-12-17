import pandas as pd

from report_agent.cleaning import _to_number, clean_dataframe


def test_parses_money_strings():
    assert _to_number("£1,200.50") == 1200.50
    assert _to_number(" $300 ") == 300
    assert _to_number("(1,000)") == -1000  # accounting-style negative
    assert _to_number("not a number") is None
    assert _to_number(None) is None


def test_uk_and_iso_dates_are_both_read_correctly():
    # Regression test: with day-first parsing, pandas used to read the ISO
    # date 2026-03-05 as 3 May. All three of these mean 5 March 2026.
    raw = pd.DataFrame({"Order Date": ["05/03/2026", "2026-03-05", "5 Mar 2026"]})
    result = clean_dataframe(raw)
    assert result.date_columns == ["order_date"]
    assert (result.data["order_date"] == pd.Timestamp("2026-03-05")).all()


def test_standardises_text_and_then_removes_duplicates():
    raw = pd.DataFrame({"Region": ["North", " north ", "NORTH", "South"], "Sales": [1, 1, 1, 2]})
    result = clean_dataframe(raw)
    assert sorted(result.data["region"].unique()) == ["North", "South"]
    assert len(result.data) == 2  # the three "North, 1" rows were the same row
    assert any("duplicate" in line for line in result.log)


def test_mostly_text_column_is_not_forced_into_numbers():
    raw = pd.DataFrame({"code": ["A1", "B2", "C3", "D4", "5"]})
    result = clean_dataframe(raw)
    assert result.numeric_columns == []
    assert result.category_columns == ["code"]


def test_missing_values_are_reported_not_filled():
    raw = pd.DataFrame({"amount": ["£10", "", "£30"]})
    result = clean_dataframe(raw)
    assert result.data["amount"].isna().sum() == 1
    assert any("missing" in line for line in result.log)
