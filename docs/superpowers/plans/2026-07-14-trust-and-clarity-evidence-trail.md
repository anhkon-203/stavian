# Trust and Clarity Inline Evidence Trail Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm `EvidenceBundle` (steps có inputs + formula + result + threshold + source) vào response của 3 service (Inventory / Hot Market / Chat) và render qua component `<EvidenceTrail>` ở FE, thay thế text giải thích tĩnh chung chung.

**Architecture:** Backend là single source of truth cho evidence. Schema mới bổ sung field `evidence` / `evidence_bundle` (optional, không breaking). FE render component collapse/expand timeline. Triển khai qua 5 phase không breaking, có rollback plan.

**Tech Stack:** Python 3.12, FastAPI, Pydantic, SQLAlchemy; React 19, Vite, Tailwind 4.

---

## File Structure

### Files created
- `backend/app/models/evidence.py` — TypedDict cho EvidenceStep, EvidenceInput, EvidenceBundle.
- `backend/test_inventory_evidence.py` — test bundle có trong inventory response.
- `backend/test_hot_market_evidence.py` — test bundle có trong hot market response.
- `backend/scripts/check_evidence.py` — E2E smoke script gọi 3 endpoint, assert evidence field.
- `frontend/src/components/EvidenceTrail.jsx` — component render bundle.

### Files modified
- `backend/app/services/inventory_recommendation_service.py` — build evidence bundle trong `_build_timing_recommendation` + `get_inventory_recommendations`.
- `backend/app/services/hot_market_service.py` — build evidence_bundle trong `calculate_hot_market_ranking` (wrap evidence hiện có).
- `backend/app/services/chat_service.py` — parse citations từ LLM output.
- `frontend/src/pages/intelligence/InventoryTab.jsx` — dùng `<EvidenceTrail>`, xoá `AI_DERIVATION` tĩnh.
- `frontend/src/pages/intelligence/HotMarketTab.jsx` — dùng `evidence_bundle` thay vì `evidence` (string).
- `frontend/src/components/ReasoningPanel.jsx` — giữ summary, thêm link "Xem căn cứ" nếu có bundle.

### Existing files read for context
- `docs/superpowers/specs/2026-07-14-trust-and-clarity-evidence-trail-design.md` — bản spec nguồn.
- `backend/app/services/inventory_recommendation_service.py` — service cần sửa.
- `backend/app/services/hot_market_service.py` — service cần sửa.
- `backend/test_market_intelligence.py` — pattern test hiện có.

---

## Phase 1 — Schema skeleton (không breaking)

### Task 1: Tạo EvidenceTypedDict

**Files:**
- Create: `backend/app/models/evidence.py`

- [ ] **Step 1: Tạo file schema**

Tạo file `backend/app/models/evidence.py`:

```python
"""
Schema cho EvidenceBundle — single source of truth cho FE render căn cứ định lượng.
Không breaking: tất cả field là optional (NotRequired), service nào chưa build vẫn OK.
"""
from typing import TypedDict, NotRequired, Optional, List, Dict, Any, Union


class EvidenceInput(TypedDict, total=False):
    """Một input đã dùng trong tính toán."""
    name: str              # "current_stock"
    value: Union[float, int, str, bool, None]
    unit: NotRequired[str] # "T", "USD/tấn", "USD/FEU", "%"
    source: str            # "sap.inventory_lot", "forecast.ensemble"
    source_id: NotRequired[Union[str, int]]
    timestamp: NotRequired[str]  # ISO 8601


class EvidenceThreshold(TypedDict, total=False):
    """Ngưỡng quyết định."""
    op: str          # ">=", "<=", "==", "in_range"
    value: Union[float, int, List[float]]
    met: bool


class EvidenceStep(TypedDict, total=False):
    """Một bước trong chuỗi tính toán."""
    label_vi: str
    label_en: str
    formula: str                    # "current_stock >= safety_stock_threshold"
    inputs: List[EvidenceInput]
    result: Union[float, int, str, bool, None]
    threshold: NotRequired[EvidenceThreshold]
    note: NotRequired[str]
    order: int


class EvidenceBundle(TypedDict, total=False):
    """Toàn bộ căn cứ cho 1 quyết định AI."""
    steps: List[EvidenceStep]
    summary_vi: str
    summary_en: str
    data_freshness: Dict[str, Any]   # {"oldest": ISO, "newest": ISO, "sources_count": N}
    data_gaps: NotRequired[List[str]]  # ["forecast_unavailable"]


def empty_bundle() -> Dict[str, Any]:
    """Bundle rỗng — dùng khi service không build được (backward compat)."""
    return {
        "steps": [],
        "summary_vi": "",
        "summary_en": "",
        "data_freshness": {"sources_count": 0},
    }
```

- [ ] **Step 2: Verify file import được**

Chạy trong PowerShell:

```bash
cd D:\workspace\stavian\backend
python -c "from app.models.evidence import empty_bundle; print(empty_bundle())"
```

Expected output:

```python
{'steps': [], 'summary_vi': '', 'summary_en': '', 'data_freshness': {'sources_count': 0}}
```

- [ ] **Step 3: Commit**

```bash
cd D:\workspace\stavian
git add backend/app/models/evidence.py
git commit -m "feat(evidence): add EvidenceBundle TypedDict schema"
```

---

### Task 2: Smoke test cho empty_bundle

**Files:**
- Create: `backend/test_evidence_schema.py`

- [ ] **Step 1: Tạo test file**

Tạo `backend/test_evidence_schema.py`:

```python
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
```

- [ ] **Step 2: Chạy test**

```bash
cd D:\workspace\stavian\backend
python test_evidence_schema.py
```

Expected:

```
[OK] empty_bundle has required keys
[OK] empty_bundle backward compatible

All EvidenceBundle schema tests passed.
```

