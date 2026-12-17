"""Command line: python -m report_agent data.csv [--metric revenue] [--out report.md]"""

import argparse
import sys
from pathlib import Path

import pandas as pd

from .agent import analyse


def main() -> int:
    parser = argparse.ArgumentParser(description="Clean a CSV and write a verified report.")
    parser.add_argument("csv", type=Path, help="path to the CSV file")
    parser.add_argument("--metric", help="column to report on (chosen automatically if not given)")
    parser.add_argument("--out", type=Path, help="save the report as Markdown here")
    parser.add_argument("--clean-csv", type=Path, help="save the cleaned data here")
    parser.add_argument("--no-ai", action="store_true", help="use the template summary only")
    args = parser.parse_args()

    if not args.csv.exists():
        print(f"File not found: {args.csv}", file=sys.stderr)
        return 1

    report = analyse(pd.read_csv(args.csv), metric=args.metric, use_ai=not args.no_ai)
    markdown = report.to_markdown()

    if args.out:
        args.out.write_text(markdown, encoding="utf-8")
        print(f"Report saved to {args.out}")
    else:
        print(markdown)
    if args.clean_csv:
        report.cleaning.data.to_csv(args.clean_csv, index=False)
        print(f"Cleaned data saved to {args.clean_csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
