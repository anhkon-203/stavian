"""
Test Inventory response co evidence bundle voi >= 4 steps.
Chay: python backend/test_inventory_evidence.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.models.schema import init_db
from app.services.inventory_recommendation_service import get_inventory_recommendations


def test_inventory_has_evidence_bundle():
    db = init_db("sqlite:///:memory:")
    recs = get_inventory_recommendations(db, safety_stock_threshold=200.0)
    assert len(recs) > 0, "Need seed data"

    for rec in recs:
        timing = rec.get("timing", {})
        evidence = timing.get("evidence")
        assert evidence is not None, f"SKU {rec['sku_code']} missing evidence"
        steps = evidence.get("steps", [])
        assert len(steps) >= 4, (
            f"SKU {rec['sku_code']} only {len(steps)} steps; need >= 4"
        )
        assert "formula" in steps[0], "Step missing formula"
        assert "inputs" in steps[0], "Step missing inputs"
    print(f"[OK] All {len(recs)} recs have evidence bundle with >= 4 steps")


def test_inventory_summary_has_numbers():
    db = init_db("sqlite:///:memory:")
    recs = get_inventory_recommendations(db)
    for rec in recs:
        ev = rec["timing"]["evidence"]
        assert "summary_vi" in ev
        assert "summary_en" in ev
        import re
        assert re.search(r"\d", ev["summary_vi"]), f"summary_vi lacks numbers"
    print("[OK] Evidence summary contains numbers")


if __name__ == "__main__":
    test_inventory_has_evidence_bundle()
    test_inventory_summary_has_numbers()
    print("\nAll inventory evidence tests passed.")