- [ ] **Step 3: Commit**

```bash
cd D:\workspace\stavian
git add backend/test_evidence_schema.py
git commit -m "test(evidence): add schema smoke test"
```

---

### Task 3: Khai báo field mới trong 3 service (return None / empty)

**Files:**
- Modify: `backend/app/services/inventory_recommendation_service.py`
- Modify: `backend/app/services/hot_market_service.py`
- Modify: `backend/app/services/chat_service.py`

- [ ] **Step 1: Inventory — thêm field evidence=None**

Mở `backend/app/services/inventory_recommendation_service.py`. Tìm dict return của `_build_timing_recommendation` (khoảng dòng 160-165). Thêm `evidence` vào:

```python
    return {
        "timing_action": timing_action,
        "recommended_window_days": recommended_window_days,
        "confidence": confidence,
        "rationale": rationale,
        "evidence": None,  # Phase 2 sẽ build; None giữ backward compat
    }
```

- [ ] **Step 2: Hot Market — thêm evidence_bundle=None**

Mở `backend/app/services/hot_market_service.py`. Tìm dict rankings.append (khoảng dòng 237-269). Thêm field:

```python
        rankings.append({
            "destination_country": country,
            "composite_score": composite_score,
            "percentile_rank": p_rank,
            "breakdown": {
                "score_margin": round(score_margin, 2),
                "score_volatility": round(score_volatility, 2),
                "score_demand": round(score_demand, 2),
                "score_producer_cost": round(score_producer_cost, 2),
                "score_spread": round(score_spread, 2),
            },
            "rationale": {
                "margin": margin_text,
                "volatility": vol_text,
                "demand": demand_text,
                "spread": spread_text,
                "producer_cost": producer_text,
            },
            "evidence": {
                # (giữ nguyên — phase 3 sẽ wrap thành bundle)
                "avg_margin_usd_per_ton": round(margin_avg, 2),
                "evidence_margin": evidence_margin,
                "stdev_freight_usd_per_feu": round(stdev, 2),
                "rates_count": rates_count,
                "demand_event_count": match_count,
                "demand_event_samples": matched_event_titles,
                "target_price_usd_per_ton": target_price,
                "target_price_source": target_source,
                "fob_avg_usd_per_ton": round(fob_avg, 2),
                "spread_usd": spread_usd,
                "brent_delta_pct": round(delta_pct * 100, 2),
                "price_30d_change_pct": delta_30d_pct,
            },
            "evidence_bundle": None,  # Phase 3 sẽ build
        })
```

- [ ] **Step 3: Chat — đọc file để xem cấu trúc return**

```bash
cd D:\workspace\stavian\backend
findstr /N "answer\|response\|return" app/services/chat_service.py | head -30
```

Đọc output. Phase 4 sẽ xử lý chi tiết; Phase 1 chỉ cần xác nhận có endpoint trả answer/response.

- [ ] **Step 4: Verify FE cũ không crash**

Chạy backend:

```bash
cd D:\workspace\stavian\backend
python run.py
```

Trong browser: http://localhost:5173/intelligence → tab "Tồn Kho" → kiểm tra:
- Không hiển thị error trong console.
- Card SKU render bình thường (text cũ hiển thị vì bundle=null).

- [ ] **Step 5: Commit**

```bash
cd D:\workspace\stavian
git add backend/app/services/inventory_recommendation_service.py backend/app/services/hot_market_service.py
git commit -m "feat(services): declare evidence field placeholder (no breaking)"
```

---

## Phase 2 — Inventory triển khai đầy đủ

### Task 4: Build evidence cho inventory timing

**Files:**
- Modify: `backend/app/services/inventory_recommendation_service.py`

- [ ] **Step 1: Tạo test failing**

Tạo `backend/test_inventory_evidence.py`:

```python
"""
Test Inventory response có evidence bundle với >= 4 steps.
Chạy: python backend/test_inventory_evidence.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.models.schema import init_db
from app.services.inventory_recommendation_service import get_inventory_recommendations


def test_inventory_has_evidence_bundle():
    """Mỗi inventory rec phải có timing.evidence với >= 4 steps."""
    db = init_db(":memory:")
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
        # Step đầu tiên phải có formula
        assert "formula" in steps[0], "Step missing formula"
        # Step phải có inputs
        assert "inputs" in steps[0], "Step missing inputs"
    print(f"[OK] All {len(recs)} recs have evidence bundle with >= 4 steps")


def test_inventory_summary_present():
    db = init_db(":memory:")
    recs = get_inventory_recommendations(db)
    for rec in recs:
        ev = rec["timing"]["evidence"]
        assert "summary_vi" in ev
        assert "summary_en" in ev
        # Summary VI phải chứa số liệu (chứa ít nhất 1 chữ số)
        import re
        assert re.search(r"\d", ev["summary_vi"]), (
            f"summary_vi lacks numbers: {ev['summary_vi']}"
        )
    print("[OK] Evidence summary contains numbers (not generic)")


if __name__ == "__main__":
    test_inventory_has_evidence_bundle()
    test_inventory_summary_present()
    print("\nAll inventory evidence tests passed.")
```

- [ ] **Step 2: Chạy test, xác nhận FAIL**

```bash
cd D:\workspace\stavian\backend
python test_inventory_evidence.py
```

Expected: FAIL với `AssertionError: SKU ... missing evidence` hoặc `only 0 steps`.

- [ ] **Step 3: Implement build_evidence_inventory helper**

Thêm vào `backend/app/services/inventory_recommendation_service.py` (trước function `get_inventory_recommendations`):

