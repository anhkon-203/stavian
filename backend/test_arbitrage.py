import os
import sys
import time

import sys
sys.stdout.reconfigure(encoding='utf-8')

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
from fastapi.testclient import TestClient

client = TestClient(app)

def test_arbitrage_api():
    print("=== STARTING ARBITRAGE INTEGRATION TEST ===")
    
    print("\n1. Testing GET /api/arbitrage/recommendations...")
    res = client.get("/api/arbitrage/recommendations")
    assert res.status_code == 200, f"API failed with status {res.status_code}"
    
    recs = res.json()
    assert isinstance(recs, list)
    print(f"Success! Received {len(recs)} arbitrage recommendations.")
    
    if len(recs) > 0:
        first = recs[0]
        print(f"\nTop Arbitrage Opportunity:")
        print(f" - Commodity: {first['commodity'].upper()}")
        print(f" - Source: {first['source_name']} (${first['source_price']} USD/T)")
        print(f" - Destination: {first['destination_country']} (${first['target_price']} USD/T)")
        print(f" - Net Margin: {first['net_margin']} USD/T")
        print(f" - Action: {first['action_text']}")
        
        # Verify required keys
        required_keys = [
            "commodity", "source_type", "source_name", "source_price", "destination_country",
            "target_price", "transit_warehouse", "ddp", "net_margin", "status", "action_text",
            "rationale"
        ]
        for key in required_keys:
            assert key in first, f"Missing key '{key}' in response"
            
    print("\n2. Testing GET /api/arbitrage/recommendations for PP only...")
    res_pp = client.get("/api/arbitrage/recommendations", params={"commodity": "pp"})
    assert res_pp.status_code == 200
    recs_pp = res_pp.json()
    for rec in recs_pp:
        assert rec["commodity"] == "pp"
    print("Filter by commodity works: OK")

    print("\n3. Testing GET /api/arbitrage/recommendations with invalid commodity...")
    res_invalid = client.get("/api/arbitrage/recommendations", params={"commodity": "invalid"})
    assert res_invalid.status_code == 400
    print("Invalid commodity handled: OK (400)")

    print("\n3. Testing GET /api/arbitrage/recommendations with source_type=spot...")
    res_spot = client.get("/api/arbitrage/recommendations", params={"source_type": "spot"})
    assert res_spot.status_code == 200
    recs_spot = res_spot.json()
    for rec in recs_spot:
        assert rec["source_type"] == "spot"
    print("Filter by source_type works: OK")

    print("\n4. Testing GET /api/arbitrage/recommendations with commodity=pp and source_type=contract...")
    res_combo = client.get("/api/arbitrage/recommendations", params={"commodity": "pp", "source_type": "contract"})
    assert res_combo.status_code == 200
    recs_combo = res_combo.json()
    for rec in recs_combo:
        assert rec["commodity"] == "pp"
        assert rec["source_type"] == "contract"
    print("Combined filter works: OK")

    print("\n=== ALL ARBITRAGE INTEGRATION TESTS PASSED ===")

if __name__ == "__main__":
    test_arbitrage_api()
