from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session
from datetime import date
from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel
import io
import csv
import datetime

from app.core.database import get_db
from app.models.schema import PriceData

router = APIRouter()

class PriceDataInput(BaseModel):
    date: str  # format: YYYY-MM-DD
    price_pp: Optional[float] = None
    price_pe: Optional[float] = None
    price_pvc: Optional[float] = None
    price_brent: Optional[float] = None
    price_naphtha: Optional[float] = None
    freight_index: Optional[float] = None
    usd_vnd: Optional[float] = None
    usd_cny: Optional[float] = None
    price_resin_idx: Optional[float] = None

@router.get("/prices", response_model=List[Dict[str, Any]])
def get_prices(
    start_date: Optional[date] = Query(None, description="Start date in YYYY-MM-DD format"),
    end_date: Optional[date] = Query(None, description="End date in YYYY-MM-DD format"),
    commodity: Optional[str] = Query(None, description="Commodity type: 'pp', 'pe' or empty for both"),
    limit: Optional[int] = Query(None, description="Giới hạn số dòng trả về"),
    db: Session = Depends(get_db)
):
    query = db.query(PriceData)

    if start_date:
        query = query.filter(PriceData.date >= start_date)
    if end_date:
        query = query.filter(PriceData.date <= end_date)

    if limit:
        query = query.order_by(PriceData.date.desc()).limit(limit)
    else:
        query = query.order_by(PriceData.date)
    results = query.all()

    response_data = []
    for row in results:
        record = {
            "id": row.id,
            "date": row.date.strftime("%Y-%m-%d") if row.date else None,
            "price_brent": row.price_brent,
            "price_naphtha": row.price_naphtha,
            "freight_index": row.freight_index,
            "usd_vnd": row.usd_vnd,
            "usd_cny": row.usd_cny
        }

        # Filter commodity
        if commodity:
            comm_lower = commodity.lower()
            if comm_lower == "pp":
                record["price_pp"] = row.price_pp
            elif comm_lower == "pe":
                record["price_pe"] = row.price_pe
            elif comm_lower == "pvc":
                record["price_pvc"] = row.price_pvc
            else:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid commodity '{commodity}'. Supported values are 'pp', 'pe', or 'pvc'."
                )
        else:
            record["price_pp"] = row.price_pp
            record["price_pe"] = row.price_pe

        response_data.append(record)

    return response_data

@router.get("/overview")
def get_overview(db: Session = Depends(get_db)):
    recent = db.query(PriceData).order_by(PriceData.date.desc()).limit(35).all()
    if not recent:
        raise HTTPException(status_code=404, detail="No price data found")

    latest = recent[0]

    def build_commodity(commodity_code, label):
        price_col = f"price_{commodity_code.lower()}"
        current_price = getattr(latest, price_col) or 0.0
        
        idx_7d = min(7, len(recent) - 1)
        row_7d = recent[idx_7d]
        price_7d = getattr(row_7d, price_col) or current_price

        idx_30d = min(30, len(recent) - 1)
        row_30d = recent[idx_30d]
        price_30d = getattr(row_30d, price_col) or current_price

        # Brent 7d trend
        current_brent = latest.price_brent or 0.0
        brent_7d = row_7d.price_brent or current_brent

        # Freight 7d trend
        current_freight = latest.freight_index or 0.0
        freight_7d = row_7d.freight_index or current_freight

        # Calculate percent changes
        m_7d = ((current_price - price_7d) / price_7d * 100) if price_7d > 0 else 0.0
        m_30d = ((current_price - price_30d) / price_30d * 100) if price_30d > 0 else 0.0
        b_7d = ((current_brent - brent_7d) / brent_7d * 100) if brent_7d > 0 else 0.0
        f_7d = ((current_freight - freight_7d) / freight_7d * 100) if freight_7d > 0 else 0.0

        # Weights based on commodity properties (momentum short/medium, oil trend, freight trend)
        if commodity_code.lower() == "pp":
            w_m7, w_m30, w_b7, w_f7 = 0.4, 0.2, 0.3, 0.1
        elif commodity_code.lower() == "pe":
            w_m7, w_m30, w_b7, w_f7 = 0.4, 0.2, 0.35, 0.05
        else: # pvc
            w_m7, w_m30, w_b7, w_f7 = 0.3, 0.2, 0.15, 0.35

        score = w_m7 * m_7d + w_m30 * m_30d + w_b7 * b_7d + w_f7 * f_7d
        signal = "Bullish" if score > 0.5 else "Bearish" if score < -0.5 else "Neutral"

        return {
            "price": round(current_price, 2),
            "change_7d_pct": round(m_7d, 2),
            "signal": signal,
            "label": label
        }

    return {
        "date": str(latest.date),
        "pp": build_commodity("pp", "PP"),
        "pe": build_commodity("pe", "PE"),
        "pvc": build_commodity("pvc", "PVC"),
        "brent": latest.price_brent,
        "freight": latest.freight_index,
    }