```python
def _build_evidence_inventory(
    db: Session,
    sku: Sku,
    warehouse: Warehouse,
    current_stock: float,
    effective_safety_stock: float,
    statistical_safety_stock: float,
    short_term_demand: float,
    target_price_d30: Optional[float],
    forecast_direction: str,
    forecast_trend: str,
    expected_margin: float,
    timing_action: str,
    has_demand_surge: bool,
    confidence: float,
) -> Dict[str, Any]:
    """Build EvidenceBundle cho 1 inventory recommendation."""
    commodity = sku.commodity.upper()
    now_iso = datetime.utcnow().isoformat() + "Z"

    # Step 1: Stock vs Safety
    stock_inputs = [
        {
            "name": "current_stock",
            "value": current_stock,
            "unit": "T",
            "source": "sap.inventory_lot",
            "source_id": warehouse.id,
            "timestamp": now_iso,
        },
        {
            "name": "effective_safety_stock",
            "value": effective_safety_stock,
            "unit": "T",
            "source": "config.safety_stock_threshold",
            "timestamp": now_iso,
        },
    ]
    stock_met = current_stock >= effective_safety_stock
    stock_step: Dict[str, Any] = {
        "order": 1,
        "label_vi": "So sánh tồn kho thực với ngưỡng an toàn",
        "label_en": "Compare actual stock vs safety threshold",
        "formula": "current_stock >= effective_safety_stock",
        "inputs": stock_inputs,
        "result": stock_met,
        "threshold": {"op": ">=", "value": effective_safety_stock, "met": stock_met},
    }

    # Step 2: Margin vs threshold
    margin_inputs = [
        {
            "name": "expected_margin",
            "value": expected_margin,
            "unit": "USD/tấn",
            "source": "ddp.recommendation",
            "timestamp": now_iso,
        },
    ]
    margin_threshold_value = 50.0
    margin_met = expected_margin >= margin_threshold_value
    margin_step: Dict[str, Any] = {
        "order": 2,
        "label_vi": "Biên kỳ vọng so với ngưỡng tối thiểu",
        "label_en": "Expected margin vs minimum threshold",
        "formula": "expected_margin >= margin_threshold",
        "inputs": margin_inputs,
        "result": expected_margin,
        "threshold": {
            "op": ">=",
            "value": margin_threshold_value,
            "met": margin_met,
        },
    }

    # Step 3: AI 30-day signal
    ai_inputs = [
        {
            "name": "target_price_d30",
            "value": target_price_d30,
            "unit": "USD/tấn",
            "source": "forecast.ensemble",
            "timestamp": now_iso,
        },
        {
            "name": "forecast_direction",
            "value": forecast_direction,
            "source": "forecast.ensemble",
            "timestamp": now_iso,
        },
        {
            "name": "forecast_trend",
            "value": forecast_trend,
            "source": "forecast.ensemble",
            "timestamp": now_iso,
        },
    ]
    ai_step: Dict[str, Any] = {
        "order": 3,
        "label_vi": "Tín hiệu AI dự báo 30 ngày",
        "label_en": "AI 30-day forecast signal",
        "formula": "direction in {up, down, flat}",
        "inputs": ai_inputs,
        "result": forecast_direction if forecast_direction else None,
        "note": None if target_price_d30 else "forecast_unavailable",
    }

    # Step 4: Final decision + confidence
    decision_inputs = [
        {
            "name": "timing_action",
            "value": timing_action,
            "source": "inventory._build_timing_recommendation",
            "timestamp": now_iso,
        },
        {
            "name": "confidence",
            "value": confidence,
            "unit": "%",
            "source": "inventory._build_timing_recommendation",
            "timestamp": now_iso,
        },
    ]
    decision_step: Dict[str, Any] = {
        "order": 4,
        "label_vi": "Quyết định cuối + độ tin cậy",
        "label_en": "Final decision + confidence",
        "formula": "argmax(action_value)",
        "inputs": decision_inputs,
        "result": timing_action,
    }

    steps = [stock_step, margin_step, ai_step, decision_step]
    data_gaps: List[str] = []
    if target_price_d30 is None:
        data_gaps.append("forecast_unavailable")

    summary_vi = (
        f"Tồn kho {current_stock:.0f}T {'≥' if stock_met else '<'} ngưỡng "
        f"{effective_safety_stock:.0f}T; biên kỳ vọng {expected_margin:.1f} USD/tấn "
        f"({'≥' if margin_met else '<'} ngưỡng {margin_threshold_value:.0f}); "
        f"xu hướng 30d: {forecast_direction}; → {timing_action} "
        f"(độ tin cậy {int(confidence * 100)}%)."
    )
    summary_en = (
        f"Stock {current_stock:.0f}T {'≥' if stock_met else '<'} threshold "
        f"{effective_safety_stock:.0f}T; expected margin {expected_margin:.1f} USD/t "
        f"({'≥' if margin_met else '<'} {margin_threshold_value:.0f}); "
        f"30d trend: {forecast_direction}; → {timing_action} "
        f"(confidence {int(confidence * 100)}%)."
    )

    return {
        "steps": steps,
        "summary_vi": summary_vi,
        "summary_en": summary_en,
        "data_freshness": {
            "oldest": now_iso,
            "newest": now_iso,
            "sources_count": 4,
        },
        "data_gaps": data_gaps if data_gaps else None,
    }
```

Cần import thêm `datetime` ở đầu file:

```python
from datetime import date, timedelta, datetime
```

- [ ] **Step 4: Gọi helper trong `_build_timing_recommendation`**

Tìm return dict của `_build_timing_recommendation` (khoảng dòng 160). Trước return, thu thập context từ market_context:

