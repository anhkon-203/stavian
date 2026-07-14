# Trust & Clarity — Inline Evidence Trail Design Spec

Ngày: 2026-07-14
Sub-project: A / 2 (cải thiện Trust & Clarity) — Tăng độ "legit" của các quyết định AI bằng evidence trail inline gắn liền với từng câu giải thích UI.

## Bối cảnh

Hiện tại UI của Stavian có **3 chỗ render text giải thích quyết định AI** nhưng phần lớn là text chung chung, không có số liệu cụ thể đi kèm, khiến người dùng (đặc biệt nhân viên kinh doanh & vận hành kho) **không verify được** lý do AI đưa ra khuyến nghị:

1. `frontend/src/pages/intelligence/InventoryTab.jsx` — Hằng số `AI_DERIVATION` (dòng 58-64) và `ACTION_META[].rationale` (dòng 17-47) là text tĩnh, lặp lại y hệt cho mọi SKU cùng `timing_action`. Ví dụ: `"Biên kỳ vọng > ngưỡng, đóng hàng sớm để khóa lợi nhuận."` xuất hiện cho mọi SKU `SELL_NOW` mà không nêu con số cụ thể.
2. `frontend/src/components/ReasoningPanel.jsx` — Render markdown từ LLM (`reasoning[activeTab]`). Câu trả lời LLM dễ chứa phát biểu kiểu "thị trường đang có dấu hiệu tích cực" mà không kèm số liệu.
3. `frontend/src/pages/intelligence/HotMarketTab.jsx` — Field `rationale` (string) đã có cấu trúc nhưng mô tả methodology chung chung, không phơi bày input số thật đã dùng để tính điểm.

Hệ quả: user thiếu trust, mỗi khi AI khuyến nghị SELL_NOW hay hot-market = 87, người dùng phải tự suy luận ngược — tốn thời gian và dễ sai.

## Mục tiêu

1. Mỗi quyết định AI (Inventory action, Hot Market rank, Chat/RAG claim) phải có **evidence trail inline** với 4 thành phần tối thiểu: inputs (số thật + nguồn + timestamp), formula (công thức), result (kết quả tính), threshold (ngưỡng quyết định + cờ đạt/không đạt).
2. Backend là **single source of truth** cho evidence — FE chỉ render, không tự dựng số.
3. **Không breaking**: mọi field cũ giữ nguyên, field mới là optional để FE cũ vẫn chạy nếu BE chưa cập nhật.
4. Hỗ trợ i18n VI/EN đầy đủ cho mọi label mới.

## Phạm vi

### Trong phạm vi (IN)
- Backend services: `inventory_recommendation_service`, `hot_market_service`, `chat_service`.
- Frontend components: `InventoryTab.jsx`, `HotMarketTab.jsx`, `ReasoningPanel.jsx`.
- Tạo mới component: `frontend/src/components/EvidenceTrail.jsx`.
- Tạo mới model: `backend/app/models/evidence.py`.
- Test scripts: thêm vào các `test_*.py` hiện có + tạo `backend/scripts/check_evidence.py`.

### Ngoài phạm vi (OUT)
- Forecast chart, Data Entry, Alerts CRUD UI, Scheduler logic.
- Citation Required Rule cho LLM (đề xuất trì hoãn sang sub-project P3).
- Audit log ghi lại user mở EvidenceTrail.
- Export PDF kèm evidence.
- Forecast accuracy improvements (đã tách thành sub-project B).
- Bất kỳ thay đổi business logic nào của service.

## Kiến trúc

### Nguyên tắc

Backend là single source of truth cho evidence. FE render thụ động. Schema mới **bổ sung** field, không xoá field cũ.

### Schema response chuẩn

