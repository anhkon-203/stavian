# SP3: Multi-commodity Dashboard + PVC đầy đủ — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm PVC vào DB schema/seed/forecasting và xây dựng tab Overview hiển thị PP+PE+PVC song song.

**Architecture:** Thêm `price_pvc` column vào `PriceData` bằng ALTER TABLE. Mở rộng `XGBoostForecaster` để hỗ trợ commodity='pvc'. Thêm `GET /api/data/overview` endpoint mới. Frontend: thêm tab "Tổng quan" trong Dashboard với 3 KPI cards và multi-line chart.

**Tech Stack:** SQLAlchemy, SQLite, XGBoost, React 19, ECharts 6

---

### Task 1: DB Schema — thêm price_pvc

**Files:**
- Modify: `backend/app/models/schema.py`
- Modify: `backend/stavian.db` (qua migration script)

- [ ] **Step 1: Thêm column vào schema.py**

Trong `backend/app/models/schema.py`, tìm class `PriceData` và thêm column `price_pvc`:

```python
class PriceData(Base):
    __tablename__ = "price_data"
    
    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, unique=True, index=True, nullable=False)
    price_pp = Column(Float, nullable=False)
    price_pe = Column(Float, nullable=False)
    price_pvc = Column(Float, nullable=False, server_default="0.0")  # thêm dòng này
    price_brent = Column(Float, nullable=False)
    price_naphtha = Column(Float, nullable=False)
    freight_index = Column(Float, nullable=False)
    usd_vnd = Column(Float, nullable=False)
    usd_cny = Column(Float, nullable=False)
    price_resin_idx = Column(Float, nullable=False)
```

- [ ] **Step 2: Chạy migration SQLite**

```bash
cd D:/workspace/stavian && python3 -c "
import sqlite3
conn = sqlite3.connect('stavian.db')
try:
    conn.execute('ALTER TABLE price_data ADD COLUMN price_pvc REAL DEFAULT 0.0')
    conn.commit()
    print('Migration OK: price_pvc column added')
except Exception as e:
    print(f'Note: {e}')
conn.close()
"
```

Expected: `Migration OK: price_pvc column added` (hoặc "duplicate column" nếu đã tồn tại).

- [ ] **Step 3: Commit**

```bash
git add backend/app/models/schema.py && git commit -m "$(cat <<'EOF'
feat(db): add price_pvc column to PriceData model

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

---

### Task 2: Seed data — thêm PVC synthetic data

**Files:**
- Modify: `backend/seed_data.py`

- [ ] **Step 1: Đọc seed_data.py**

Đọc toàn bộ `backend/seed_data.py` để hiểu cấu trúc và cách nó insert data.

- [ ] **Step 2: Thêm PVC vào generate data logic**

Trong `seed_data.py`, tìm nơi build `PriceData` objects. Thêm `price_pvc` vào mỗi record.

PVC synthetic formula: `price_pvc = 700 + 2.8 * brent + 0.3 * naphtha + 0.03 * freight + noise`

Ví dụ pattern:
```python
# Nếu seed_data dùng list comprehension hoặc loop để tạo PriceData:
price_pvc = 700.0 + 2.8 * brent_val + 0.3 * naphtha_val + 0.03 * freight_val + random.gauss(0, 8)
price_pvc = max(400.0, price_pvc)  # floor

db_record = PriceData(
    date=...,
    price_pp=...,
    price_pe=...,
    price_pvc=round(price_pvc, 2),  # thêm dòng này
    price_brent=...,
    # ...
)
```

- [ ] **Step 3: Chạy seed để cập nhật existing records**

```bash
cd D:/workspace/stavian/backend && python seed_data.py
```

Expected: seed chạy xong không lỗi. Kiểm tra:
```bash
python3 -c "
import sqlite3
conn = sqlite3.connect('../stavian.db')
row = conn.execute('SELECT date, price_pp, price_pvc FROM price_data ORDER BY date DESC LIMIT 3').fetchall()
print(row)
conn.close()
"
```

Expected: `price_pvc` có giá trị hợp lý (~800-1200 USD/ton).

- [ ] **Step 4: Thêm PVC vào `self_generate_synthetic_data()` trong ml_models.py**

Trong `backend/app/services/forecasting/ml_models.py`, tìm hàm `self_generate_synthetic_data()`. Thêm PVC vào DataFrame trả về:

```python
# Thêm sau dòng price_pe = ...
price_pvc = 700.0 + 2.8 * brent + 0.3 * naphtha + 0.03 * freight + np.cumsum(np.random.normal(0, 5, n))
price_pvc = np.maximum(400.0, price_pvc)

df = pd.DataFrame({
    "price_pp": price_pp,
    "price_pe": price_pe,
    "price_pvc": price_pvc,  # thêm dòng này
    "brent": brent,
    "naphtha": naphtha,
    "freight_index": freight,
    "price_resin_idx": price_resin_idx
}, index=dates)
```

- [ ] **Step 5: Commit**

```bash
git add backend/seed_data.py backend/app/services/forecasting/ml_models.py && git commit -m "$(cat <<'EOF'
feat(data): add PVC synthetic data to seed and ml_models fallback

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