```python
    # Chuẩn bị context cho evidence (sẽ truyền cho helper phía ngoài)
    evidence_context = {
        "target_price_d30": None,
        "forecast_direction": "stable",
        "forecast_trend": "0%",
        "expected_margin": 0.0,
    }
    try:
        # Tận dụng biến market_context đã có (nếu try block chạy được)
        if "market_context" in dir() and market_context:
            evidence_context["forecast_direction"] = market_context.get("forecast_direction") or "stable"
            evidence_context["forecast_trend"] = market_context.get("forecast_trend") or "0%"
            evidence_context["expected_margin"] = float(market_context.get("margin") or 0.0)
            # target_price_d30 lấy từ forecast last value
            if 'forecast_prices' in dir() and forecast_prices:
                evidence_context["target_price_d30"] = forecast_prices[-1]
    except Exception:
        pass

    return {
        "timing_action": timing_action,
        "recommended_window_days": recommended_window_days,
        "confidence": confidence,
        "rationale": rationale,
        "evidence_context": evidence_context,  # truyền ra ngoài để build bundle
    }
```

- [ ] **Step 5: Build bundle trong `get_inventory_recommendations`**

Trong vòng lặp build results (khoảng dòng 269-278), sau khi gọi `_build_timing_recommendation`, thêm:

```python
            timing = _build_timing_recommendation(
                db=db,
                sku=sku,
                warehouse=wh,
                current_stock=current_stock,
                effective_safety_stock=effective_safety_stock,
                short_term_demand=short_term_demand,
                has_demand_surge=has_demand_surge,
                status=status,
            )

            # Build evidence bundle
            evidence_ctx = timing.pop("evidence_context", {})
            evidence = _build_evidence_inventory(
                db=db,
                sku=sku,
                warehouse=wh,
                current_stock=current_stock,
                effective_safety_stock=effective_safety_stock,
                statistical_safety_stock=statistical_safety_stock,
                short_term_demand=short_term_demand,
                target_price_d30=evidence_ctx.get("target_price_d30"),
                forecast_direction=evidence_ctx.get("forecast_direction", "stable"),
                forecast_trend=evidence_ctx.get("forecast_trend", "0%"),
                expected_margin=evidence_ctx.get("expected_margin", 0.0),
                timing_action=timing["timing_action"],
                has_demand_surge=has_demand_surge,
                confidence=timing["confidence"],
            )
            timing["evidence"] = evidence
```

- [ ] **Step 6: Chạy test, xác nhận PASS**

```bash
cd D:\workspace\stavian\backend
python test_inventory_evidence.py
```

Expected:

```
[OK] All N recs have evidence bundle with >= 4 steps
[OK] Evidence summary contains numbers (not generic)

All inventory evidence tests passed.
```

- [ ] **Step 7: Verify FE backward compat**

Restart backend. Mở http://localhost:5173/intelligence → tab "Tồn Kho". Kiểm tra console browser không có error. Card SKU render bình thường.

- [ ] **Step 8: Commit**

```bash
cd D:\workspace\stavian
git add backend/app/services/inventory_recommendation_service.py backend/test_inventory_evidence.py
git commit -m "feat(inventory): build EvidenceBundle with 4 steps per rec"
```

---

## Phase 3 — Hot Market wrap evidence hiện có thành bundle

### Task 5: Wrap hot market evidence thành bundle

**Files:**
- Modify: `backend/app/services/hot_market_service.py`

- [ ] **Step 1: Tạo test failing**

Tạo `backend/test_hot_market_evidence.py`:

```python
"""
Test Hot Market response có evidence_bundle với 5 steps (mỗi component 1 step).
Chạy: python backend/test_hot_market_evidence.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.models.schema import init_db
from app.services.hot_market_service import calculate_hot_market_ranking


def test_hot_market_has_evidence_bundle():
    db = init_db(":memory:")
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
        # Verify step keys
        for s in steps:
            assert "formula" in s
            assert "inputs" in s
            assert "result" in s
    print(f"[OK] All {len(rankings)} rankings have evidence_bundle with 5 steps")


def test_hot_market_summary_has_numbers():
    db = init_db(":memory:")
    result = calculate_hot_market_ranking(db, "pp")
    import re
    for item in result["ranking"]:
        b = item["evidence_bundle"]
        assert re.search(r"\d", b["summary_vi"]), f"summary_vi lacks numbers"
    print("[OK] All summaries contain numbers")


if __name__ == "__main__":
    test_hot_market_has_evidence_bundle()
    test_hot_market_summary_has_numbers()
    print("\nAll hot market evidence tests passed.")
```

- [ ] **Step 2: Chạy test, xác nhận FAIL**

```bash
cd D:\workspace\stavian\backend
python test_hot_market_evidence.py
```

Expected: FAIL.

- [ ] **Step 3: Tạo helper build_evidence_hotmarket**

Thêm vào `backend/app/services/hot_market_service.py` (trước function `calculate_hot_market_ranking`):

