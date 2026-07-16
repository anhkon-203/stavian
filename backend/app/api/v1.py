import os
import sys
import logging
from datetime import datetime, date, timedelta
from typing import Optional, List
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.core.database import get_db
from app.models.schema import PriceData, MarketEvent, PriceAlert
from app.models.price_unified import PriceUnified
from app.models.intelligence_schema import Hotspot, IntelligenceBrief, RawSignal
from app.services.intelligence.hotspot_tracker import run_hotspot_update
from app.services.intelligence.brief_generator import generate_daily_brief

logger = logging.getLogger(__name__)

router = APIRouter()

# -----------------------------------------------------------------------------
# PYDANTIC MODELS
# -----------------------------------------------------------------------------
class PriceSubscribeRequest(BaseModel):
    condition: str  # "above", "below", "change_pct"
    threshold: float
    notification_type: str = "email"
    active: bool = True

# -----------------------------------------------------------------------------
# ENDPOINTS
# -----------------------------------------------------------------------------

@router.get("/prices/latest")
def get_latest_prices(db: Session = Depends(get_db)):
    """
    Trả về giá PP giao ngay mới nhất theo các vùng chính (CFR SE Asia, FOB China, EXW Vietnam, FOB Middle East).
    """
    try:
        # Lấy giá PP Raffia từ PriceUnified
        regions_basis = [
            {"region": "Southeast Asia", "basis": "CFR SE Asia", "source": "icis"},
            {"region": "Northeast Asia", "basis": "CFR China Main Ports", "source": "icis"},
            {"region": "China", "basis": "FOB China", "source": "platt"},
            {"region": "Vietnam", "basis": "EXW Vietnam", "source": "internal"},
        ]
        
        result = []
        for idx, rb in enumerate(regions_basis):
            row = (
                db.query(PriceUnified)
                .filter(
                    PriceUnified.commodity.in_(["pp", "pp_raffia"]),
                    PriceUnified.basis == rb["basis"]
                )
                .order_by(PriceUnified.assess_date.desc())
                .first()
            )
            
            if row:
                # Tính change_pct 7d
                prev_row = (
                    db.query(PriceUnified)
                    .filter(
                        PriceUnified.commodity.in_(["pp", "pp_raffia"]),
                        PriceUnified.basis == rb["basis"],
                        PriceUnified.assess_date <= row.assess_date - timedelta(days=7)
                    )
                    .order_by(PriceUnified.assess_date.desc())
                    .first()
                )
                change_pct = 0.0
                if prev_row and prev_row.price_mid and prev_row.price_mid > 0:
                    change_pct = round(((row.price_mid - prev_row.price_mid) / prev_row.price_mid) * 100, 2)
                
                result.append({
                    "id": row.id,
                    "region": rb["region"],
                    "basis": rb["basis"],
                    "price": row.price_mid or ((row.price_low + row.price_high) / 2 if row.price_low and row.price_high else 1000.0),
                    "price_low": row.price_low or (row.price_mid * 0.98 if row.price_mid else 980.0),
                    "price_high": row.price_high or (row.price_mid * 1.02 if row.price_mid else 1020.0),
                    "change_pct": change_pct,
                    "source": row.source,
                    "date": row.assess_date.strftime("%Y-%m-%d")
                })
            else:
                # Mock data fallback nếu DB trống
                mock_prices = {
                    "CFR SE Asia": 1050.0,
                    "CFR China Main Ports": 980.0,
                    "FOB China": 960.0,
                    "EXW Vietnam": 1080.0
                }
                price = mock_prices.get(rb["basis"], 1000.0)
                result.append({
                    "id": idx + 1,
                    "region": rb["region"],
                    "basis": rb["basis"],
                    "price": price,
                    "price_low": price - 15.0,
                    "price_high": price + 15.0,
                    "change_pct": round(1.2 - idx * 0.5, 2),
                    "source": rb["source"],
                    "date": date.today().strftime("%Y-%m-%d")
                })
        return result
    except Exception as e:
        logger.error(f"Error fetching latest PP prices: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/prices/history")
