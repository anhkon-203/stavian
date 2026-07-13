"""
test_freight_api.py
-----------------
Integration test cho Freight route API và service. Chạy bằng python trực tiếp.
Yêu cầu: đã chạy `python scripts/seed_freight_routes.py` trước đó ít nhất 1 lần.
"""
import os
import sys
from datetime import date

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
from app.core.database import SessionLocal
from app.services.freight_route_service import sync_today_freight_rates
from app.models.freight_schema import FreightRateSnapshot, FreightRoute
from fastapi.testclient import TestClient

client = TestClient(app)


def test_freight_service_and_api():
    print("=== STARTING FREIGHT ROUTE SERVICE & API TESTS ===")

    db = SessionLocal()
    try:
        # 1. Test service sync_today_freight_rates
        print("\n1. Testing sync_today_freight_rates service...")
        
        # Lấy số snapshot trước khi test
        initial_snapshots = db.query(FreightRateSnapshot).count()
        
        # Chạy sync với chỉ số giả định
        test_bdry_value = 10.0
        result = sync_today_freight_rates(db, test_bdry_value)
        assert result["status"] == "success"
        
        # Check số snapshot sau khi sync
        post_snapshots = db.query(FreightRateSnapshot).count()
        # Chắc chắn đã thêm mới vì vừa seed route
        active_routes_count = db.query(FreightRoute).filter(FreightRoute.is_active == True).count()
        assert active_routes_count > 0
        
        # Check idempotent: chạy lại cùng ngày, giá trị phải được cập nhật, không được duplicate
        result_retry = sync_today_freight_rates(db, test_bdry_value + 2.0)
        assert result_retry["status"] == "success"
        assert result_retry["updated_count"] == active_routes_count
        assert result_retry["inserted_count"] == 0
        
        # Đảm bảo số lượng bản ghi không tăng thêm sau lần chạy thứ 2
        final_snapshots = db.query(FreightRateSnapshot).count()
        assert final_snapshots == post_snapshots
        
        # Check giá trị tính toán
        first_route = db.query(FreightRoute).filter(FreightRoute.is_active == True).first()
        snapshot = db.query(FreightRateSnapshot).filter(
            FreightRateSnapshot.route_id == first_route.id,
            FreightRateSnapshot.snapshot_date == date.today()
        ).first()
        
        assert snapshot is not None
        assert snapshot.bdry_index_value == test_bdry_value + 2.0
        assert snapshot.computed_rate_usd_per_feu == round((test_bdry_value + 2.0) * first_route.multiplier, 2)
        
        print("Freight route service sync: OK")

        # 2. Test API GET /api/freight/routes
        print("\n2. Testing GET /api/freight/routes...")
        res = client.get("/api/freight/routes")
        assert res.status_code == 200
        routes = res.json()
        assert isinstance(routes, list)
        assert len(routes) >= 10
        print(f"Routes: OK ({len(routes)} returned)")

        # Test filter
        print("\n3. Testing GET /api/freight/routes with filters...")
        res_filtered = client.get("/api/freight/routes", params={"origin_warehouse_code": "HCM01", "destination_country": "Thailand"})
        assert res_filtered.status_code == 200
        filtered_routes = res_filtered.json()
        assert len(filtered_routes) == 1
        assert filtered_routes[0]["multiplier"] == 0.25
        print("Routes filtered: OK")

        # 3. Test API GET /api/freight/rates (latest)
        print("\n4. Testing GET /api/freight/rates (latest)...")
        res_rates = client.get("/api/freight/rates")
        assert res_rates.status_code == 200
        rates = res_rates.json()
        assert isinstance(rates, list)
        # Sẽ trả về ít nhất các snapshot vừa tạo
        assert len(rates) > 0
        print(f"Rates (latest): OK ({len(rates)} returned)")

        # Test filter
        print("\n5. Testing GET /api/freight/rates with filters...")
        res_rates_filtered = client.get(
            "/api/freight/rates", 
            params={"origin_warehouse_code": "HCM01", "destination_country": "Thailand"}
        )
        assert res_rates_filtered.status_code == 200
        filtered_rates = res_rates_filtered.json()
        assert len(filtered_rates) >= 1
        print("Rates filtered: OK")

        # Test with date range
        today_str = date.today().strftime("%Y-%m-%d")
        print(f"\n6. Testing GET /api/freight/rates with date range ({today_str} to {today_str})...")
        res_range = client.get(
            "/api/freight/rates",
            params={
                "origin_warehouse_code": "HCM01",
                "destination_country": "Thailand",
                "start_date": today_str,
                "end_date": today_str
            }
        )
        assert res_range.status_code == 200
        range_rates = res_range.json()
        assert len(range_rates) == 1
        print("Rates date range: OK")

        # Test invalid date format
        print("\n7. Testing GET /api/freight/rates with invalid date format...")
        res_invalid = client.get(
            "/api/freight/rates",
            params={
                "start_date": "invalid-date"
            }
        )
        assert res_invalid.status_code == 400
        print("Rates invalid date handled: OK")

    finally:
        db.close()

    print("\n=== ALL FREIGHT ROUTE SERVICE & API TESTS PASSED SUCCESSFULLY ===")


if __name__ == "__main__":
    test_freight_service_and_api()