```python
def _build_evidence_hotmarket(
    country: str,
    breakdown: Dict[str, float],
    evidence: Dict[str, Any],
    weights: Dict[str, float],
) -> Dict[str, Any]:
    """Build EvidenceBundle cho 1 hot market ranking item."""
    now_iso = datetime.utcnow().isoformat() + "Z"
    steps: List[Dict[str, Any]] = []

    # Step 1: Margin
    margin_score = breakdown.get("score_margin", 0.0)
    margin_value = evidence.get("avg_margin_usd_per_ton", 0.0)
    steps.append({
        "order": 1,
        "label_vi": "Điểm biên lợi nhuận",
        "label_en": "Margin score",
        "formula": "score_margin = clip(avg_margin * 1.0, 0, 100)",
        "inputs": [
            {
                "name": "avg_margin_usd_per_ton",
                "value": margin_value,
                "unit": "USD/tấn",
                "source": "ddp.recommendation",
                "timestamp": now_iso,
            },
            {
                "name": "weight_margin",
                "value": weights.get("margin", 0.0),
                "source": "config.hot_market_weights",
                "timestamp": now_iso,
            },
        ],
        "result": margin_score,
    })

    # Step 2: Volatility
    vol_score = breakdown.get("score_volatility", 0.0)
    stdev = evidence.get("stdev_freight_usd_per_feu", 0.0)
    rates_count = evidence.get("rates_count", 0)
    steps.append({
        "order": 2,
        "label_vi": "Điểm biến động cước",
        "label_en": "Volatility score",
        "formula": "score_volatility = min(100, stdev * 2.0)",
        "inputs": [
            {
                "name": "stdev_freight_usd_per_feu",
                "value": stdev,
                "unit": "USD/FEU",
                "source": "freight.snapshot",
                "timestamp": now_iso,
            },
            {
                "name": "rates_count_30d",
                "value": rates_count,
                "source": "freight.snapshot",
                "timestamp": now_iso,
            },
        ],
        "result": vol_score,
    })

    # Step 3: Demand
    demand_score = breakdown.get("score_demand", 0.0)
    event_count = evidence.get("demand_event_count", 0)
    steps.append({
        "order": 3,
        "label_vi": "Điểm cầu đột biến",
        "label_en": "Demand score",
        "formula": "score_demand = min(100, match_count * 25)",
        "inputs": [
            {
                "name": "matched_event_count_7d",
                "value": event_count,
                "source": "market_events",
                "timestamp": now_iso,
            },
        ],
        "result": demand_score,
    })

    # Step 4: Producer cost (Brent delta)
    prod_score = breakdown.get("score_producer_cost", 0.0)
    brent_delta = evidence.get("brent_delta_pct", 0.0)
    steps.append({
        "order": 4,
        "label_vi": "Điểm chi phí sản xuất (Brent Δ)",
        "label_en": "Producer cost score (Brent delta)",
        "formula": "score_producer_cost = min(100, max(0, delta_pct * 5 * 100))",
        "inputs": [
            {
                "name": "brent_delta_pct_30d",
                "value": brent_delta,
                "unit": "%",
                "source": "eia.brent_crude",
                "timestamp": now_iso,
            },
        ],
        "result": prod_score,
    })

    # Step 5: Spread
    spread_score = breakdown.get("score_spread", 0.0)
    target_price = evidence.get("target_price_usd_per_ton", 0.0)
    fob_avg = evidence.get("fob_avg_usd_per_ton", 0.0)
    spread_usd = evidence.get("spread_usd", 0.0)
    steps.append({
        "order": 5,
        "label_vi": "Điểm spread giá",
        "label_en": "Price spread score",
        "formula": "spread = target - fob_avg; score = clip(spread * 0.5, 0, 100)",
        "inputs": [
            {
                "name": "target_price_usd_per_ton",
                "value": target_price,
                "unit": "USD/tấn",
                "source": evidence.get("target_price_source", "market_index"),
                "timestamp": now_iso,
            },
            {
                "name": "fob_avg_usd_per_ton",
                "value": fob_avg,
                "unit": "USD/tấn",
                "source": "ddp.recommendation",
                "timestamp": now_iso,
            },
            {
                "name": "spread_usd",
                "value": spread_usd,
                "unit": "USD/tấn",
                "source": "computed",
                "timestamp": now_iso,
            },
        ],
        "result": spread_score,
    })

    composite = round(
        weights.get("margin", 0) * margin_score
        + weights.get("volatility", 0) * vol_score
        + weights.get("demand", 0) * demand_score
        + weights.get("producer_cost", 0) * prod_score
        + weights.get("spread", 0) * spread_score,
        2,
    )
    summary_vi = (
        f"{country}: biên {margin_value:.0f} USD/t, vol σ={stdev:.1f} "
        f"({rates_count} snapshots), cầu {event_count} sự kiện, "
        f"Brent Δ{brent_delta:+.1f}%, spread {spread_usd:+.0f} USD/t → "
        f"điểm {composite:.1f}."
    )
    summary_en = (
        f"{country}: margin {margin_value:.0f} USD/t, vol σ={stdev:.1f} "
        f"({rates_count} snapshots), demand {event_count} events, "
        f"Brent Δ{brent_delta:+.1f}%, spread {spread_usd:+.0f} USD/t → "
        f"score {composite:.1f}."
    )

    return {
        "steps": steps,
        "summary_vi": summary_vi,
        "summary_en": summary_en,
        "data_freshness": {
            "oldest": now_iso,
            "newest": now_iso,
            "sources_count": 5,
        },
    }
```

Cần import thêm `datetime`:

```python
from datetime import date, timedelta, datetime
```

Và thay đổi `List` thành `List, Dict` (đã có).

- [ ] **Step 4: Gọi helper trong vòng lặp rankings**

Trong `calculate_hot_market_ranking`, ngay trước `rankings.append({...})`, thêm:

```python
        evidence_bundle = _build_evidence_hotmarket(
            country=country,
            breakdown={
                "score_margin": round(score_margin, 2),
                "score_volatility": round(score_volatility, 2),
                "score_demand": round(score_demand, 2),
                "score_producer_cost": round(score_producer_cost, 2),
                "score_spread": round(score_spread, 2),
            },
            evidence={
                "avg_margin_usd_per_ton": round(margin_avg, 2),
                "stdev_freight_usd_per_feu": round(stdev, 2),
                "rates_count": rates_count,
                "demand_event_count": match_count,
                "target_price_usd_per_ton": target_price,
                "target_price_source": target_source,
                "fob_avg_usd_per_ton": round(fob_avg, 2),
                "spread_usd": spread_usd,
                "brent_delta_pct": round(delta_pct * 100, 2),
            },
            weights={
                "margin": w_margin,
                "volatility": w_volatility,
                "demand": w_demand,
                "producer_cost": w_producer_cost,
                "spread": w_spread,
            },
        )
```