def get_price_history(db: Session = Depends(get_db), days: int = Query(default=60, ge=7, le=365)):
    """
    Trả về chuỗi thời gian lịch sử giá PP CFR SE Asia, FOB China, EXW Vietnam.
    """
    try:
        start_date = date.today() - timedelta(days=days)
        # Lấy từ PriceData để có chuỗi lịch sử liên tục
        history_rows = (
            db.query(PriceData)
            .filter(PriceData.date >= start_date)
            .order_by(PriceData.date.asc())
            .all()
        )
        
        result = []
        for row in history_rows:
            # Ở đây ta dùng price_pp làm gốc và mock thêm các biến vùng CFR, FOB để vẽ biểu đồ
            pp_price = row.price_pp or 1000.0
            result.append({
                "date": row.date.strftime("%Y-%m-%d"),
                "CFR SE Asia": round(pp_price, 2),
                "FOB China": round(pp_price * 0.92, 2),
                "EXW Vietnam": round(pp_price * 1.03, 2)
            })
            
        # Nếu DB trống, sinh chuỗi mock data
        if not result:
            for i in range(days):
                d = start_date + timedelta(days=i)
                base = 1000.0 + (i * 1.5) - (i * i * 0.01)
                result.append({
                    "date": d.strftime("%Y-%m-%d"),
                    "CFR SE Asia": round(base, 2),
                    "FOB China": round(base * 0.92, 2),
                    "EXW Vietnam": round(base * 1.03, 2)
                })
        return result
    except Exception as e:
        logger.error(f"Error fetching price history: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/prices/spread")
def get_price_spread(db: Session = Depends(get_db)):
    """
    Tính arbitrage spread giữa các vùng chính và đề xuất cơ hội.
    """
    try:
        # CFR SE Asia vs FOB China
        latest_prices = get_latest_prices(db)
        prices_dict = {p["basis"]: p["price"] for p in latest_prices}
        
        se_asia = prices_dict.get("CFR SE Asia", 1050.0)
        china = prices_dict.get("FOB China", 960.0)
        vietnam = prices_dict.get("EXW Vietnam", 1080.0)
        
        # Giả định cước tàu (freight) trung bình
        freight_china_to_se = 45.0
        freight_vn_to_se = 25.0
        
        spreads = [
            {
                "route": "China -> Southeast Asia",
                "source_price": china,
                "dest_price": se_asia,
                "freight": freight_china_to_se,
                "spread": round(se_asia - china - freight_china_to_se, 2),
                "arbitrage_possible": (se_asia - china - freight_china_to_se) > 10.0
            },
            {
                "route": "Vietnam -> Southeast Asia",
                "source_price": vietnam * 0.92,  # FOB equivalent
                "dest_price": se_asia,
                "freight": freight_vn_to_se,
                "spread": round(se_asia - (vietnam * 0.92) - freight_vn_to_se, 2),
                "arbitrage_possible": (se_asia - (vietnam * 0.92) - freight_vn_to_se) > 10.0
            }
        ]
        return spreads
    except Exception as e:
        logger.error(f"Error calculating price spread: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/signals/hotspots")
def get_signals_hotspots(db: Session = Depends(get_db)):
    """
    Lấy danh sách điểm nóng thị trường ảnh hưởng logistics PP.
    """
    try:
        hotspots = db.query(Hotspot).all()
        if not hotspots:
            # Trigger update/seed
            run_hotspot_update()
            hotspots = db.query(Hotspot).all()
            
        result = []
        for h in hotspots:
            # Lọc chỉ lấy các hotspots ảnh hưởng PP
            affected = h.affected_commodities
            if not affected or "pp" in [c.lower() for c in affected] or "all" in [c.lower() for c in affected]:
                result.append({
                    "id": h.id,
                    "name": h.name,
                    "display_name": h.display_name,
                    "region": h.region,
                    "status": h.status,
                    "risk_level": h.risk_level,
                    "disruption_score": h.disruption_score,
                    "transit_change_pct": h.transit_change_pct,
                    "current_headline": h.current_headline
                })
        return result
    except Exception as e:
        logger.error(f"Error fetching hotspots: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/signals/events")
