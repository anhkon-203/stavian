import os
import sys

# Load .env manually to populate environment variables early for HuggingFace Hub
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
import io

# Reconfigure stdout to support Vietnamese output in Windows console
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Add backend directory to path
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.append(backend_dir)

from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)

def test_api_endpoints():
    print("=== STARTING BACKEND INTEGRATION TESTS ===")
    
    # 1. Test Welcome endpoint
    print("\n1. Testing Welcome Endpoint...")
    res = client.get("/")
    assert res.status_code == 200
    assert "Welcome to Stavian Price Predictor API" in res.json()["message"]
    print("Welcome Endpoint: OK")

    # 2. Test Get Prices
    print("\n2. Testing Price Data Endpoint...")
    res = client.get("/api/data/prices?commodity=pp&start_date=2026-01-01")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    assert len(data) > 0
    assert "price_pp" in data[0]
    print(f"Price Data Endpoint: OK (Returned {len(data)} records)")

    # 3. Test Forecast Predict
    print("\n3. Testing Forecast Predict Endpoint...")
    res = client.get("/api/forecast/predict?commodity=pp")
    assert res.status_code == 200
    forecast_data = res.json()
    assert forecast_data["commodity"] == "pp"
    assert "historical" in forecast_data
    assert "forecast" in forecast_data
    assert "base" in forecast_data["forecast"]
    assert "bull" in forecast_data["forecast"]
    assert "bear" in forecast_data["forecast"]
    assert len(forecast_data["forecast"]["base"]["forecast"]) == 30
    print("Forecast Predict Endpoint: OK")

    # 4. Test Scenario Simulation
    print("\n4. Testing Scenario Simulation Endpoint...")
    payload = {
        "commodity": "pp",
        "brent_change_pct": 15.0,
        "freight_change_pct": -5.0,
        "sentiment_shock": 0.1,
        "steps": 30
    }
    res = client.post("/api/forecast/simulate", json=payload)
    assert res.status_code == 200
    sim_data = res.json()
    assert sim_data["commodity"] == "pp"
    assert sim_data["brent_change_pct"] == 15.0
    assert len(sim_data["forecast"]) == 30
    print("Scenario Simulation Endpoint: OK")

    # 5. Test Get Market Events
    print("\n5. Testing Document Events Endpoint...")
    res = client.get("/api/document/events")
    assert res.status_code == 200
    events = res.json()
    assert isinstance(events, list)
    print(f"Document Events Endpoint: OK (Returned {len(events)} events)")

    # 6. Test Chat Assistant (RAG)
    print("\n6. Testing RAG Chatbot Endpoint...")
    chat_payload = {
        "message": "Giá dầu Brent tăng ảnh hưởng thế nào đến hạt nhựa PP?",
        "history": []
    }
    res = client.post("/api/chat", json=chat_payload)
    assert res.status_code == 200
    chat_res = res.json()
    assert "reply" in chat_res
    assert "source" in chat_res
    print(f"RAG Chatbot Endpoint: OK (Source: {chat_res['source']})")
    print("Assistant reply preview:\n", chat_res["reply"][:150], "...")

    print("\n=== ALL BACKEND INTEGRATION TESTS PASSED SUCCESSFULLY ===")

if __name__ == "__main__":
    test_api_endpoints()