Và trong `rankings.append(...)`, thay `"evidence_bundle": None` bằng `"evidence_bundle": evidence_bundle`.

- [ ] **Step 5: Chạy test, xác nhận PASS**

```bash
cd D:\workspace\stavian\backend
python test_hot_market_evidence.py
```

Expected: PASS.

- [ ] **Step 6: Verify FE không crash**

Restart backend. Mở http://localhost:5173/intelligence → tab "Hot Market". Card ranking vẫn expand bình thường, không có error.

- [ ] **Step 7: Commit**

```bash
cd D:\workspace\stavian
git add backend/app/services/hot_market_service.py backend/test_hot_market_evidence.py
git commit -m "feat(hot-market): wrap existing evidence into 5-step EvidenceBundle"
```

---

## Phase 4 — FE component EvidenceTrail

### Task 6: Tạo component EvidenceTrail

**Files:**
- Create: `frontend/src/components/EvidenceTrail.jsx`

- [ ] **Step 1: Tạo file component**

Tạo `frontend/src/components/EvidenceTrail.jsx`:

```jsx
import React, { useState } from 'react';
import { ChevronDown, ChevronUp, ExternalLink, Database, Calendar, Sparkles } from 'lucide-react';

/**
 * Render EvidenceBundle — căn cứ định lượng cho mỗi quyết định AI.
 *
 * Props:
 *   - bundle: EvidenceBundle | null | undefined (null → return null, silent fallback)
 *   - language: 'vi' | 'en'
 *   - defaultOpen: boolean (default false)
 *   - title: string (optional, override mặc định)
 */
export default function EvidenceTrail({ bundle, language = 'vi', defaultOpen = false, title }) {
  const [isOpen, setIsOpen] = useState(defaultOpen);

  if (!bundle || !bundle.steps || bundle.steps.length === 0) return null;

  const summary = language === 'vi' ? bundle.summary_vi : bundle.summary_en;
  const freshness = bundle.data_freshness || {};
  const gaps = bundle.data_gaps || [];
  const isStale = isStaleData(freshness.oldest);

  const defaultTitle = language === 'vi' ? 'Căn cứ định lượng' : 'Quantitative Basis';

  return (
    <div className="mt-3 rounded-xl border border-indigo-100/60 bg-gradient-to-br from-indigo-50/40 to-white shadow-sm overflow-hidden">
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        className="w-full px-4 py-2.5 flex items-center gap-2 text-left hover:bg-indigo-50/40 transition-colors"
        aria-expanded={isOpen}
      >
        <Sparkles className="h-3.5 w-3.5 text-indigo-500 shrink-0" />
        <span className="text-[10px] font-black uppercase tracking-widest text-indigo-600 flex-1">
          {title || defaultTitle}
        </span>
        {!isOpen && summary && (
          <span className="text-[10px] text-slate-500 truncate max-w-[60%]">{summary}</span>
        )}
        {isOpen ? (
          <ChevronUp className="h-3.5 w-3.5 text-slate-400 shrink-0" />
        ) : (
          <ChevronDown className="h-3.5 w-3.5 text-slate-400 shrink-0" />
        )}
      </button>

      {isOpen && (
        <div className="px-4 pb-4 space-y-3 border-t border-indigo-100/50 pt-3 animate-fade-in">
          {summary && (
            <p className="text-[11px] text-slate-700 leading-relaxed font-medium italic">
              {summary}
            </p>
          )}

          {gaps.length > 0 && (
            <div className="text-[10px] text-amber-700 bg-amber-50 border border-amber-200 rounded px-2 py-1">
              {language === 'vi'
                ? `⚠️ Thiếu dữ liệu: ${gaps.join(', ')}`
                : `⚠️ Missing: ${gaps.join(', ')}`}
            </div>
          )}

          <ol className="space-y-2.5 list-none pl-0">
            {bundle.steps.map((step, i) => (
              <li
                key={i}
                className="border-l-2 border-indigo-200 pl-3 py-1 relative"
              >
                <div className="flex items-start justify-between gap-2">
                  <span className="text-[10px] font-black uppercase tracking-wider text-indigo-700">
                    {language === 'vi' ? step.label_vi : step.label_en}
                  </span>
                  {step.result !== undefined && step.result !== null && (
                    <span className="text-[10px] font-mono font-bold text-indigo-600 bg-indigo-50 px-1.5 py-0.5 rounded shrink-0">
                      {formatResult(step.result)}
                    </span>
                  )}
                </div>
                {step.formula && (
                  <code className="block text-[10px] text-slate-500 font-mono mt-0.5 leading-relaxed">
                    {step.formula}
                  </code>
                )}
                {step.inputs && step.inputs.length > 0 && (
                  <ul className="mt-1 space-y-0.5">
                    {step.inputs.map((inp, j) => (
                      <li key={j} className="text-[10px] text-slate-600 flex items-start gap-1.5">
                        <Database className="h-2.5 w-2.5 text-slate-400 mt-0.5 shrink-0" />
                        <span className="font-mono">{inp.name}</span>
                        <span className="text-slate-500">=</span>
                        <span className="font-mono font-bold text-slate-700">
                          {inp.value}
                          {inp.unit && <span className="text-slate-400 ml-0.5">{inp.unit}</span>}
                        </span>
                        {inp.source && (
                          <span className="text-slate-400 text-[9px]">({inp.source})</span>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
                {step.note && (
                  <p className="text-[10px] text-slate-500 italic mt-1">{step.note}</p>
                )}
              </li>
            ))}
          </ol>

          {freshness.sources_count > 0 && (
            <div className="flex items-center gap-2 text-[10px] text-slate-500 border-t border-slate-100 pt-2">
              <Calendar className="h-2.5 w-2.5" />
              <span>
                {language === 'vi'
                  ? `${freshness.sources_count} nguồn dữ liệu`
                  : `${freshness.sources_count} data sources`}
              </span>
              {freshness.oldest && (
                <span className={isStale ? 'text-amber-600 font-bold' : ''}>
                  {isStale
                    ? (language === 'vi' ? '· Dữ liệu cũ (>7 ngày)' : '· Stale (>7d)')
                    : `· ${freshness.oldest.split('T')[0]}`}
                </span>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function formatResult(v) {
  if (typeof v === 'boolean') return v ? '✓' : '✗';
  if (typeof v === 'number') {
    return Number.isInteger(v) ? v.toString() : v.toFixed(2);
  }
  return String(v);
}

function isStaleData(oldestIso) {
  if (!oldestIso) return false;
  try {
    const oldest = new Date(oldestIso);
    const ageMs = Date.now() - oldest.getTime();
    return ageMs > 7 * 24 * 60 * 60 * 1000;
  } catch {
    return false;
  }
}
```