def get_signals_events(db: Session = Depends(get_db), limit: int = 15):
    """
    Lấy các sự kiện thị trường gần đây ảnh hưởng đến giá PP.
    """
    try:
        events = db.query(MarketEvent).order_by(MarketEvent.event_date.desc()).all()
        result = []
        for ev in events:
            # Lọc commodity ảnh hưởng PP
            commodity_list = ev.commodity
            if isinstance(commodity_list, str):
                import json
                try:
                    commodity_list = json.loads(commodity_list)
                except Exception:
                    commodity_list = [commodity_list]
            if not commodity_list:
                commodity_list = []
            
            commodity_list = [c.lower() for c in commodity_list]
            if "pp" in commodity_list or "all" in commodity_list or not commodity_list:
                result.append({
                    "id": ev.id,
                    "date": ev.event_date.strftime("%Y-%m-%d") if isinstance(ev.event_date, (date, datetime)) else str(ev.event_date),
                    "event_type": ev.event_type,
                    "severity": getattr(ev, "severity", 0.5),
                    "impact": "bullish" if ev.direction == "bullish_price" else "bearish" if ev.direction == "bearish_price" else "neutral",
                    "summary": ev.summary,
                    "source": ev.source
                })
                if len(result) >= limit:
                    break
        return result
    except Exception as e:
        logger.error(f"Error fetching market events: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/intelligence/brief")
def get_intelligence_brief(db: Session = Depends(get_db)):
    """
    Lấy Daily AI Market Brief gần nhất cho nhựa PP.
    """
    try:
        brief = db.query(IntelligenceBrief).order_by(IntelligenceBrief.created_at.desc()).first()
        if not brief:
            generate_daily_brief()
            brief = db.query(IntelligenceBrief).order_by(IntelligenceBrief.created_at.desc()).first()
            
        if brief:
            return {
                "id": brief.id,
                "date": brief.brief_date.strftime("%Y-%m-%d") if isinstance(brief.brief_date, (date, datetime)) else str(brief.brief_date),
                "summary": brief.summary_vi,
                "bullish_signals": brief.bullish_signals,
                "bearish_signals": brief.bearish_signals,
                "recommendation": brief.recommendation_vi
            }
        return {
            "id": 1,
            "date": date.today().strftime("%Y-%m-%d"),
            "summary": "Thị trường nhựa PP tuần này giao dịch ổn định, giá duy trì đi ngang. Nhu cầu tiêu thụ hạ nguồn ở mức trung bình.",
            "bullish_signals": ["Giá dầu thô Brent tăng nhẹ hỗ trợ chi phí đầu vào.", "Nguồn cung thắt chặt tại Trung Đông do lịch bảo dưỡng."],
            "bearish_signals": ["Nhu cầu yếu từ thị trường Châu Âu.", "Chi phí logistics đường biển có xu hướng giảm."],
            "recommendation": "Khuyến nghị người mua duy trì mức tồn kho an toàn và mua vào theo nhu cầu thực tế."
        }
    except Exception as e:
        logger.error(f"Error fetching daily brief: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/intelligence/news")
def get_intelligence_news(db: Session = Depends(get_db), limit: int = 10):
    """
    Lấy tin tức thị trường PP tổng hợp.
    """
    try:
        signals = db.query(RawSignal).order_by(RawSignal.fetched_at.desc()).limit(limit).all()
        result = []
        for s in signals:
            result.append({
                "id": s.id,
                "headline": s.headline,
                "content": s.content,
                "source_url": s.source_url,
                "fetched_at": s.fetched_at.strftime("%Y-%m-%d %H:%M:%S")
            })
        return result
    except Exception as e:
        logger.error(f"Error fetching intelligence news: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/alerts/subscribe")
def post_subscribe_alert(request: PriceSubscribeRequest, db: Session = Depends(get_db)):
    """
    Đăng ký cảnh báo giá PP.
    """
    try:
        # Insert cảnh báo mới vào database
        alert = PriceAlert(
            commodity="pp",
            condition_type=request.condition,
            threshold=request.threshold,
            email_notification=request.notification_type == "email",
            active=request.active
        )
        db.add(alert)
        db.commit()
        return {"status": "success", "alert_id": alert.id}
    except Exception as e:
        logger.error(f"Error creating alert subscription: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/alerts/config")
def get_alerts_config(db: Session = Depends(get_db)):
    """
    Lấy cấu hình cảnh báo giá PP hiện tại.
    """
    try:
        alerts = db.query(PriceAlert).filter(PriceAlert.commodity == "pp").all()
        result = []
        for a in alerts:
            result.append({
                "id": a.id,
                "condition": a.condition_type,
                "threshold": a.threshold,
                "notification_type": "email" if a.email_notification else "none",
                "active": a.active
            })
        return result
    except Exception as e:
        logger.error(f"Error fetching alert configs: {e}")
        raise HTTPException(status_code=500, detail=str(e))
