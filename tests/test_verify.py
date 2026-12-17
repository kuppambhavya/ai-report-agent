from report_agent.verify import extract_numbers, find_unsupported_numbers

FACTS = {
    "row_count": 300,
    "columns": {"revenue": {"total": 1_234_567.89, "average": 41.15}},
    "breakdowns": {"region": [{"name": "Edinburgh", "total": 5000.0, "share_percent": 23.46}]},
    "date_range": {"start": "2026-01-01", "end": "2026-06-29"},
}


def test_correct_roundings_are_accepted():
    text = (
        "Revenue was £1,234,568 (about 1.23 million), averaging £41.15 over 300 rows. "
        "Edinburgh led with 23.5% of revenue in 2026, covering 2026-01-01 to 2026-06-29."
    )
    assert find_unsupported_numbers(text, FACTS) == []


def test_made_up_numbers_are_caught():
    text = "Revenue grew 18% to £1.4 million, with 312 orders."
    assert find_unsupported_numbers(text, FACTS) == ["18", "1.4 million", "312"]


def test_rounding_too_far_is_caught():
    # 1.2 million means 1.15m to 1.25m, which includes 1,234,568: fine.
    assert find_unsupported_numbers("about 1.2 million", FACTS) == []
    # 1.3 million means 1.25m to 1.35m, which does not: caught.
    assert find_unsupported_numbers("about 1.3 million", FACTS) == ["1.3 million"]


def test_small_counts_are_allowed():
    assert find_unsupported_numbers("The top 3 regions", FACTS) == []


def test_extract_numbers_understands_scale_words():
    [(_, value, tolerance)] = extract_numbers("£2.5k")
    assert value == 2500
    assert tolerance == 50