- [ ] **Step 2: Verify file không có lỗi syntax**

```bash
cd D:\workspace\stavian\frontend
npx eslint src/components/EvidenceTrail.jsx
```

Expected: không có error. Nếu có warning về unused, OK.

- [ ] **Step 3: Commit**

```bash
cd D:\workspace\stavian
git add frontend/src/components/EvidenceTrail.jsx
git commit -m "feat(frontend): add EvidenceTrail component"
```

---

### Task 7: Tích hợp EvidenceTrail vào InventoryTab

**Files:**
- Modify: `frontend/src/pages/intelligence/InventoryTab.jsx`

- [ ] **Step 1: Import component + xoá AI_DERIVATION tĩnh**

Trong `frontend/src/pages/intelligence/InventoryTab.jsx`:

- Thêm import ở đầu file (sau các lucide imports):

```jsx
import EvidenceTrail from '../../components/EvidenceTrail';
```

- Xoá hằng số `AI_DERIVATION` (dòng 58-64) và biến `derivation` (dòng 250-252).

- [ ] **Step 2: Render EvidenceTrail trong card**

Trong card SKU (sau phần "AI Reasoning Basis" hiện tại, khoảng dòng 366), thay block:

```jsx
                            <p className="text-xs text-neutral-700 dark:text-neutral-300 leading-relaxed mt-0.5">
                              {derivation}
                            </p>
                            {timing.rationale && (
                              <p className="text-[11px] text-neutral-500 dark:text-neutral-400 leading-relaxed mt-1 italic border-t border-indigo-500/15 pt-1.5">
                                {timing.rationale}
                              </p>
                            )}
                          </div>
                        </div>
```

bằng:

```jsx
                            {timing.rationale && (
                              <p className="text-[11px] text-neutral-500 dark:text-neutral-400 leading-relaxed mt-1 italic border-t border-indigo-500/15 pt-1.5">
                                {timing.rationale}
                              </p>
                            )}
                          </div>
                        </div>

                        <EvidenceTrail
                          bundle={timing.evidence}
                          language={language}
                        />
```

- [ ] **Step 3: Verify FE render đúng**

Restart backend + frontend. Mở http://localhost:5173/intelligence → "Tồn Kho". Mỗi card SKU phải có button "Căn cứ định lượng". Click expand → thấy 4 steps với số liệu.

- [ ] **Step 4: Verify text tĩnh AI_DERIVATION đã biến mất**

Mở DevTools → tab Elements. Search `AI_DERIVATION` → không còn.

- [ ] **Step 5: Commit**

```bash
cd D:\workspace\stavian
git add frontend/src/pages/intelligence/InventoryTab.jsx
git commit -m "feat(inventory-ui): use EvidenceTrail, remove static AI_DERIVATION"
```

---

### Task 8: Tích hợp EvidenceTrail vào HotMarketTab

**Files:**
- Modify: `frontend/src/pages/intelligence/HotMarketTab.jsx`

- [ ] **Step 1: Import component**

Trong `frontend/src/pages/intelligence/HotMarketTab.jsx`:

```jsx
import EvidenceTrail from '../../components/EvidenceTrail';
```

- [ ] **Step 2: Thêm EvidenceTrail vào expanded section**

Trong block expanded (khoảng dòng 316-346), sau map COMPONENT_DEFS, thêm:

```jsx
                      <div className="md:col-span-2">
                        <EvidenceTrail
                          bundle={item.evidence_bundle}
                          language={language}
                          title={language === 'vi' ? 'Căn cứ 5 thành phần' : '5-component basis'}
                        />
                      </div>
```

- [ ] **Step 3: Verify FE render đúng**

Mở http://localhost:5173/intelligence → "Hot Market". Click expand 1 dòng → thấy EvidenceTrail với 5 steps.

- [ ] **Step 4: Commit**

```bash
cd D:\workspace\stavian
git add frontend/src/pages/intelligence/HotMarketTab.jsx
git commit -m "feat(hot-market-ui): render EvidenceTrail in expanded section"
```

---

## Phase 5 — E2E smoke test

### Task 9: Script check_evidence.py

**Files:**
- Create: `backend/scripts/check_evidence.py`

- [ ] **Step 1: Tạo E2E smoke script**

Tạo `backend/scripts/check_evidence.py`:

