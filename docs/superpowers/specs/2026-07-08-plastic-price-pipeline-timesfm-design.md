# Design: Plastic Price Data Pipeline + TimesFM End-to-End Test

**Date:** 2026-07-08  
**Status:** Approved  
**Approach:** Approach A — standalone scripts, không tích hợp FastAPI

---

## Mục tiêu

1. Thu thập giá nhựa thực tế (PP, PE, PVC) từ nguồn public để có data có ý nghĩa
2. Xác nhận TimesFM 2.5 + HuggingFace thực sự load và forecast được — hiện chưa test lần nào

Hai mục tiêu liên quan nhau: cần đủ data thực để TimesFM forecast có ý nghĩa.

---

## Kiến trúc

### Cấu trúc file

```
backend/
├── scripts/
│   ├── scrape_plastic4trade.py    # Thu thập giá PP/PE/PVC từ Plastic4trade.com
│   ├── fetch_eia_feedstock.py     # Gọi EIA API + FRED API cho feedstock
│   └── test_timesfm.py            # Load TimesFM, feed data, xem forecast
└── data/
    └── plastic_prices.json        # File trung gian: output scraper → input TimesFM
```

### Luồng dữ liệu

```
Plastic4trade.com ──► scrape_plastic4trade.py ──┐
                                                 ├──► plastic_prices.json ──► test_timesfm.py ──► console output
EIA API + FRED API ──► fetch_eia_feedstock.py ──┘
```

Không có scheduler, không có DB write, không tích hợp FastAPI trong giai đoạn này.

---

## Chi tiết từng script

### Script 1: `scrape_plastic4trade.py`

**Nguồn:** Plastic4trade.com — giá PP, HDPE, LLDPE, PVC thị trường Ấn Độ (Rs/kg)  
**Thư viện:** `requests` + `BeautifulSoup4` + `lxml`  
**Output:** Append vào `data/plastic_prices.json`

Format output:
```json
[
  {"date": "2026-07-08", "commodity": "PP", "price": 87.5, "unit": "Rs/kg", "source": "plastic4trade"},
  {"date": "2026-07-08", "commodity": "HDPE", "price": 92.0, "unit": "Rs/kg", "source": "plastic4trade"},
  {"date": "2026-07-08", "commodity": "LLDPE", "price": 88.0, "unit": "Rs/kg", "source": "plastic4trade"},
  {"date": "2026-07-08", "commodity": "PVC", "price": 78.5, "unit": "Rs/kg", "source": "plastic4trade"}
]
```

**Error handling:** Nếu HTML structure thay đổi, in ra cụ thể element nào không tìm thấy — không crash im lặng.

---

### Script 2: `fetch_eia_feedstock.py`

**Nguồn:**
- EIA API v2 — giá propylene, ethylene (USD) — cần `EIA_API_KEY` mới trong `.env`
- FRED API — `WPU0551` (naphtha), `WPU066` (plastic resins index) — dùng `FRED_API_KEY` đã có

**Output:** Append feedstock rows vào cùng `data/plastic_prices.json`

```json
{"date": "2026-07-08", "commodity": "propylene", "price": 0.42, "unit": "USD/lb", "source": "eia"},
{"date": "2026-07-08", "commodity": "naphtha_idx", "price": 312.4, "unit": "index", "source": "fred_WPU0551"}
```

**Lưu ý:** Cả hai API key cần load từ `.env` qua `python-dotenv` — không hardcode.

---

### Script 3: `test_timesfm.py`

**Mục tiêu:** End-to-end test — load model thật, feed data thật, xem forecast output

**Logic:**
1. Load `data/plastic_prices.json`
2. Chọn commodity có nhiều data points nhất (ưu tiên PP)
3. Nếu < 20 data points → bổ sung từ `seed_data.py` hiện có để đủ context
4. Khởi tạo `TimesFMModelWrapper` (reuse class đã có tại `app/services/forecasting/timesfm_model.py`)
5. Gọi `.forecast()` cho 4 tuần (28 ngày) tới
6. In kết quả ra console

**Output console:**
```
[TimesFM] Loading model from HuggingFace (google/timesfm-2.5-200m-pytorch)...
[TimesFM] Load time: 42.3s
[TimesFM] Input: 35 data points (PP, Rs/kg)
[TimesFM] Forecast next 28 days:
  Day 1: 87.8  Day 7: 88.2  Day 14: 88.9  Day 21: 89.1  Day 28: 89.4
[TimesFM] Status: OK
```

**Error handling:** In full traceback nếu fail — không wrap lỗi. Đây là debug script, không production code.

---

## Dependencies

### Thêm vào `requirements.txt`
```
beautifulsoup4==4.12.3
lxml==5.1.0
python-dotenv==1.0.1
```

### Thêm vào `.env`
```
EIA_API_KEY=<đăng ký miễn phí tại eia.gov/opendata>
```

---

## Cách chạy

```bash
cd D:/workspace/stavian/backend

# Bước 1: Scrape giá nhựa từ Plastic4trade
python scripts/scrape_plastic4trade.py

# Bước 2: Fetch feedstock từ EIA + FRED
python scripts/fetch_eia_feedstock.py

# Bước 3: Test TimesFM end-to-end
python scripts/test_timesfm.py
```

---

## Lưu ý kỹ thuật

- `TimesFMModelWrapper` là singleton — script test gọi trực tiếp class này, không viết lại logic
- TimesFM cần ít nhất ~20 data points để context đủ tốt
- Model `google/timesfm-2.5-200m-pytorch` download ~200MB lần đầu — cần `HF_TOKEN` trong `.env` (đã có)
- Script chạy độc lập với `python-dotenv` để load `.env`, không phụ thuộc vào FastAPI config system
- Sau khi confirm TimesFM hoạt động → bước tiếp theo mới integrate vào backend

---

## Tiêu chí thành công

1. `scrape_plastic4trade.py` in ra ít nhất 2 commodity với giá hợp lý (Rs/kg range ~70–120)
2. `fetch_eia_feedstock.py` trả về ít nhất 1 feedstock price từ EIA hoặc FRED
3. `test_timesfm.py` load model thành công và in ra forecast array không toàn NaN/zeros
