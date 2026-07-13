# SP4: Nhập liệu thủ công + Upload Excel/CSV — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm trang Data Entry với form nhập giá thủ công, upload Excel/CSV, và lịch sử 10 dòng gần nhất.

**Architecture:** Backend thêm `POST /api/data/prices` (upsert) và `POST /api/data/upload` (Excel/CSV parser). Frontend tạo trang `DataEntry.jsx` mới với 3 sections. Thêm `openpyxl` vào requirements.

**Tech Stack:** FastAPI, SQLAlchemy, openpyxl, pandas, React 19, Tailwind CSS 4

---

### Task 1: Backend — POST /api/data/prices (upsert)

**Files:**
- Modify: `backend/app/api/data.py`
- Modify: `backend/app/models/schema.py`

- [ ] **Step 1: Thêm `updated_at` vào PriceData schema**

Trong `backend/app/models/schema.py`, thêm import và column:

```python
from sqlalchemy import Column, Integer, String, Float, Date, DateTime, JSON
from datetime import datetime

class PriceData(Base):
    __tablename__ = "price_data"
    
    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, unique=True, index=True, nullable=False)
    price_pp = Column(Float, nullable=False)
    price_pe = Column(Float, nullable=False)
    price_pvc = Column(Float, nullable=False, server_default="0.0")
    price_brent = Column(Float, nullable=False)
    price_naphtha = Column(Float, nullable=False)
    freight_index = Column(Float, nullable=False)
    usd_vnd = Column(Float, nullable=False)
    usd_cny = Column(Float, nullable=False)
    price_resin_idx = Column(Float, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)  # thêm dòng này
```

- [ ] **Step 2: Chạy migration để thêm updated_at**

```bash
cd D:/workspace/stavian && python3 -c "
import sqlite3
conn = sqlite3.connect('stavian.db')
try:
    conn.execute('ALTER TABLE price_data ADD COLUMN updated_at TEXT')
    conn.commit()
    print('Migration OK: updated_at column added')
except Exception as e:
    print(f'Note: {e}')
conn.close()
"
```

- [ ] **Step 3: Thêm Pydantic model cho POST request**

Trong `backend/app/api/data.py`, thêm imports và models sau imports hiện tại:

```python
from pydantic import BaseModel, validator
from typing import Optional
from datetime import date as date_type

class PriceDataCreate(BaseModel):
    date: date_type
    price_pp: Optional[float] = None
    price_pe: Optional[float] = None
    price_pvc: Optional[float] = None
    price_brent: Optional[float] = None
    price_naphtha: Optional[float] = None
    freight_index: Optional[float] = None
    usd_vnd: Optional[float] = None
    usd_cny: Optional[float] = None
    price_resin_idx: Optional[float] = None

    @validator('price_brent')
    def validate_brent(cls, v):
        if v is not None and not (20 < v < 300):
            raise ValueError('Giá Brent phải trong khoảng 20–300 USD/bbl')
        return v

    @validator('price_pp', 'price_pe', 'price_pvc')
    def validate_resin(cls, v):
        if v is not None and not (200 < v < 5000):
            raise ValueError('Giá nhựa phải trong khoảng 200–5000 USD/tấn')
        return v
```

- [ ] **Step 4: Thêm POST endpoint**

Trong `backend/app/api/data.py`, thêm sau `get_prices`:

```python
@router.post("/prices")
def upsert_price(body: PriceDataCreate, db: Session = Depends(get_db)):
    """Upsert một bản ghi giá. Nếu ngày đã tồn tại thì update, chưa có thì insert."""
    existing = db.query(PriceData).filter(PriceData.date == body.date).first()
    
    warnings = []
    
    # Kiểm tra lệch >50% so với 7-day average
    from sqlalchemy import func
    recent_avg = db.query(
        func.avg(PriceData.price_pp), func.avg(PriceData.price_pe)
    ).order_by(PriceData.date.desc()).limit(7).first()
    
    if recent_avg and body.price_pp and recent_avg[0]:
        if abs(body.price_pp - recent_avg[0]) / recent_avg[0] > 0.5:
            warnings.append(f"Giá PP ({body.price_pp}) lệch >50% so với trung bình 7 ngày ({recent_avg[0]:.1f})")
    
    if existing:
        for field, val in body.dict(exclude_unset=True).items():
            if field != 'date' and val is not None:
                setattr(existing, field, val)
        from datetime import datetime
        existing.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(existing)
        return {"action": "updated", "id": existing.id, "date": str(body.date), "warnings": warnings}
    else:
        data = {k: v for k, v in body.dict().items() if v is not None}
        # Set defaults nếu thiếu
        for field in ['price_pp', 'price_pe', 'price_pvc', 'price_brent',
                      'price_naphtha', 'freight_index', 'usd_vnd', 'usd_cny', 'price_resin_idx']:
            if field not in data:
                data[field] = 0.0
        record = PriceData(**data)
        db.add(record)
        db.commit()
        db.refresh(record)
        return {"action": "inserted", "id": record.id, "date": str(body.date), "warnings": warnings}
```

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/data.py backend/app/models/schema.py && git commit -m "$(cat <<'EOF'
feat(api): add POST /data/prices upsert endpoint with validation

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

---

### Task 2: Backend — POST /api/data/upload (Excel/CSV)

**Files:**
- Modify: `backend/app/api/data.py`
- Modify: `backend/requirements.txt`

- [ ] **Step 1: Thêm openpyxl vào requirements**

Trong `backend/requirements.txt`, thêm dòng:
```
openpyxl==3.1.2
```

Cài package:
```bash
cd D:/workspace/stavian/backend && pip install openpyxl==3.1.2
```

- [ ] **Step 2: Thêm upload endpoint**

Trong `backend/app/api/data.py`, thêm imports ở đầu:
```python
import io
import shutil
from fastapi import UploadFile, File
```

Thêm endpoint:
```python
EXPECTED_COLUMNS = ['date', 'price_pp', 'price_pe', 'price_pvc', 'price_brent',
                    'price_naphtha', 'freight_index', 'usd_vnd', 'usd_cny', 'price_resin_idx']

@router.post("/upload")
async def upload_price_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Nhập hàng loạt giá từ file Excel (.xlsx) hoặc CSV (.csv)."""
    filename = file.filename or ''
    content = await file.read()
    
    try:
        if filename.endswith('.csv'):
            import io as _io
            df = pd.read_csv(_io.BytesIO(content))
        elif filename.endswith('.xlsx'):
            import io as _io
            df = pd.read_excel(_io.BytesIO(content), engine='openpyxl')
        else:
            raise HTTPException(status_code=400, detail="Chỉ hỗ trợ .csv hoặc .xlsx")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Không đọc được file: {e}")
    
    # Chuẩn hóa tên cột
    df.columns = [c.strip().lower().replace(' ', '_') for c in df.columns]
    
    missing_cols = [c for c in ['date', 'price_pp'] if c not in df.columns]
    if missing_cols:
        raise HTTPException(status_code=400, detail=f"Thiếu cột bắt buộc: {missing_cols}")
    
    inserted = updated = skipped = 0
    errors = []
    
    for idx, row in df.iterrows():
        try:
            row_date = pd.to_datetime(row['date']).date()
        except Exception:
            errors.append(f"Dòng {idx+2}: ngày không hợp lệ '{row.get('date')}'")
            skipped += 1
            continue
        
        record_data = {'date': row_date}
        for col in EXPECTED_COLUMNS[1:]:
            if col in df.columns and pd.notna(row.get(col)):
                record_data[col] = float(row[col])
        
        existing = db.query(PriceData).filter(PriceData.date == row_date).first()
        if existing:
            for k, v in record_data.items():
                if k != 'date':
                    setattr(existing, k, v)
            updated += 1
        else:
            for field in EXPECTED_COLUMNS[1:]:
                if field not in record_data:
                    record_data[field] = 0.0
            db.add(PriceData(**record_data))
            inserted += 1
    
    db.commit()
    return {"inserted": inserted, "updated": updated, "skipped": skipped, "errors": errors[:20]}
```

