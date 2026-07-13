"""
test_sap_api.py
-----------------
Integration test cho SAP mock connector API. Chay bang python truc tiep
(khong dung pytest — codebase hien tai khong co dependency pytest).
Yeu cau: da chay `python scripts/seed_sap_mock_data.py` truoc do it nhat 1 lan.
"""
import os
import sys

try:
    with open(".env", "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                os.environ[key.strip()] = val.strip()
except Exception:
    pass

import torch  # Must be imported before statsmodels/numpy to prevent c10.dll WinError 1114

backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.append(backend_dir)

from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_sap_endpoints():
    print("=== STARTING SAP MOCK CONNECTOR API TESTS ===")

    # 1. Warehouses
    print("\n1. Testing GET /api/sap/warehouses...")
    res = client.get("/api/sap/warehouses")
    assert res.status_code == 200
    warehouses = res.json()
    assert isinstance(warehouses, list) and len(warehouses) >= 2
    assert all(w["country"] == "Vietnam" for w in warehouses)
    print(f"Warehouses: OK ({len(warehouses)} returned)")

    # 2. Skus
    print("\n2. Testing GET /api/sap/skus?commodity=pp...")
    res = client.get("/api/sap/skus", params={"commodity": "pp"})
    assert res.status_code == 200
    skus = res.json()
    assert isinstance(skus, list) and len(skus) >= 1
    assert all(s["commodity"] == "pp" for s in skus)
    print(f"Skus (pp): OK ({len(skus)} returned)")

    # 3. Inventory (unfiltered)
    print("\n3. Testing GET /api/sap/inventory...")
    res = client.get("/api/sap/inventory")
    assert res.status_code == 200
    inventory = res.json()
    assert isinstance(inventory, list) and len(inventory) >= 1
    first_lot = inventory[0]
    assert "fob_cost_usd_per_ton" in first_lot
    assert "warehouse_code" in first_lot
    print(f"Inventory: OK ({len(inventory)} lots returned)")

    # 4. Inventory filtered by a known sku_code from step 3
    sku_code = first_lot["sku_code"]
    print(f"\n4. Testing GET /api/sap/inventory?sku_code={sku_code}...")
    res = client.get("/api/sap/inventory", params={"sku_code": sku_code})
    assert res.status_code == 200
    filtered = res.json()
    assert all(lot["sku_code"] == sku_code for lot in filtered)
    print(f"Inventory filtered: OK ({len(filtered)} lots for {sku_code})")

    # 5. Inventory filtered by a non-existent sku_code -> empty list, not an error
    print("\n5. Testing GET /api/sap/inventory?sku_code=NONEXISTENT...")
    res = client.get("/api/sap/inventory", params={"sku_code": "NONEXISTENT"})
    assert res.status_code == 200
    assert res.json() == []
    print("Inventory unknown sku_code: OK (empty list, no 500)")

    # 6. Contracts
    print("\n6. Testing GET /api/sap/contracts...")
    res = client.get("/api/sap/contracts")
    assert res.status_code == 200
    contracts = res.json()
    assert isinstance(contracts, list) and len(contracts) >= 1
    assert "contract_price_usd_per_ton" in contracts[0]
    print(f"Contracts: OK ({len(contracts)} returned)")

    # 7. Sales orders filtered by market_country
    print("\n7. Testing GET /api/sap/sales-orders?market_country=Philippines...")
    res = client.get("/api/sap/sales-orders", params={"market_country": "Philippines"})
    assert res.status_code == 200
    orders = res.json()
    assert isinstance(orders, list)
    assert all(o["market_country"] == "Philippines" for o in orders)
    print(f"Sales orders (Philippines): OK ({len(orders)} returned)")

    # 8. Customer bids
    print("\n8. Testing GET /api/sap/bids...")
    res = client.get("/api/sap/bids")
    assert res.status_code == 200
    bids = res.json()
    assert isinstance(bids, list) and len(bids) >= 1
    assert bids[0]["status"] == "open"
    print(f"Customer bids: OK ({len(bids)} returned)")

    # 9. Financing cost (placeholder fields must be present but null)
    print("\n9. Testing GET /api/sap/financing-cost...")
    res = client.get("/api/sap/financing-cost")
    assert res.status_code == 200
    financing = res.json()
    assert isinstance(financing, list) and len(financing) >= 1
    assert financing[0]["financing_rate_pct"] is None
    assert financing[0]["financing_days"] is None
    print(f"Financing cost: OK ({len(financing)} returned, placeholder fields null as expected)")

    print("\n=== ALL SAP MOCK CONNECTOR API TESTS PASSED SUCCESSFULLY ===")


if __name__ == "__main__":
    test_sap_endpoints()
