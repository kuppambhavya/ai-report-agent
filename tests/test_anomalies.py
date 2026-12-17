import pandas as pd

from report_agent.anomalies import find_anomalies


def test_flags_extreme_value_and_negative_value():
    values = [100, 105, 98, 110, 102, 95, 101, 99, 10_000, -5]
    df = pd.DataFrame({"revenue": values})
    anomalies = find_anomalies(df, ["revenue"])
    flagged = {a["value"] for a in anomalies}
    assert flagged == {10_000, -5}


def test_normal_data_has_no_anomalies():
    df = pd.DataFrame({"revenue": [100, 105, 98, 110, 102, 95, 101, 99, 104, 97]})
    assert find_anomalies(df, ["revenue"]) == []


def test_too_few_rows_are_not_judged():
    df = pd.DataFrame({"revenue": [1, 2, 1_000_000]})
    assert find_anomalies(df, ["revenue"]) == []