```python
# backend/app/models/evidence.py

from typing import TypedDict, NotRequired

class EvidenceInput(TypedDict):
    name: str             # "current_stock"
    value: float | str    # 320.0
    unit: NotRequired[str]  # "T"
    source: str           # "sap.inventory_lot"
    source_id: NotRequired[str | int]
    timestamp: NotRequired[str]  # ISO 8601

class EvidenceStep(TypedDict):
    label_vi: str            # "So sánh tồn kho thực vs an toàn"
    label_en: str            # "Compare actual vs safety stock"
    formula: str             # "current_stock >= safety_stock_threshold"
    inputs: list[EvidenceInput]
    result: float | bool | str | None
    threshold: NotRequired[dict]  # {op: ">=", value: 200, met: true}
    note: NotRequired[str]   # giải thích phụ nếu input thiếu
    order: int               # thứ tự hiển thị trong timeline

class EvidenceBundle(TypedDict):
    steps: list[EvidenceStep]
    summary_vi: str          # "Biên kỳ vọng 12.3% > ngưỡng 8% → SELL_NOW"
    summary_en: str
    data_freshness: dict     # {oldest: "...", newest: "...", sources_count: N}
    data_gaps: NotRequired[list[str]]  # ["forecast_unavailable"] nếu có
```

### Áp dụng cho từng service

| Service | Field mới | Steps tối thiểu |
|---|---|---|
| `inventory_recommendation_service` | `timing.evidence: EvidenceBundle` | 4 steps: tồn kho vs an toàn, biên kỳ vọng vs ngưỡng, tín hiệu AI 30d, quyết định + confidence |
| `hot_market_service` | `ranking[i].evidence_bundle: EvidenceBundle` | 5 steps (mỗi component 1 step: margin, volatility, demand, producer_cost, spread) |
| `chat_service` (RAG) | `answer.evidence: EvidenceBundle` | ≥1 step cho mỗi con số LLM trích dẫn trong câu trả lời |

### Frontend component mới

```jsx
// frontend/src/components/EvidenceTrail.jsx
//
// Props: { bundle: EvidenceBundle | null, language: 'vi' | 'en' }
//
// Render:
// - Nếu bundle === null → return null (silent fallback)
// - Mặc định: collapse, hiện summary_vi/en + button "Xem căn cứ"
// - Expand: timeline steps, mỗi step có formula, inputs (label + value + source link), result
// - Footer: data freshness strip
```

## Luồng dữ liệu

```
Service tính toán (vd inventory_recommendation_service)
    │
    ├─ tính toán bình thường → recommendation
    │
    └─ build EvidenceBundle song song:
        │
        ├─ thu thập inputs đã dùng (kèm source + timestamp)
        ├─ build steps[] theo thứ tự logic nghiệp vụ
        ├─ build summary_vi/en từ kết quả
        ├─ build data_freshness từ timestamps của inputs
        └─ attach bundle vào response
              │
              ▼
FE nhận response
    │
    ├─ nếu bundle tồn tại → render <EvidenceTrail bundle={...}/>
    └─ nếu null → render text cũ (backward compat)
```

## Error Handling

| Tình huống | Cách xử lý |
|---|---|
| 1 input thiếu (vd không có `statistical_safety_stock`) | Bỏ step đó, ghi `note: "..."` giải thích. Không fail toàn bộ bundle. |
| Thiếu `target_price_d30` (forecast fail) | Step có `result: null`, thêm `"forecast_unavailable"` vào `data_gaps`. |
| Bundle rỗng (service quên build) | Service log warning. Không crash. FE fallback text cũ. |
| Stale data (oldest > 7 ngày) | `data_freshness` hiển thị cảnh báo vàng "Dữ liệu cũ". |
| LLM không trích dẫn được source | Bỏ claim, không hiển thị số trong bundle. (Phạm vi P3.) |

## Migration & Rollout

### Phase 1 — Schema skeleton (không breaking)
1. Tạo `backend/app/models/evidence.py` với 3 TypedDict.
2. Sửa 3 service chỉ **khai báo** field mới, return `None`.
3. Verify FE cũ vẫn chạy (EvidenceTrail render null-safe).

