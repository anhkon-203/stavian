"""
Test EvidenceBundle schema cơ bản.
Chạy: python backend/test_evidence_schema.py
"""
import sys
import os

# Đảm bảo import được app modules
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.models.evidence import empty_bundle, EvidenceBundle


def test_empty_bundle_has_required_keys():
    bundle = empty_bundle()
    assert "steps" in bundle
    assert "summary_vi" in bundle
    assert "summary_en" in bundle
    assert "data_freshness" in bundle
    assert isinstance(bundle["steps"], list)
    print("[OK] empty_bundle has required keys")


def test_empty_bundle_backward_compat():
    """Bundle rỗng phải trả dict hợp lệ, FE cũ không crash."""
    bundle = empty_bundle()
    assert bundle.get("steps") == []
    assert bundle.get("data_gaps") is None  # optional, None OK
    print("[OK] empty_bundle backward compatible")


if __name__ == "__main__":
    test_empty_bundle_has_required_keys()
    test_empty_bundle_backward_compat()
    print("\nAll EvidenceBundle schema tests passed.")
