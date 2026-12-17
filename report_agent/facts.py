"""Step 3: calculate the facts the report is allowed to talk about.

All maths happens here, in pandas, never in the language model. The AI's
only job is to turn these facts into readable sentences.
"""

from __future__ import annotations

import pandas as pd

MAX_CATEGORIES = 15  # break down by a column only if it has few distinct values


def _r(x: float) -> float:
    return round(float(x), 2)


def choose_metric(df: pd.DataFrame, numeric_columns: list[str]) -> str | None:
    """Pick the column the report is 'about' (e.g. revenue).

    Prefers money-sounding names, and skips ID-like columns where every
    value is different and whole (order numbers are not worth summing).
    """
    # In priority order: a "revenue" column beats a "price" column.
    preferred = ("revenue", "sales", "amount", "total", "value", "cost", "price")
    for word in preferred:
        for col in numeric_columns:
            if word in col:
                return col
    for col in numeric_columns:
        values = df[col].dropna()
        looks_like_id = values.is_unique and (values % 1 == 0).all()
        if not looks_like_id and "id" not in col.split("_"):
            return col
    return numeric_columns[0] if numeric_columns else None


def compute_facts(
    df: pd.DataFrame,
    numeric_columns: list[str],
    date_columns: list[str],
    category_columns: list[str],
    anomalies: list[dict],
    metric: str | None = None,
    exclude_flagged: bool = True,
) -> dict:
    metric = metric or choose_metric(df, numeric_columns)
    facts: dict = {
        "row_count": len(df),
        "column_count": len(df.columns),
        "anomaly_count": len(anomalies),
        "flagged_values": [_r(a["value"]) for a in anomalies[:10]],
        "metric": metric,
        "columns": {},
    }

    # One typo like £48,500 instead of £48.50 can make a whole region or month
    # look like the "winner". So by default, flagged rows are left out of the
    # totals below, and the report says how many and what difference it made.
    flagged_rows = sorted({a["row"] - 1 for a in anomalies})
    if exclude_flagged and flagged_rows:
        full = df
        df = df.drop(index=flagged_rows)
        facts["rows_excluded_from_totals"] = len(flagged_rows)
        if metric:
            facts[f"{metric}_total_including_flagged_rows"] = _r(full[metric].sum())

    for col in numeric_columns:
        values = df[col].dropna()
        if values.empty:
            continue
        facts["columns"][col] = {
            "total": _r(values.sum()),
            "average": _r(values.mean()),
            "min": _r(values.min()),
            "max": _r(values.max()),
        }

    if date_columns:
        date_col = date_columns[0]
        dates = df[date_col].dropna()
        if not dates.empty:
            facts["date_range"] = {
                "column": date_col,
                "start": dates.min().date().isoformat(),
                "end": dates.max().date().isoformat(),
            }

    if metric is None:
        return facts

    grand_total = df[metric].sum()

    # Breakdown by each category column, e.g. revenue per region
    facts["breakdowns"] = {}
    for col in category_columns:
        if not 1 < df[col].nunique() <= MAX_CATEGORIES:
            continue
        totals = df.groupby(col)[metric].sum().sort_values(ascending=False)
        facts["breakdowns"][col] = [
            {
                "name": str(name),
                "total": _r(total),
                "share_percent": _r(100 * total / grand_total) if grand_total else None,
            }
            for name, total in totals.items()
        ]

    # Trend over time, month by month
    if date_columns:
        date_col = date_columns[0]
        monthly = (
            df.dropna(subset=[date_col])
            .groupby(df[date_col].dt.to_period("M"))[metric]
            .sum()
        )
        if len(monthly) >= 2:
            first, last = monthly.iloc[0], monthly.iloc[-1]
            facts["monthly"] = {
                "totals": {str(p): _r(v) for p, v in monthly.items()},
                "best_month": str(monthly.idxmax()),
                "worst_month": str(monthly.idxmin()),
                "first_to_last_change_percent": _r(100 * (last - first) / first) if first else None,
            }

    return facts


def all_fact_numbers(facts) -> list[float]:
    """Flatten every number in the facts, so a summary can be checked against them."""
    numbers: list[float] = []
    if isinstance(facts, bool):
        return numbers
    if isinstance(facts, (int, float)):
        return [float(facts)]
    if isinstance(facts, dict):
        for key, value in facts.items():
            numbers += all_fact_numbers(value)
            if isinstance(key, str) and key[:4].isdigit():  # month keys like "2026-03"
                numbers.append(float(key[:4]))
    elif isinstance(facts, list):
        for value in facts:
            numbers += all_fact_numbers(value)
    elif isinstance(facts, str) and len(facts) >= 4 and facts[:4].isdigit():
        numbers.append(float(facts[:4]))  # years from dates like "2026-01-31"
    return numbers
