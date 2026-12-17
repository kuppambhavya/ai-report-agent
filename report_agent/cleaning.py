"""Step 1: turn a messy CSV into a clean table, and log every change made.

The cleaning log matters as much as the cleaning itself: a report is only
trustworthy if the reader can see exactly what was changed and why.
"""

from __future__ import annotations

import re
import warnings
from dataclasses import dataclass, field

import pandas as pd

# A column is converted to a number/date only if at least this share of its
# non-empty values can be parsed. This stops us turning a text column into
# mostly-missing numbers just because a few cells happen to look numeric.
PARSE_THRESHOLD = 0.8

# Matches things like "£1,200.50", "$ 300", "-45", "12.5%", "(1,000)"
_MONEY_CHARS = re.compile(r"[£$€,%\s]")


@dataclass
class CleaningResult:
    data: pd.DataFrame
    log: list[str] = field(default_factory=list)
    numeric_columns: list[str] = field(default_factory=list)
    date_columns: list[str] = field(default_factory=list)
    category_columns: list[str] = field(default_factory=list)


def _snake_case(name: str) -> str:
    """'  Order Date ' -> 'order_date'"""
    name = re.sub(r"[^0-9a-zA-Z]+", "_", str(name).strip()).strip("_")
    return name.lower() or "column"


def _to_number(value) -> float | None:
    """Parse one messy numeric cell. Returns None if it isn't a number."""
    if pd.isna(value):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text:
        return None
    negative = text.startswith("(") and text.endswith(")")  # accounting style
    text = _MONEY_CHARS.sub("", text.strip("()"))
    try:
        number = float(text)
    except ValueError:
        return None
    return -number if negative else number


_ISO_DATE = re.compile(r"^\d{4}-\d{1,2}-\d{1,2}")


def _parse_dates(series: pd.Series) -> pd.Series:
    """Parse a column with mixed date formats.

    UK dates are day-first (05/03/2026 = 5 March), so we parse with
    dayfirst=True. But with dayfirst=True, pandas also reads the ISO date
    "2026-03-05" as 3 May. So ISO dates (year first) are parsed separately,
    in their own unambiguous format, and everything else is parsed day-first.
    """
    text = series.astype("string")
    is_iso = text.str.match(_ISO_DATE).fillna(False).astype(bool)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        iso = pd.to_datetime(text[is_iso], errors="coerce", format="ISO8601")
        other = pd.to_datetime(text[~is_iso], errors="coerce", dayfirst=True, format="mixed")
    return pd.concat([iso, other]).reindex(series.index)


def _share_parsed(original: pd.Series, parsed: pd.Series) -> float:
    non_empty = original.dropna()
    non_empty = non_empty[non_empty.astype(str).str.strip() != ""]
    if len(non_empty) == 0:
        return 0.0
    return parsed.loc[non_empty.index].notna().mean()


def clean_dataframe(raw: pd.DataFrame) -> CleaningResult:
    df = raw.copy()
    log: list[str] = []

    # 1. Consistent column names
    new_names = {col: _snake_case(col) for col in df.columns}
    renamed = {old: new for old, new in new_names.items() if old != new}
    df = df.rename(columns=new_names)
    if renamed:
        log.append(f"Renamed {len(renamed)} column(s) to snake_case.")

    # 2. Remove rows and columns that are completely empty
    before = len(df)
    df = df.dropna(how="all")
    if before - len(df):
        log.append(f"Removed {before - len(df)} completely empty row(s).")
    empty_cols = [c for c in df.columns if df[c].isna().all()]
    if empty_cols:
        df = df.drop(columns=empty_cols)
        log.append(f"Removed empty column(s): {', '.join(empty_cols)}.")

    # 3. Tidy text: trim spaces, treat blank strings as missing
    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].astype("string").str.strip().replace("", pd.NA)

    # 4. Work out what each column really is
    numeric_cols, date_cols, category_cols = [], [], []
    for col in df.columns:
        series = df[col]
        if pd.api.types.is_numeric_dtype(series):
            numeric_cols.append(col)
            continue

        # Dates: only try columns whose name suggests a date, so that
        # values like "12" or "North" are never mistaken for dates.
        if any(word in col for word in ("date", "time", "day", "month")):
            parsed = _parse_dates(series)
            if _share_parsed(series, parsed) >= PARSE_THRESHOLD:
                bad = int(series.notna().sum() - parsed.notna().sum())
                df[col] = parsed
                date_cols.append(col)
                msg = f"Converted '{col}' to dates (mixed formats unified)."
                if bad:
                    msg += f" {bad} value(s) could not be read and were set to missing."
                log.append(msg)
                continue

        parsed = series.map(_to_number).astype("Float64")
        if _share_parsed(series, parsed) >= PARSE_THRESHOLD:
            bad = int(series.notna().sum() - parsed.notna().sum())
            df[col] = parsed.astype(float)
            numeric_cols.append(col)
            msg = f"Converted '{col}' to numbers (removed currency symbols and commas)."
            if bad:
                msg += f" {bad} value(s) could not be read and were set to missing."
            log.append(msg)
            continue

        # Categories: fix inconsistent capitalisation like "north"/"NORTH"
        before_unique = series.nunique()
        df[col] = series.str.title()
        after_unique = df[col].nunique()
        if after_unique < before_unique:
            log.append(
                f"Standardised capitalisation in '{col}' "
                f"({before_unique} spellings -> {after_unique} values)."
            )
        category_cols.append(col)

    # 5. Remove exact duplicates (done last, so " North" and "north" now match)
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    if before - len(df):
        log.append(f"Removed {before - len(df)} duplicate row(s).")

    # 6. Report (but don't invent) missing values
    for col in df.columns:
        missing = int(df[col].isna().sum())
        if missing:
            log.append(f"'{col}' has {missing} missing value(s); left as missing, not guessed.")

    if not log:
        log.append("No problems found: the data was already clean.")

    return CleaningResult(df, log, numeric_cols, date_cols, category_cols)
