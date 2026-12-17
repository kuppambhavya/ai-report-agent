"""Step 2: flag values that look wrong or unusual.

Uses the IQR (interquartile range) rule rather than mean ± 3 standard
deviations, because one huge outlier drags the mean and standard deviation
towards itself and can hide. The IQR is based on the middle 50% of the data,
so a single extreme value can't distort it.
"""

from __future__ import annotations

import pandas as pd

IQR_MULTIPLIER = 3.0  # 1.5 is the textbook value; 3.0 flags only clear outliers
MIN_ROWS = 8  # too few rows to say what "unusual" means


def find_anomalies(df: pd.DataFrame, numeric_columns: list[str]) -> list[dict]:
    anomalies: list[dict] = []

    for col in numeric_columns:
        values = df[col].dropna()
        if len(values) < MIN_ROWS:
            continue

        # Negative values in a column that is otherwise positive
        # (e.g. a quantity of -5) are usually data-entry errors.
        if (values > 0).mean() >= 0.9:
            for idx in values[values < 0].index:
                anomalies.append(
                    {
                        "row": int(idx) + 1,  # row number in the cleaned data, counting from 1
                        "column": col,
                        "value": float(df.at[idx, col]),
                        "reason": "Negative value in a column that is otherwise positive",
                    }
                )

        q1, q3 = values.quantile(0.25), values.quantile(0.75)
        iqr = q3 - q1
        if iqr == 0:
            continue
        low, high = q1 - IQR_MULTIPLIER * iqr, q3 + IQR_MULTIPLIER * iqr
        for idx in values[(values < low) | (values > high)].index:
            value = float(df.at[idx, col])
            if value < 0 and any(
                a["row"] == idx + 1 and a["column"] == col for a in anomalies
            ):
                continue  # already flagged as negative
            if value > high:
                reason = f"Unusually high (expected at most {high:,.2f})"
            else:
                reason = f"Unusually low (expected at least {low:,.2f})"
            anomalies.append(
                {"row": int(idx) + 1, "column": col, "value": value, "reason": reason}
            )

    return sorted(anomalies, key=lambda a: (a["row"], a["column"]))
