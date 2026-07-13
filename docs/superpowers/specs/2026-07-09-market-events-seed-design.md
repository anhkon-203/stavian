# Design: Seed Market Events (Yếu tố định tính ảnh hưởng giá nhựa)

**Date:** 2026-07-09
**Status:** Approved
**Approach:** Curated historical dataset trước, tự động hóa sau (giai đoạn 2 — không nằm trong scope này)

---

## Mục tiêu

Hệ thống hiện tại đã có sẵn hạ tầng để dùng các yếu tố định tính (chính sách, cung-cầu, địa chính trị, tái chế...) làm feature dự báo, nhưng chưa từng được nạp dữ liệu:

- Bảng `market_events` (model `MarketEvent` trong `app/models/schema.py`) đã có đủ trường: `commodity`, `region`, `event_type`, `direction`, `severity`, `confidence`, `source`, `summary`, `time_impact`.
- `XGBoostForecaster._fetch_data_from_db()` (`app/services/forecasting/ml_models.py:55-85`) đã tính `event_score` (rolling 7-ngày của severity × direction × confidence) làm 1 trong 8 features huấn luyện.
- Bảng này hiện có **0 rows** → `event_score` luôn = 0 → model hoàn toàn không học được gì từ các yếu tố định tính.

Mục tiêu của việc này: research và nạp ~25-30 sự kiện lịch sử có thật (2022-2026) thuộc 7 nhóm yếu tố ảnh hưởng giá nhựa mà user cung cấp, để `event_score` trở thành feature có ý nghĩa.

**Không thuộc scope:** bổ sung nguồn định lượng mới (ethylene/propylene spot price riêng) — phần định lượng hiện tại (Brent, FX, freight, naphtha proxy) được giữ nguyên. Tự động hóa việc thu thập event mới (scrape + LLM) cũng không thuộc scope này — chỉ ghi chú hướng đi cho giai đoạn 2.

---

## Kiến trúc

### Cấu trúc file

```
backend/
├── data/
│   └── market_events_seed.json     # 25-30 sự kiện lịch sử có thật, review được bằng mắt
└── scripts/
    └── seed_market_events.py       # Đọc JSON, upsert idempotent vào market_events
```

Tách data khỏi logic — theo đúng pattern đã dùng cho `plastic_prices.json` / `fetch_eia_feedstock.py`: dữ liệu thô nằm trong JSON để dễ review/sửa tay, script chỉ lo việc insert.

### Luồng dữ liệu

```
WebSearch (research 7 category)
  → backend/data/market_events_seed.json
  → backend/scripts/seed_market_events.py  → upsert vào market_events (SQLite)
  → verify: so sánh feature_importances_ + forecast trước/sau khi seed
```

### Data mapping

Mỗi event trong JSON khớp đúng schema `MarketEvent`:

```json
{
  "event_date": "2022-03-08",
  "commodity": ["PP", "PE"],
  "region": "Global",
  "event_type": "geopolitical_sanction",
  "direction": "bullish_price",
  "severity": 0.8,
  "confidence": 0.9,
  "source": "Reuters",
  "summary": "EU cấm nhập khẩu dầu Nga sau xung đột Ukraine, đẩy giá Brent vượt $130/bbl",
  "time_impact": "immediate"
}
```

Mapping 7 nhóm yếu tố → `event_type` (chuẩn hóa để dễ filter/phân tích sau):

| Nhóm yếu tố (user cung cấp) | `event_type` |
|---|---|
| Nguyên liệu đầu vào | `feedstock_price_shock` |
| Cung – cầu toàn cầu | `capacity_change`, `demand_shift` |
| Chính sách & thương mại | `trade_policy`, `anti_dumping_duty` |
| Tỷ giá hối đoái | `fx_shock` (chỉ dùng cho sự kiện đột biến, vì tỷ giá định lượng đã có sẵn) |
| Logistics & chuỗi cung ứng | `logistics_disruption` |
| Tái chế & nhựa sinh học | `recycling_policy` |
| Địa chính trị | `geopolitical_sanction`, `conflict` |

`commodity` dùng list mã đã có trong hệ thống (`"PP"`, `"PE"`, `"PVC"`) hoặc `["all"]` khi ảnh hưởng toàn ngành — code đọc field này (`ml_models.py:71`) đã handle giá trị `"all"` sẵn.

`severity`/`confidence` chấm theo 4 mốc chuẩn: 0.3 (nhẹ) / 0.5 (trung bình) / 0.7 (mạnh) / 0.9 (rất mạnh), tránh số thập phân vô nghĩa.

Quy mô: ~25-30 events, ưu tiên sự kiện global/Trung Quốc/EU (driver chính giá thế giới), có sự kiện riêng cho Việt Nam khi tìm được (thuế nhập khẩu, chống bán phá giá) vì ảnh hưởng trực tiếp chi phí doanh nghiệp trong nước.

### Script logic (`seed_market_events.py`)

Idempotent — chạy lại nhiều lần không tạo duplicate. Composite key tự nhiên: `event_date` + `event_type` (bảng không có unique constraint sẵn, không thêm migration để tránh vượt scope):

```python
def seed_events(db, events_data: list[dict]) -> dict:
    inserted = skipped = 0
    for ev in events_data:
        exists = db.query(MarketEvent).filter(
            MarketEvent.event_date == ev["event_date"],
            MarketEvent.event_type == ev["event_type"],
        ).first()
        if exists:
            skipped += 1
            continue
        db.add(MarketEvent(**ev))
        inserted += 1
    db.commit()
    return {"inserted": inserted, "skipped": skipped}
```

Dùng `SessionLocal` có sẵn từ `app.core.database`, cùng pattern với `market_data_fetcher.py`. Chạy qua `python scripts/seed_market_events.py`.

### Verify: so sánh forecast trước/sau

1. **Trước khi seed:** chạy `XGBoostForecaster("pp").train()` rồi in `model.feature_importances_` — kỳ vọng `event_score` gần 0 vì toàn bộ training data có event_score = 0.
2. **Sau khi seed:** chạy lại, so sánh:
   - `event_score` feature importance có tăng đáng kể không (chứng minh model học được tín hiệu từ event).
   - Forecast 7/30 ngày (PP) không NaN, không nhảy vô lý (>50% trong 1 bước) — sanity check, không cần khớp chính xác một mốc cụ thể.

### Giai đoạn 2 (ghi chú, không triển khai)

Script định kỳ scrape RSS ngành nhựa (ICIS, ChemOrbis, hoặc nguồn tương đương miễn phí) + dùng `LLM_API_KEY` đã có sẵn để trích xuất `event_type`/`direction`/`severity`/`confidence` từ tin tức, rồi insert vào `market_events` qua cùng cơ chế idempotent này. Không thiết kế chi tiết ở giai đoạn này.

---

## Testing

- Chạy `seed_market_events.py` 2 lần liên tiếp → lần 2 phải báo `inserted: 0` (xác nhận idempotent).
- Verify feature importance trước/sau như mô tả ở trên.
- Kiểm tra `db.query(MarketEvent).count()` khớp số event trong JSON sau lần chạy đầu.
