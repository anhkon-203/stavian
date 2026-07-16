"""
Test Hot Market response co evidence_bundle voi 5 steps (moi component 1 step).
Chay: python backend/test_hot_market_evidence.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.models.schema import init_db
from app.services.hot_market_service import calculate_hot_market_ranking


def test_hot_market_has_evidence_bundle():
    db = init_db("sqlite:///:memory:")
    result = calculate_hot_market_ranking(db, "pp")
    rankings = result.get("ranking", [])
    assert len(rankings) > 0, "Need seed data"

    for item in rankings:
        bundle = item.get("evidence_bundle")
        assert bundle is not None, f"Country {item['destination_country']} missing evidence_bundle"
        steps = bundle.get("steps", [])
        assert len(steps) == 5, (
            f"Country {item['destination_country']} has {len(steps)} steps; need 5"
        )
        for s in steps:
            assert "formula" in s
            assert "inputs" in s
            assert "result" in s
    print(f"[OK] All {len(rankings)} rankings have evidence_bundle with 5 steps")


def test_hot_market_summary_has_numbers():
    db = init_db("sqlite:///:memory:")
    result = calculate_hot_market_ranking(db, "pp")
    import re
    for item in result["ranking"]:
        b = item["evidence_bundle"]
        assert re.search(r"\d", b["summary_vi"]), "summary_vi lacks numbers"
    print("[OK] All summaries contain numbers")


if __name__ == "__main__":
    test_hot_market_has_evidence_bundle()
    test_hot_market_summary_has_numbers()
    print("\nAll hot market evidence tests passed.")
