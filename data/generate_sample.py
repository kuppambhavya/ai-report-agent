"""Create data/messy_sales.csv: realistic sales data with deliberate problems.

Problems included (the same kinds I saw in real reporting work):
  - dates in three different formats
  - prices written as text with £ signs and commas
  - region names with random capitalisation and extra spaces
  - duplicate rows, blank cells, a negative quantity, an extreme outlier

Run:  python data/generate_sample.py
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(42)  # same "random" data every run, so results are repeatable

REGIONS = ["Edinburgh", "Glasgow", "Aberdeen", "Dundee", "Inverness"]
PRODUCTS = {"Laptop Stand": 34.99, "USB-C Hub": 24.50, "Webcam": 59.00, "Desk Lamp": 19.99}
DATE_FORMATS = ["%d/%m/%Y", "%Y-%m-%d", "%d %b %Y"]


def messy_region(name: str) -> str:
    style = random.random()
    if style < 0.15:
        return name.upper()
    if style < 0.30:
        return name.lower()
    if style < 0.40:
        return f"  {name} "
    return name


def main() -> None:
    rows = []
    start = date(2026, 1, 1)
    for order_id in range(1001, 1301):
        day = start + timedelta(days=random.randint(0, 180))
        product = random.choice(list(PRODUCTS))
        quantity = random.randint(1, 12)
        price = PRODUCTS[product]
        rows.append(
            {
                "Order ID": order_id,
                "Order Date": day.strftime(random.choice(DATE_FORMATS)),
                "Region": messy_region(random.choice(REGIONS)),
                "Product": product,
                "Quantity": quantity,
                "Unit Price": f"£{price:,.2f}",
                "Revenue": f"£{price * quantity:,.2f}",
            }
        )

    rows[17]["Quantity"] = -4                    # data-entry error
    rows[17]["Revenue"] = f"£{-4 * 24.50:,.2f}"
    rows[120]["Revenue"] = "£48,500.00"          # extra zeros typed by mistake
    rows[64]["Region"] = ""                      # missing value
    rows[200]["Unit Price"] = ""                 # missing value
    rows += [dict(rows[5]), dict(rows[90]), dict(rows[91])]  # duplicates
    random.shuffle(rows)

    out = Path(__file__).parent / "messy_sales.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main()
