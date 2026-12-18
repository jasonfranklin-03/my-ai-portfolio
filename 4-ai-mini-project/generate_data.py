"""Create data/customer_purchases.csv with synthetic customers."""
import csv
import os
import random
from datetime import date, timedelta

random.seed(42)  # same file on every run
REFERENCE_DATE = date(2026, 11, 30)
CATEGORIES = ["Grocery", "Electronics", "Fashion", "Home", "Beauty", "Sports", "Books"]

# name: (rows, days since purchase, orders, spend per order in INR)
PROFILES = {
    "champion": (55, (0, 80), (8, 24), (3500, 7000)),
    "loyal": (85, (0, 90), (2, 10), (600, 2200)),
    "at_risk": (65, (91, 300), (6, 18), (1500, 5000)),
    "lost": (48, (200, 500), (1, 4), (300, 1100)),
}
ZERO_ORDER_ROWS = 7

rows = []
for count, days, orders, per_order in PROFILES.values():
    for _ in range(count):
        n = random.randint(*orders)
        rows.append([
            random.choice(["Tier 1", "Tier 2", "Tier 3"]),
            (REFERENCE_DATE - timedelta(days=random.randint(*days))).isoformat(),
            n,
            n * random.randint(*per_order),
            random.choice(CATEGORIES),
        ])
# customers who did not buy in 12 months
for _ in range(ZERO_ORDER_ROWS):
    rows.append([random.choice(["Tier 1", "Tier 2", "Tier 3"]), "", 0, 0,
                 random.choice(CATEGORIES)])
random.shuffle(rows)

folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
os.makedirs(folder, exist_ok=True)
with open(os.path.join(folder, "customer_purchases.csv"), "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow(["customer_id", "city_tier", "last_purchase_date",
                     "orders_12m", "spend_12m", "top_category"])
    for i, row in enumerate(rows, start=1):
        writer.writerow([f"CUST{i:04d}"] + row)
print(f"Wrote {len(rows)} rows")