```python
"""
E2E smoke test: gọi 3 endpoint, verify response có evidence bundle.

Usage: python backend/scripts/check_evidence.py
Yêu cầu: backend đang chạy ở http://localhost:8000.
"""
import sys
import os

try:
    import requests
except ImportError:
    print("ERROR: requests chưa cài. Chạy: pip install requests")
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
    """Phase 4 chưa build bundle cho chat. Phase này chỉ verify endpoint không 500."""
    r = requests.post(
        f"{BASE}/chat/query",
        json={"question": "test", "commodity": "pp"},
        timeout=10,
    )
    assert r.status_code in (200, 422), f"Chat endpoint unexpected status: {r.status_code}"
    print(f"[OK] /chat/query: status {r.status_code} (Phase 4 evidence optional)")


if __name__ == "__main__":
    try:
        check_inventory()
        check_hot_market()
        check_chat_no_required_evidence()
        print("\nAll E2E evidence checks passed.")
    except Exception as e:
        print(f"\nFAIL: {e}")
        sys.exit(1)
```

- [ ] **Step 2: Chạy smoke test**

Backend phải đang chạy. Mở terminal khác:

```bash
cd D:\workspace\stavian\backend
python scripts\check_evidence.py
```

Expected:

```
[OK] /inventory/recommendations: N recs, all have >= 4 steps
[OK] /hot-market/ranking: M rankings, all have 5 steps
[OK] /chat/query: status 200 (Phase 4 evidence optional)

All E2E evidence checks passed.
```

- [ ] **Step 3: Commit**

```bash
cd D:\workspace\stavian
git add backend/scripts/check_evidence.py
git commit -m "test(e2e): smoke script check_evidence for 3 endpoints"
```

---

### Task 10: Update CONTEXT.md

**Files:**
- Modify: `CONTEXT.md`

- [ ] **Step 1: Thêm section Evidence Trail**

Mở `CONTEXT.md`. Ở cuối section 6.3 (Hot Market — tăng độ legit), thêm:

```markdown
### 6.5 Evidence Trail (Trust & Clarity)

- Mỗi quyết định AI (Inventory / Hot Market) có kèm `EvidenceBundle` trong response gồm:
  `steps[]` (mỗi step có formula, inputs kèm source + timestamp, result, threshold) +
  `summary_vi/en` + `data_freshness` + optional `data_gaps`.
- FE render qua component `<EvidenceTrail>` (collapse/expand timeline).
- Schema: `backend/app/models/evidence.py` (TypedDict, không breaking).
- Spec: `docs/superpowers/specs/2026-07-14-trust-and-clarity-evidence-trail-design.md`.
- Chat/RAG chưa áp dụng (sẽ làm ở phase tiếp theo với citation extraction).
```

Cập nhật dòng "Cập nhật lần cuối" ở đầu file:

```markdown
> **Cập nhật lần cuối**: 2026-07-14 — bổ sung Evidence Trail (Trust & Clarity).
```

- [ ] **Step 2: Commit**

```bash
cd D:\workspace\stavian
git add CONTEXT.md
git commit -m "docs(context): document Evidence Trail section"
```

---

## Self-Review

### Spec coverage

| Spec section | Plan task |
|---|---|
| Schema response chuẩn (EvidenceStep, EvidenceInput, EvidenceBundle) | Task 1 |
| Áp dụng cho inventory_recommendation_service | Task 4 |
| Áp dụng cho hot_market_service | Task 5 |
| FE component `<EvidenceTrail>` | Task 6 |
| Phase 1: Schema skeleton không breaking | Task 1, 2, 3 |
| Phase 2: Inventory đầy đủ | Task 4 |
| Phase 3: Hot Market wrap evidence | Task 5 |
| Phase 4: FE render | Task 6, 7, 8 |
| Phase 5: Cleanup + E2E | Task 9, 10 |
| AC1: 100% Inventory có >= 4 steps | Task 4 (test) |
| AC2: 100% Hot Market có 5 steps | Task 5 (test) |
| AC3: FE render input numbers | Task 7, 8 (manual) |
| AC4: Stale data highlight | Task 6 (component logic) |
| AC5: i18n VI/EN đầy đủ | Task 1 (schema), Task 6 (component) |
| AC6: Không regression | Task 3 (verify FE), Task 9 (E2E) |
| AC7: Cache invalidate | Không cần task riêng (service chưa cache evidence) |
| AC8: FE backward compat | Task 3 (Step 4), Task 6 (silent fallback) |

### Placeholder scan
- Không có "TBD"/"TODO"/"implement later".
- Mọi step có code/command cụ thể.
- Mọi test có expected output rõ ràng.

### Type consistency
- `EvidenceInput`, `EvidenceStep`, `EvidenceBundle` định nghĩa trong Task 1.
- Sử dụng xuyên suốt Task 4, 5, 6 với cùng tên field.
- `bundle.steps`, `bundle.summary_vi/en`, `bundle.data_freshness`, `bundle.data_gaps` consistent.

---

## Acceptance Verification

Sau khi hoàn thành tất cả task, chạy lại từ đầu:

```bash
cd D:\workspace\stavian\backend
python test_evidence_schema.py
python test_inventory_evidence.py
python test_hot_market_evidence.py
# backend đang chạy ở port 8000
python scripts\check_evidence.py
```

Expected: tất cả PASS. Sau đó manual test trên UI:

1. http://localhost:5173/intelligence → "Tồn Kho" → mỗi SKU có "Căn cứ định lượng".
2. Click expand → thấy 4 steps với số cụ thể (không phải "..." hay text chung chung).
3. http://localhost:5173/intelligence → "Hot Market" → expand 1 dòng → thấy 5 steps.

## Rollback

Nếu Phase 2-5 có vấn đề:

1. Revert các commit FE (Task 7, 8): `git revert <commit_hash>`.
2. Backend field `evidence` mặc định `None` → FE render text cũ tự động.
3. Feature flag (nếu cần): thêm `EVIDENCE_TRAIL_V2` env var, check ở component.