@router.post("/prices")
def upsert_price(payload: PriceDataInput, db: Session = Depends(get_db)):
    try:
        d = datetime.date.fromisoformat(payload.date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format, use YYYY-MM-DD")

    if d > datetime.date.today():
        raise HTTPException(status_code=400, detail="Date cannot be in the future")

    existing = db.query(PriceData).filter(PriceData.date == d).first()
    if existing:
        # Update only provided fields
        for field in ["price_pp", "price_pe", "price_pvc", "price_brent", "price_naphtha",
                      "freight_index", "usd_vnd", "usd_cny", "price_resin_idx"]:
            val = getattr(payload, field)
            if val is not None:
                setattr(existing, field, val)
        db.commit()
        db.refresh(existing)
        # Clear forecast caches
        try:
            from app.api.forecast import clear_predict_cache
            clear_predict_cache()
            from app.services.forecasting.ensemble import _FORECAST_CACHE
            _FORECAST_CACHE.clear()
        except Exception:
            pass
        # Call check alerts
        try:
            from app.api.alerts import check_alerts
            check_alerts(db)
        except Exception as e:
            import logging
            logging.getLogger(__name__).error(f"Failed to check alerts after price update: {e}")
        return {"status": "updated", "date": str(existing.date)}
    else:
        new_record = PriceData(
            date=d,
            price_pp=payload.price_pp or 0.0,
            price_pe=payload.price_pe or 0.0,
            price_pvc=payload.price_pvc or 0.0,
            price_brent=payload.price_brent or 0.0,
            price_naphtha=payload.price_naphtha or 0.0,
            freight_index=payload.freight_index or 0.0,
            usd_vnd=payload.usd_vnd or 0.0,
            usd_cny=payload.usd_cny or 0.0,
            price_resin_idx=payload.price_resin_idx or 0.0,
        )
        db.add(new_record)
        db.commit()
        db.refresh(new_record)
        # Clear forecast caches
        try:
            from app.api.forecast import clear_predict_cache
            clear_predict_cache()
            from app.services.forecasting.ensemble import _FORECAST_CACHE
            _FORECAST_CACHE.clear()
        except Exception:
            pass
        # Call check alerts
        try:
            from app.api.alerts import check_alerts
            check_alerts(db)
        except Exception as e:
            import logging
            logging.getLogger(__name__).error(f"Failed to check alerts after price creation: {e}")
        return {"status": "created", "date": str(new_record.date)}

@router.post("/upload")
async def upload_price_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """
    Accept CSV or Excel file with columns: date, price_pp, price_pe, price_pvc,
    price_brent, price_naphtha, freight_index, usd_vnd, usd_cny, price_resin_idx
    Upserts each row into the database.
    """
    filename = file.filename.lower()
    # 10MB limit
    MAX_FILE_SIZE = 10 * 1024 * 1024
    if file.size and file.size > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File size exceeds 10MB limit")
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File size exceeds 10MB limit")

    rows = []

    if filename.endswith('.csv'):
        text = content.decode('utf-8-sig')
        reader = csv.DictReader(io.StringIO(text))
        rows = list(reader)
    elif filename.endswith('.xlsx') or filename.endswith('.xls'):
        try:
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(content))
            ws = wb.active
            headers = [str(cell.value).strip() if cell.value else '' for cell in ws[1]]
            for row in ws.iter_rows(min_row=2, values_only=True):
                row_dict = {headers[i]: (str(v).strip() if v is not None else '') for i, v in enumerate(row)}
                rows.append(row_dict)
        except ImportError:
            raise HTTPException(status_code=400, detail="openpyxl not installed for Excel support")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Could not read Excel file: {str(e)}")
    else:
        raise HTTPException(status_code=400, detail="Only CSV and Excel (.xlsx/.xls) files are supported")

    if not rows:
        return {"inserted": 0, "updated": 0, "errors": ["File is empty or has no data rows"]}

    # Validate that 'date' column exists
    if rows and 'date' not in rows[0]:
        available = list(rows[0].keys())
        raise HTTPException(
            status_code=400,
            detail=f"Missing required 'date' column. Found columns: {available}"
        )

    inserted = 0
    updated = 0
    errors = []

    for i, row in enumerate(rows):
        try:
            date_str = row.get('date', '').strip()
            if not date_str:
                continue
            d = datetime.date.fromisoformat(date_str)
            if d > datetime.date.today():
                errors.append(f"Row {i+2}: Date {date_str} cannot be in the future")
                continue

            def parse_float(val):
                if val is None or str(val).strip() == '':
                    return None
                try:
                    return float(str(val).replace(',', ''))
                except ValueError:
                    return None

            existing = db.query(PriceData).filter(PriceData.date == d).first()
            fields = {
                "price_pp": parse_float(row.get("price_pp")),
                "price_pe": parse_float(row.get("price_pe")),
                "price_pvc": parse_float(row.get("price_pvc")),
                "price_brent": parse_float(row.get("price_brent")),
                "price_naphtha": parse_float(row.get("price_naphtha")),
                "freight_index": parse_float(row.get("freight_index")),
                "usd_vnd": parse_float(row.get("usd_vnd")),
                "usd_cny": parse_float(row.get("usd_cny")),
                "price_resin_idx": parse_float(row.get("price_resin_idx")),
            }
            if existing:
                for k, v in fields.items():
                    if v is not None:
                        setattr(existing, k, v)
                updated += 1
            else:
                new_r = PriceData(date=d, **{k: (v or 0.0) for k, v in fields.items()})
                db.add(new_r)
                inserted += 1
        except Exception as e:
            errors.append(f"Row {i+2}: {str(e)}")

    db.commit()
    # Clear forecast caches
    try:
        from app.api.forecast import clear_predict_cache
        clear_predict_cache()
        from app.services.forecasting.ensemble import _FORECAST_CACHE
        _FORECAST_CACHE.clear()
    except Exception:
        pass
    # Call check alerts after bulk upload
    try:
        from app.api.alerts import check_alerts
        check_alerts(db)
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"Failed to check alerts after bulk upload: {e}")
    return {"inserted": inserted, "updated": updated, "errors": errors}


