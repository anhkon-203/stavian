"""
E2E smoke test: goi 3 endpoint, verify response co evidence bundle.

Usage: python backend/scripts/check_evidence.py
Yeu cau: backend dang chay o http://localhost:8000.
"""
import sys
import os

try:
    import requests
except ImportError:
    print("ERROR: requests chua cai. Chay: pip install requests")
    sys.exit(1)

BASE = "http://localhost:8000/api"


def check_inventory():
    r = requests.get(f"{BASE}/inventory/recommendations?safety_stock_threshold=200", timeout=10)
    r.raise_for_status()
    data = r.json()
    assert len(data) > 0, "Empty inventory response"
    for rec in data:
        ev = rec["timing"].get("evidence")
        assert ev is not None, f"SKU {rec['sku_code']} missing evidence"
        assert len(ev["steps"]) >= 4, f"SKU {rec['sku_code']} only {len(ev['steps'])} steps"
    print(f"[OK] /inventory/recommendations: {len(data)} recs, all have >= 4 steps")


def check_hot_market():
    r = requests.get(f"{BASE}/hot-market/ranking?commodity=pp", timeout=10)
    r.raise_for_status()
    data = r.json()
    rankings = data.get("ranking", [])
    assert len(rankings) > 0, "Empty hot market response"
    for item in rankings:
        b = item.get("evidence_bundle")
        assert b is not None, f"{item['destination_country']} missing bundle"
        assert len(b["steps"]) == 5, f"{item['destination_country']} has {len(b['steps'])} steps"
    print(f"[OK] /hot-market/ranking: {len(rankings)} rankings, all have 5 steps")


def check_chat_no_required_evidence():
    """Phase 4 chua build bundle cho chat. Phase nay chi verify endpoint khong 500."""
    r = requests.post(
        f"{BASE}/chat",
        json={"message": "test", "commodity": "pp"},
        timeout=10,
    )
    assert r.status_code in (200, 422), f"Chat endpoint unexpected status: {r.status_code}"
    print(f"[OK] /chat: status {r.status_code} (Phase 4 evidence optional)")


if __name__ == "__main__":
    try:
        check_inventory()
        check_hot_market()
        check_chat_no_required_evidence()
        print("\nAll E2E evidence checks passed.")
    except Exception as e:
        print(f"\nFAIL: {e}")
        sys.exit(1)
