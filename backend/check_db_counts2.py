import sqlite3
from pathlib import Path

db_path = Path("stavian.db").resolve()
print("DB path:", db_path)
if not db_path.exists():
    print("DB file missing")
    raise SystemExit(0)

con = sqlite3.connect(db_path)
cur = con.cursor()
tables = [
    "sap_warehouses",
    "sap_skus",
    "sap_inventory_lots",
    "sap_sales_orders",
    "sap_customer_bids",
    "freight_routes",
    "freight_rate_snapshots",
    "tariffs",
]
for t in tables:
    try:
        cur.execute(f"SELECT count(*) FROM {t}")
        print(t + ":", cur.fetchone()[0])
    except Exception as e:
        print(t + " ERROR:", e)
con.close()