---

### Task 3: Backend — mở rộng forecasting và data API cho PVC

**Files:**
- Modify: `backend/app/api/forecast.py`
- Modify: `backend/app/api/data.py`
- Modify: `backend/app/services/forecasting/ml_models.py`

- [ ] **Step 1: Mở rộng commodity regex trong forecast.py**

Trong `backend/app/api/forecast.py`, tìm:
```python
commodity: str = Query(default="pp", regex="^(pp|pe|PP|PE)$", ...)
```
Thay thành:
```python
commodity: str = Query(default="pp", regex="^(pp|pe|pvc|PP|PE|PVC)$", ...)
```

Tương tự trong `post_simulate`:
```python
if commodity_lower not in ["pp", "pe"]:
    raise HTTPException(status_code=400, detail="Commodity must be either 'pp' or 'pe'")
```
Thay thành:
```python
if commodity_lower not in ["pp", "pe", "pvc"]:
    raise HTTPException(status_code=400, detail="Commodity must be 'pp', 'pe', or 'pvc'")
```

- [ ] **Step 2: Mở rộng XGBoostForecaster để hỗ trợ PVC**

Trong `ml_models.py`, `XGBoostForecaster._fetch_data_from_db()` đã fetch toàn bộ PriceData — chỉ cần đảm bảo `price_pvc` được include:

Tìm trong `price_list.append({...})`:
```python
price_list.append({
    "date": p.date,
    "price_pp": p.price_pp,
    "price_pe": p.price_pe,
    "brent": p.brent,
    # ...
})
```
Thêm dòng:
```python
price_list.append({
    "date": p.date,
    "price_pp": p.price_pp,
    "price_pe": p.price_pe,
    "price_pvc": p.price_pvc if p.price_pvc else 0.0,  # thêm dòng này
    "brent": p.price_brent,
    "naphtha": p.price_naphtha,
    "freight_index": p.freight_index,
    "price_resin_idx": p.price_resin_idx
})
```

- [ ] **Step 3: Thêm GET /api/data/overview endpoint**

Trong `backend/app/api/data.py`, thêm endpoint mới ở cuối file:

```python
@router.get("/overview")
def get_overview(db: Session = Depends(get_db)):
    """
    Returns current spot price, 7-day change, and AI signal for PP, PE, PVC.
    """
    # Lấy 8 ngày gần nhất (để tính 7-day change)
    recent = db.query(PriceData).order_by(PriceData.date.desc()).limit(8).all()
    if not recent:
        raise HTTPException(status_code=404, detail="No price data found")
    
    latest = recent[0]
    week_ago = recent[-1]  # index 7 hoặc cuối nếu ít hơn 8 records
    
    def build_commodity(current_price, old_price, label):
        if old_price and old_price > 0:
            change_pct = (current_price - old_price) / old_price * 100
        else:
            change_pct = 0.0
        signal = "Bullish" if change_pct > 0.5 else "Bearish" if change_pct < -0.5 else "Neutral"
        return {
            "price": round(current_price, 2) if current_price else 0.0,
            "change_7d_pct": round(change_pct, 2),
            "signal": signal,
            "label": label
        }
    
    return {
        "date": str(latest.date),
        "pp": build_commodity(latest.price_pp, week_ago.price_pp, "PP"),
        "pe": build_commodity(latest.price_pe, week_ago.price_pe, "PE"),
        "pvc": build_commodity(
            latest.price_pvc or 0.0,
            week_ago.price_pvc or 0.0,
            "PVC"
        ),
        "brent": latest.price_brent,
        "freight": latest.freight_index,
    }
```

- [ ] **Step 4: Kiểm tra API**

Start backend nếu chưa chạy, sau đó:
```bash
python3 -c "
import requests
r = requests.get('http://localhost:8000/api/data/overview')
print(r.status_code, r.json())
"
```

Expected: 200 với JSON chứa `pp`, `pe`, `pvc` mỗi cái có `price`, `change_7d_pct`, `signal`.

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/forecast.py backend/app/api/data.py backend/app/services/forecasting/ml_models.py && git commit -m "$(cat <<'EOF'
feat(api): extend forecasting and data API to support PVC commodity

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

---

### Task 4: Frontend — Overview tab trong Dashboard

**Files:**
- Modify: `frontend/src/services/api.js`
- Modify: `frontend/src/pages/Dashboard.jsx`

- [ ] **Step 1: Thêm overviewService vào api.js**

Trong `frontend/src/services/api.js`, thêm sau `dataService`:

```js
export const overviewService = {
  getOverview: async () => {
    const response = await api.get('/data/overview');
    return response.data;
  }
};
```

- [ ] **Step 2: Thêm state và tab "Tổng quan" vào Dashboard.jsx**