- [ ] **Step 3: Thêm GET /data/prices với limit parameter**

Trong endpoint `get_prices` hiện tại, thêm `limit` parameter:

```python
@router.get("/prices", response_model=List[Dict[str, Any]])
def get_prices(
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    commodity: Optional[str] = Query(None),
    limit: Optional[int] = Query(None, description="Giới hạn số dòng trả về"),
    db: Session = Depends(get_db)
):
    query = db.query(PriceData)
    if start_date:
        query = query.filter(PriceData.date >= start_date)
    if end_date:
        query = query.filter(PriceData.date <= end_date)
    query = query.order_by(PriceData.date.desc())  # desc để limit lấy mới nhất
    if limit:
        query = query.limit(limit)
    results = query.all()
    # ... phần còn lại giữ nguyên
```

- [ ] **Step 4: Commit**

```bash
git add backend/app/api/data.py backend/requirements.txt && git commit -m "$(cat <<'EOF'
feat(api): add POST /data/upload for Excel/CSV bulk import

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

---

### Task 3: Frontend — Trang DataEntry.jsx

**Files:**
- Create: `frontend/src/pages/DataEntry.jsx`
- Modify: `frontend/src/App.jsx`
- Modify: `frontend/src/services/api.js`

- [ ] **Step 1: Thêm dataEntryService vào api.js**

Trong `frontend/src/services/api.js`, thêm:

```js
export const dataEntryService = {
  upsertPrice: async (data) => {
    const response = await api.post('/data/prices', data);
    return response.data;
  },
  uploadFile: async (file) => {
    const formData = new FormData();
    formData.append('file', file);
    const response = await api.post('/data/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  },
  getRecentPrices: async (limit = 10) => {
    const response = await api.get('/data/prices', { params: { limit } });
    return response.data;
  },
};
```

- [ ] **Step 2: Tạo DataEntry.jsx**

```jsx
// frontend/src/pages/DataEntry.jsx
import React, { useState, useEffect, useRef } from 'react';
import { Save, Upload, Table, AlertTriangle, CheckCircle, X } from 'lucide-react';
import { dataEntryService } from '../services/api';

export default function DataEntry({ language = 'vi' }) {
  const [form, setForm] = useState({
    date: new Date().toISOString().split('T')[0],
    price_pp: '', price_pe: '', price_pvc: '',
    price_brent: '', freight_index: '', usd_vnd: '',
  });
  const [saveStatus, setSaveStatus] = useState(null); // null | 'saving' | 'success' | 'error'
  const [saveResult, setSaveResult] = useState(null);

  const [uploadStatus, setUploadStatus] = useState(null);
  const [uploadResult, setUploadResult] = useState(null);
  const fileRef = useRef(null);

  const [recentPrices, setRecentPrices] = useState([]);

  useEffect(() => {
    dataEntryService.getRecentPrices(10).then(setRecentPrices).catch(() => {});
  }, [saveStatus, uploadStatus]);

  const handleSave = async () => {
    setSaveStatus('saving');
    try {
      const payload = { date: form.date };
      if (form.price_pp) payload.price_pp = parseFloat(form.price_pp);
      if (form.price_pe) payload.price_pe = parseFloat(form.price_pe);
      if (form.price_pvc) payload.price_pvc = parseFloat(form.price_pvc);
      if (form.price_brent) payload.price_brent = parseFloat(form.price_brent);
      if (form.freight_index) payload.freight_index = parseFloat(form.freight_index);
      if (form.usd_vnd) payload.usd_vnd = parseFloat(form.usd_vnd);

      const result = await dataEntryService.upsertPrice(payload);
      setSaveResult(result);
      setSaveStatus('success');
      setTimeout(() => setSaveStatus(null), 4000);
    } catch (e) {
      setSaveResult({ error: e.response?.data?.detail || e.message });
      setSaveStatus('error');
      setTimeout(() => setSaveStatus(null), 5000);
    }
  };

  const handleFileUpload = async (file) => {
    setUploadStatus('uploading');
    try {
      const result = await dataEntryService.uploadFile(file);
      setUploadResult(result);
      setUploadStatus('success');
      setTimeout(() => setUploadStatus(null), 6000);
    } catch (e) {
      setUploadResult({ error: e.response?.data?.detail || e.message });
      setUploadStatus('error');
      setTimeout(() => setUploadStatus(null), 5000);
    }
  };

  const fields = [
    { key: 'price_pp', label: 'Giá PP (USD/tấn)', placeholder: 'VD: 1330' },
    { key: 'price_pe', label: 'Giá PE (USD/tấn)', placeholder: 'VD: 1180' },
    { key: 'price_pvc', label: 'Giá PVC (USD/tấn)', placeholder: 'VD: 980' },
    { key: 'price_brent', label: 'Brent Crude (USD/bbl)', placeholder: 'VD: 75.5' },
    { key: 'freight_index', label: 'Freight Index (USD/FEU)', placeholder: 'VD: 2400' },
    { key: 'usd_vnd', label: 'Tỷ giá USD/VND', placeholder: 'VD: 25800' },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold font-display text-gray-900 my-0">
          {language === 'vi' ? 'Nhập Dữ Liệu Giá' : 'Data Entry'}
        </h1>
        <p className="text-gray-500 text-sm mt-1">
          {language === 'vi' ? 'Nhập giá thủ công hoặc tải lên file Excel/CSV.' : 'Enter prices manually or upload Excel/CSV.'}
        </p>
      </div>

      {/* Form nhập tay */}
      <div className="glass-effect rounded-2xl p-6 border border-gray-200">
        <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-4 flex items-center gap-2">
          <Save className="h-4 w-4" />
          {language === 'vi' ? 'Nhập Giá Thủ Công' : 'Manual Price Entry'}
        </h3>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
          <div>
            <label className="text-xs font-medium text-gray-600 block mb-1">
              {language === 'vi' ? 'Ngày áp dụng' : 'Date'}
            </label>
            <input
              type="date"
              value={form.date}
              onChange={e => setForm(f => ({ ...f, date: e.target.value }))}
              className="w-full px-3 py-2 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
          {fields.map(f => (
            <div key={f.key}>
              <label className="text-xs font-medium text-gray-600 block mb-1">{f.label}</label>
              <input
                type="number"
                step="0.01"
                value={form[f.key]}
                onChange={e => setForm(prev => ({ ...prev, [f.key]: e.target.value }))}
                placeholder={f.placeholder}
                className="w-full px-3 py-2 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400"
              />
            </div>
          ))}
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={handleSave}
            disabled={saveStatus === 'saving'}
            className="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-700 disabled:bg-gray-300 text-white rounded-xl text-sm font-medium flex items-center gap-2 transition"
          >
            <Save className="h-4 w-4" />
            {saveStatus === 'saving' ? 'Đang lưu...' : (language === 'vi' ? 'Lưu dữ liệu' : 'Save')}
          </button>
          {saveStatus === 'success' && (
            <span className="text-emerald-600 text-sm flex items-center gap-1 font-medium">
              <CheckCircle className="h-4 w-4" />
              {saveResult?.action === 'updated' ? 'Đã cập nhật' : 'Đã lưu'}
              {saveResult?.warnings?.length > 0 && (
                <span className="ml-2 text-amber-500 flex items-center gap-1">
                  <AlertTriangle className="h-3.5 w-3.5" /> {saveResult.warnings[0]}
                </span>
              )}
            </span>
          )}
          {saveStatus === 'error' && (
            <span className="text-rose-500 text-sm flex items-center gap-1">
              <X className="h-4 w-4" /> {saveResult?.error}
            </span>
          )}
        </div>
      </div>

      {/* Upload Excel/CSV */}
      <div className="glass-effect rounded-2xl p-6 border border-gray-200">
        <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-4 flex items-center gap-2">
          <Upload className="h-4 w-4" />
          {language === 'vi' ? 'Tải lên File Excel / CSV' : 'Upload Excel / CSV'}
        </h3>

        <div
          onClick={() => fileRef.current?.click()}
          className="border-2 border-dashed border-gray-300 hover:border-indigo-400 rounded-xl p-8 flex flex-col items-center cursor-pointer transition"
        >
          <input
            ref={fileRef}
            type="file"
            accept=".xlsx,.csv"
            className="hidden"
            onChange={e => e.target.files?.[0] && handleFileUpload(e.target.files[0])}
          />
          <Upload className="h-8 w-8 text-gray-400 mb-2" />
          <p className="text-sm font-medium text-gray-700">
            {language === 'vi' ? 'Kéo thả hoặc click để chọn file' : 'Drag or click to upload'}
          </p>
          <p className="text-xs text-gray-400 mt-1">
            {language === 'vi'
              ? 'Hỗ trợ .xlsx và .csv. Cột cần có: date, price_pp'
              : 'Supports .xlsx and .csv. Required columns: date, price_pp'}
          </p>
        </div>

        {uploadStatus === 'success' && uploadResult && (
          <div className="mt-3 p-3 bg-emerald-50 rounded-lg text-sm text-emerald-700">
            ✓ Đã lưu: {uploadResult.inserted} dòng mới, {uploadResult.updated} cập nhật
            {uploadResult.errors?.length > 0 && (
              <div className="mt-1 text-amber-600 text-xs">
                {uploadResult.errors.slice(0, 3).map((e, i) => <div key={i}>{e}</div>)}
              </div>
            )}
          </div>
        )}
        {uploadStatus === 'error' && (
          <div className="mt-3 p-3 bg-rose-50 rounded-lg text-sm text-rose-600">
            {uploadResult?.error}
          </div>
        )}
      </div>

      {/* Lịch sử nhập liệu */}
      <div className="glass-effect rounded-2xl p-6 border border-gray-200">
        <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-4 flex items-center gap-2">
          <Table className="h-4 w-4" />
          {language === 'vi' ? '10 Bản Ghi Gần Nhất' : 'Recent 10 Records'}
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-gray-400 border-b border-gray-100">
                <th className="py-2 pr-4 text-left font-medium">Ngày</th>
                <th className="py-2 pr-4 text-right font-medium">PP</th>
                <th className="py-2 pr-4 text-right font-medium">PE</th>
                <th className="py-2 pr-4 text-right font-medium">PVC</th>
                <th className="py-2 pr-4 text-right font-medium">Brent</th>
              </tr>
            </thead>
            <tbody>
              {recentPrices.map((row, i) => (
                <tr key={i} className="border-b border-gray-50 hover:bg-gray-50">
                  <td className="py-2 pr-4 font-medium text-gray-700">{row.date}</td>
                  <td className="py-2 pr-4 text-right text-gray-600">{row.price_pp?.toFixed(1)}</td>
                  <td className="py-2 pr-4 text-right text-gray-600">{row.price_pe?.toFixed(1)}</td>
                  <td className="py-2 pr-4 text-right text-gray-600">{row.price_pvc?.toFixed(1)}</td>
                  <td className="py-2 pr-4 text-right text-gray-600">{row.price_brent?.toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 3: Thêm tab Nhập liệu vào App.jsx**

Trong `App.jsx`, thêm import:
```jsx
import DataEntry from './pages/DataEntry';
import { Database } from 'lucide-react';
```

Thêm state page option và nav button (tương tự intelligence):
```jsx
// Trong nav:
<button
  onClick={() => setCurrentPage('dataentry')}
  className={`px-2 md:px-4 py-2 rounded-lg font-medium text-xs flex items-center gap-1 md:gap-2 transition-all click-scale ${
    currentPage === 'dataentry'
      ? 'bg-white text-indigo-600 shadow-sm'
      : 'text-gray-500 hover:text-gray-900'
  }`}
>
  <Database className="h-3.5 w-3.5" />
  <span className="hidden sm:inline">{language === 'vi' ? 'Nhập liệu' : 'Data Entry'}</span>
</button>

// Trong page content:
{currentPage === 'dataentry' && <DataEntry language={language} />}
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/DataEntry.jsx frontend/src/App.jsx frontend/src/services/api.js && git commit -m "$(cat <<'EOF'
feat(frontend): add DataEntry page with manual form, Excel/CSV upload, and history table

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```