### Phase 2 — Inventory triển khai đầy đủ (ít rủi ro nhất)
- `inventory_recommendation_service` đã có sẵn nhiều biến trung gian → dễ build bundle.
- Clear `_CACHE` của inventory module sau khi deploy.

### Phase 3 — Hot Market wrap evidence hiện có
- `hot_market_service` đã có `evidence` (string) → wrap thành bundle có `steps[]`.
- Tận dụng 5 component breakdown đang có sẵn → mỗi component = 1 step.

### Phase 4 — Chat/RAG
- Helper `extract_citations(answer_text)` parse số liệu trong câu trả lời LLM, map tới events/forecasts đã dùng trong context.
- Có thể dùng markers (vd `[Nguồn: evt_123]`) yêu cầu LLM chèn vào output.

### Phase 5 — Cleanup text tĩnh cũ
- Xoá `AI_DERIVATION` và `meta.rationale` tĩnh trong `InventoryTab.jsx`.
- Xoá text marketing trong `ReasoningPanel` (giữ summary + sources).
- Sửa `HotMarketTab.jsx` dùng bundle mới.

### Rollback
- Phase 1-3: revert commit, không ảnh hưởng DB.
- Phase 5: nếu bundle chưa đủ tốt, restore text tĩnh cũ bằng feature flag `EVIDENCE_TRAIL_V2=true` (chỉ bật ở Phase 5).

## Acceptance Criteria

| # | Tiêu chí | Cách đo |
|---|---|---|
| AC1 | 100% Inventory recommendation có `evidence.steps.length ≥ 4` | `test_inventory_evidence.py` pass |
| AC2 | 100% Hot Market ranking item có `evidence_bundle.steps.length == 5` | `test_hot_market_evidence.py` pass |
| AC3 | FE render `<EvidenceTrail>` hiển thị input numbers thật, không hiển thị "..." | Manual test trên 3 SKU thật |
| AC4 | Stale data (>7 ngày) hiển thị cảnh báo vàng | Manual test với stub data |
| AC5 | i18n đầy đủ VI/EN cho mọi label mới | grep `label_vi` / `label_en` đều có |
| AC6 | Không regression: test cũ vẫn pass | Chạy `test_inventory.py`, `test_hot_market.py` |
| AC7 | Cache invalidate đúng cách | Clear `_CACHE` → gọi lại → bundle mới |
| AC8 | FE backward compat: nếu BE trả bundle=null, FE vẫn render không crash | Manual test tắt field ở BE |

## Phụ thuộc

- Sub-project B (Forecast Accuracy) chạy sau sẽ tận dụng EvidenceTrail để debug tại sao accuracy thấp → bundle có thể phải mở rộng thêm fields. Thiết kế hiện tại cho phép mở rộng `EvidenceStep` thêm field mà không breaking (tất cả field trong TypedDict hiện tại là `NotRequired` hoặc thêm sau cũng không ảnh hưởng FE cũ).
- Schema `EvidenceBundle` định nghĩa trước → B có thể dùng lại để expose thêm `forecast_accuracy.evidence` (vd step "30-day MAPE = 4.2% < threshold 8%").

## Ràng buộc khi triển khai

- Theo CONTEXT.md mục 9: nhiều file có bootstrap `.env` thủ công trước `import torch` — không được sửa logic import.
- Backend không dùng `pytest`; test là script đơn lẻ. Mỗi AC1, AC2 phải viết test dạng script chạy trực tiếp.
- Cache JSON `forecast_cache.json` TTL 12h: Phase 2 sau khi build bundle cho inventory không liên quan cache forecast, nhưng Phase 4 (Chat) có thể phụ thuộc forecast freshness → cần kiểm tra.
- Scheduler: Phase 1-5 không ảnh hưởng scheduler; chỉ thay đổi output của service.
- CORS chỉ mở `5173` — không cần thay đổi.