Trong `Dashboard.jsx`, thêm state mới và fetch:

```jsx
const [activeTab, setActiveTab] = useState('overview'); // 'overview', 'pp', 'pe', 'pvc'
const [overviewData, setOverviewData] = useState(null);
```

Trong `useEffect` fetch, thêm overview call:
```jsx
const [hist, forecastRes, overview] = await Promise.all([
  dataService.getHistoricalPrices(commodity),
  forecastService.simulateScenario(commodity, 0, 0, 0, 0, language),
  overviewService.getOverview(),
]);
setHistoricalData(hist);
setForecastData(forecastRes.forecast);
setForecastReasoning(forecastRes.reasoning);
setOverviewData(overview);
```

- [ ] **Step 3: Thêm import overviewService**

Ở đầu Dashboard.jsx:
```jsx
import { dataService, forecastService, chatService, overviewService } from '../services/api';
```

- [ ] **Step 4: Render tab selector**

Tìm phần tab selector (nút PP/PE toggle) trong Dashboard.jsx, thay thành:

```jsx
<div className="flex bg-gray-100 p-1 rounded-xl w-fit border border-gray-200 flex-wrap gap-0.5">
  {[
    { key: 'overview', label: language === 'vi' ? 'Tổng quan' : 'Overview' },
    { key: 'pp', label: language === 'vi' ? 'Nhựa PP' : 'PP Resin' },
    { key: 'pe', label: language === 'vi' ? 'Nhựa PE' : 'PE Resin' },
    { key: 'pvc', label: 'PVC' },
  ].map(tab => (
    <button
      key={tab.key}
      onClick={() => {
        setActiveTab(tab.key);
        if (tab.key !== 'overview') setCommodity(tab.key);
      }}
      className={`px-3 py-2 rounded-lg font-medium text-sm transition-all ${
        activeTab === tab.key
          ? 'bg-white text-blue-600 shadow-sm'
          : 'text-gray-600 hover:text-gray-900'
      }`}
    >
      {tab.label}
    </button>
  ))}
</div>
```

- [ ] **Step 5: Render Overview content**

Sau KPI cards, thêm conditional render cho Overview tab:

```jsx
{activeTab === 'overview' && overviewData && (
  <div className="space-y-6">
    {/* 3 commodity cards */}
    <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
      {['pp', 'pe', 'pvc'].map(c => {
        const d = overviewData[c];
        const isUp = d.change_7d_pct >= 0;
        return (
          <div key={c} className="glass-effect p-6 rounded-2xl glow-primary hover-scale">
            <div className="flex justify-between items-start">
              <span className="text-gray-400 text-xs font-semibold uppercase tracking-wider">
                {d.label} Resin
              </span>
              <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${
                d.signal === 'Bullish' ? 'bg-emerald-100 text-emerald-600' :
                d.signal === 'Bearish' ? 'bg-rose-100 text-rose-600' :
                'bg-amber-100 text-amber-600'
              }`}>
                {d.signal === 'Bullish' ? '▲' : d.signal === 'Bearish' ? '▼' : '—'} {d.signal}
              </span>
            </div>
            <div className="mt-4">
              <div className="text-3xl font-bold font-display text-gray-900">
                ${d.price?.toLocaleString('en-US', { minimumFractionDigits: 2 })}
                <span className="text-sm font-normal text-gray-500 ml-1">/ton</span>
              </div>
              <div className={`mt-2 text-sm font-semibold flex items-center gap-1 ${isUp ? 'text-emerald-500' : 'text-rose-500'}`}>
                {isUp ? '↑' : '↓'} {Math.abs(d.change_7d_pct).toFixed(2)}%
                <span className="text-gray-400 font-normal text-xs ml-1">vs 7 ngày trước</span>
              </div>
            </div>
          </div>
        );
      })}
    </div>

    {/* Macro row */}
    <div className="glass-effect p-4 rounded-2xl flex flex-wrap gap-6 items-center">
      <div>
        <span className="text-gray-400 text-xs uppercase tracking-wider">Brent Crude</span>
        <div className="font-bold text-gray-800">${overviewData.brent?.toFixed(2)}/bbl</div>
      </div>
      <div>
        <span className="text-gray-400 text-xs uppercase tracking-wider">Freight Index</span>
        <div className="font-bold text-gray-800">${overviewData.freight?.toFixed(0)}/FEU</div>
      </div>
      <div className="ml-auto text-xs text-gray-400">
        Cập nhật: {overviewData.date}
      </div>
    </div>
  </div>
)}

{activeTab !== 'overview' && (
  /* giữ nguyên toàn bộ KPI cards + chart + chat hiện tại */
  <>
    {/* ... existing KPI + chart + chat JSX ... */}
  </>
)}
```

- [ ] **Step 6: Commit**

```bash
git add frontend/src/pages/Dashboard.jsx frontend/src/services/api.js && git commit -m "$(cat <<'EOF'
feat(dashboard): add Overview tab with PP/PE/PVC multi-commodity cards

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```
