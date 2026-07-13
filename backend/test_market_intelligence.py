"""
test_market_intelligence.py
----------------------------
Integration test suite cho cả 3 Sub-project (3, 4, 5):
- DDP / Landed Cost Engine
- Hot Market Scoring
- Inventory Recommendation

Chạy trực tiếp bằng python:
python test_market_intelligence.py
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

import torch  # Prevent c10.dll loading issue on Windows

backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.append(backend_dir)

from app.main import app
from app.core.database import SessionLocal
from app.models.sap_schema import InventoryLot, Sku
from fastapi.testclient import TestClient

client = TestClient(app)


def test_market_intelligence_suite():
    print("=== STARTING MARKET INTELLIGENCE INTEGRATION TEST SUITE ===")
    
    db = SessionLocal()
    try:
        # Lấy một lot active trong DB để test calculate DDP
        lot = db.query(InventoryLot).filter(InventoryLot.status == "active").first()
        assert lot is not None, "Yêu cầu có ít nhất 1 active inventory lot trong DB. Hãy chạy seed trước."
        
        # 1. Test DDP Engine calculate API
        print(f"\n1. Testing GET /api/ddp/calculate for Lot {lot.lot_number} to Philippines...")
        res = client.get(
            "/api/ddp/calculate",
            params={"lot_number": lot.lot_number, "destination_country": "Philippines"}
        )
        assert res.status_code == 200
        data = res.json()
        assert data["lot_number"] == lot.lot_number
        assert data["destination_country"] == "Philippines"
        assert "total_ddp_usd_per_ton" in data
        assert data["fob_cost_usd_per_ton"] == lot.fob_cost_usd_per_ton
        assert "tariff_cost_usd_per_ton" in data
        print("DDP Calculate: OK")

        # Test calculate with non-existent lot
        print("\n2. Testing GET /api/ddp/calculate with non-existent lot...")
        res_fail = client.get(
            "/api/ddp/calculate",
            params={"lot_number": "NON-EXISTENT", "destination_country": "Philippines"}
        )
        assert res_fail.status_code == 404
        print("DDP Calculate invalid lot handled: OK (404)")

        # 2. Test DDP recommendations
        print("\n3. Testing GET /api/ddp/recommendations...")
        res_recs = client.get("/api/ddp/recommendations")
        assert res_recs.status_code == 200
        recs = res_recs.json()
        assert isinstance(recs, list)
        assert len(recs) > 0
        
        first_rec = recs[0]
        assert "lot_number" in first_rec
        assert "recommendations" in first_rec
        assert len(first_rec["recommendations"]) == 5 # 5 countries
        assert first_rec["recommendations"][0]["rank"] == 1
        print(f"DDP Recommendations: OK ({len(recs)} lots recommended)")

        # 3. Test Hot Market ranking
        print("\n4. Testing GET /api/hot-market/ranking for PP...")
        res_hm = client.get("/api/hot-market/ranking", params={"commodity": "pp"})
        assert res_hm.status_code == 200
        hm = res_hm.json()
        assert hm["commodity"] == "pp"
        assert "ranking" in hm
        assert len(hm["ranking"]) == 5
        assert hm["ranking"][0]["rank"] == 1
        assert "composite_score" in hm["ranking"][0]
        assert "breakdown" in hm["ranking"][0]
        print("Hot Market PP Ranking: OK")

        # Test Hot Market weight validation
        print("\n5. Testing GET /api/hot-market/ranking with invalid weights sum...")
        res_hm_fail = client.get(
            "/api/hot-market/ranking",
            params={"commodity": "pp", "w_margin": 0.5, "w_volatility": 0.5} # Sum > 1.0 (w_demand, w_producer_cost, w_spread default to 0.2, 0.15, 0.2)
        )
        assert res_hm_fail.status_code == 400
        print("Hot Market invalid weights handled: OK (400)")

        # 4. Test Inventory Recommendations
        print("\n6. Testing GET /api/inventory/recommendations...")
        res_inv = client.get("/api/inventory/recommendations")
        assert res_inv.status_code == 200
        inv = res_inv.json()
        assert isinstance(inv, list)
        assert len(inv) > 0
        
        first_inv = inv[0]
        assert "warehouse_code" in first_inv
        assert "current_stock" in first_inv
        assert "safety_stock" in first_inv
        assert "status" in first_inv
        assert "recommendation" in first_inv
        assert "action" in first_inv["recommendation"]
        print(f"Inventory Recommendations: OK ({len(inv)} items report)")

    finally:
        db.close()

    print("\n=== ALL MARKET INTELLIGENCE INTEGRATION TESTS PASSED SUCCESSFULLY ===")


if __name__ == "__main__":
    test_market_intelligence_suite()