@router.post("/sync")
def sync_market_data(db: Session = Depends(get_db)):
    """
    Trigger thủ công: fetch dữ liệu thị trường realtime (Brent, FX, Freight, Naphtha proxy)
    từ FRED API và yfinance, upsert vào DB cho ngày hôm nay.
    PP/PE/PVC không được cập nhật tự động (không có free API).
    """
    try:
        from app.services.market_data_fetcher import sync_today_market_data
        result = sync_today_market_data(db)

        # Sau khi có dữ liệu mới → invalidate forecast cache để TimesFM tính lại
        try:
            from app.api.forecast import clear_predict_cache
            clear_predict_cache()
            from app.services.forecasting.ensemble import _FORECAST_CACHE
            _FORECAST_CACHE.clear()
            import logging
            logging.getLogger(__name__).info("Forecast cache cleared after market data sync")
        except Exception:
            pass

        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Market data sync failed: {str(e)}")


@router.get("/sync-status")
def sync_status(db: Session = Depends(get_db)):
    """
    Trả về thông tin đồng bộ gần nhất: ngày có data, giá Brent, tỉ giá.
    """
    today = date.today()
    latest = db.query(PriceData).order_by(PriceData.date.desc()).first()
    if not latest:
        return {"synced": False, "message": "No data in database"}

    days_behind = (today - latest.date).days
    return {
        "synced": True,
        "last_date": str(latest.date),
        "days_behind": days_behind,
        "is_today": days_behind == 0,
        "brent": latest.price_brent,
        "usd_vnd": latest.usd_vnd,
        "usd_cny": latest.usd_cny,
        "freight_index": latest.freight_index,
    }


@router.get("/recent")
def get_recent_prices(
    limit: int = Query(20, ge=1, le=100, description="Số dòng gần đây"),
    db: Session = Depends(get_db)
):
    """
    Trả về N dòng giá gần đây nhất gồm TẤT CẢ commodities (PP, PE, PVC) + macro.
    Dùng cho trang DataEntry — "Dữ liệu gần đây".
    Kết quả sắp xếp giảm dần theo ngày.
    """
    from app.repositories.price_repository import PriceRepository
    repo = PriceRepository(db)
    rows = repo.get_recent(limit=limit)
    return [PriceRepository.to_dict(row) for row in rows]


@router.get("/export")
def export_price_data(
    format: Literal["excel", "pdf"] = Query("excel", description="Định dạng xuất: excel hoặc pdf"),
    commodity: str = Query("all", description="Mặt hàng: pp, pe, pvc, all"),
    days: int = Query(90, ge=7, le=365, description="Số ngày lịch sử"),
    db: Session = Depends(get_db)
):
    """
    Xuất báo cáo giá dưới dạng Excel (.xlsx) hoặc PDF có định dạng đẹp.
    Dùng cho nút Download Mẫu trong trang DataEntry và Intelligence.
    """
    from fastapi.responses import StreamingResponse
    from app.services.export_service import ExportService
    import io

    export_svc = ExportService(db)

    if commodity not in ("pp", "pe", "pvc", "all"):
        raise HTTPException(status_code=400, detail="commodity must be one of: pp, pe, pvc, all")

    try:
        if format == "excel":
            data = export_svc.generate_excel(commodity=commodity, days=days)
            filename = f"stavian_price_{commodity}_{days}d.xlsx"
            media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        else:
            data = export_svc.generate_pdf(commodity=commodity, days=days)
            filename = f"stavian_price_{commodity}_{days}d.pdf"
            media_type = "application/pdf"

        return StreamingResponse(
            io.BytesIO(data),
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"Export failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Export failed: {str(e)}")


@router.get("/market-snapshot")
def get_market_snapshot(db: Session = Depends(get_db)):
    """
    Trả về snapshot dữ liệu thị trường mới nhất kèm thông tin trích dẫn nguồn (Sources)
    và các tuyên bố miễn trừ trách nhiệm (Disclaimers).
    """
    latest = db.query(PriceData).order_by(PriceData.date.desc()).first()
    if not latest:
        raise HTTPException(status_code=404, detail="No market price data found")

    return {
        "date": latest.date.strftime("%Y-%m-%d") if latest.date else None,
        "values": {
            "price_brent": latest.price_brent,
            "price_naphtha": latest.price_naphtha,
            "price_pp": latest.price_pp,
            "price_pe": latest.price_pe,
            "price_pvc": latest.price_pvc,
            "freight_index": latest.freight_index,
            "usd_vnd": latest.usd_vnd,
            "usd_cny": latest.usd_cny
        },
        "sources": {
            "price_brent": "FRED (Federal Reserve Economic Data) - Series DCOILBRENTEU. Fallback: yfinance (BZ=F)",
            "price_naphtha": "FRED (Federal Reserve Economic Data) - Series WPU0551. Fallback: Brent proxy (Brent * 7.395)",
            "price_pp": "PP Raffia CFR FE Asia (Sample Excel Data).",
            "price_pe": "Sina Finance - Dalian Commodity Exchange (DCE) LLDPE Futures Main Contract (L0) as PE proxy. Converted from CNY to USD.",
            "price_pvc": "Sina Finance - Dalian Commodity Exchange (DCE) PVC Futures Main Contract (V0). Converted from CNY to USD.",
            "freight_index": "yfinance - Breakwave Dry Bulk Shipping ETF (BDRY) as Baltic Dry Index (BDI) proxy. Scaled x150 for USD/FEU benchmark.",
            "usd_vnd": "Exchange Rate API (open.er-api.com). Fallback: yfinance (USDVND=X)",
            "usd_cny": "Exchange Rate API (open.er-api.com). Fallback: yfinance (USDCNY=X)"
        },
        "disclaimers": {
            "resins": "Giá PP là giá CFR FE Asia thực tế được nhập khẩu từ dữ liệu Excel mẫu. Giá PE/PVC được lấy từ sàn giao dịch tương lai Đại Liên (DCE) nội địa Trung Quốc. Giá này phản ánh xu hướng tương lai nội địa TQ, KHONG phải giá spot CFR SE Asia thực tế (thường cao hơn 50-150 USD/tấn do premium nhập khẩu và chi phí logistics).",
            "freight": "Chỉ số cước vận tải được tính toán dựa trên mã chứng chỉ quỹ BDRY (theo dõi chỉ số Baltic Dry Index - cước tàu rời). Đây là chỉ số phản ánh xu hướng giá cước logistics toàn cầu, không phải báo giá FCL container trực tiếp của các hãng tàu lớn (Maersk, CMA CGM...).",
            "brent": "Dữ liệu Brent được đồng bộ trực tiếp từ Ngân hàng Dự trữ Liên bang St. Louis (FRED) với độ trễ từ 1-2 ngày làm việc.",
            "fx": "Tỷ giá hối đoái được cập nhật theo giờ hành chính thông qua dịch vụ API tỷ giá mở. Tỷ giá nội bộ giao dịch thực tế có thể chênh lệch nhẹ tùy thuộc ngân hàng liên kết."
        }
    }


