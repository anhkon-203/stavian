# backend/app/api/alerts.py
import logging
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.schema import PriceAlert, AlertEvent, PriceData
from app.models.price_unified import AlertLog

logger = logging.getLogger(__name__)
router = APIRouter()

class AlertCreate(BaseModel):
    commodity: str          # 'pp', 'pe', 'pvc'
    alert_type: str         # 'above', 'below', 'change_pct'
    threshold_value: float
    label: Optional[str] = None

@router.get("")
def list_alerts(db: Session = Depends(get_db)):
    alerts = db.query(PriceAlert).filter(PriceAlert.is_active == True).all()
    unread_events = db.query(AlertEvent).filter(AlertEvent.is_read == False).count()
    return {
        "alerts": [
            {
                "id": a.id, "commodity": a.commodity, "alert_type": a.alert_type,
                "threshold_value": a.threshold_value, "label": a.label,
                "created_at": str(a.created_at)
            }
            for a in alerts
        ],
        "unread_count": unread_events
    }

@router.post("")
def create_alert(body: AlertCreate, db: Session = Depends(get_db)):
    if body.commodity.lower() not in ["pp", "pe", "pvc"]:
        raise HTTPException(status_code=400, detail="commodity phải là pp, pe hoặc pvc")
    if body.alert_type not in ["above", "below", "change_pct"]:
        raise HTTPException(status_code=400, detail="alert_type phải là above, below hoặc change_pct")

    alert = PriceAlert(
        commodity=body.commodity.lower(),
        alert_type=body.alert_type,
        threshold_value=body.threshold_value,
        label=body.label,
        created_at=datetime.utcnow()
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return {"id": alert.id, "message": "Alert đã được tạo"}

@router.delete("/{alert_id}")
def delete_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = db.query(PriceAlert).filter(PriceAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert không tồn tại")
    alert.is_active = False
    db.commit()
    return {"message": "Alert đã bị xoá"}

@router.get("/events")
def get_alert_events(db: Session = Depends(get_db)):
    events = db.query(AlertEvent).order_by(AlertEvent.triggered_at.desc()).limit(20).all()
    return [
        {
            "id": e.id, "alert_id": e.alert_id, "commodity": e.commodity,
            "message": e.message, "price_at_trigger": e.price_at_trigger,
            "triggered_at": str(e.triggered_at), "is_read": e.is_read
        }
        for e in events
    ]

@router.post("/events/{event_id}/read")
def mark_event_read(event_id: int, db: Session = Depends(get_db)):
    event = db.query(AlertEvent).filter(AlertEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event không tồn tại")
    event.is_read = True
    db.commit()
    return {"message": "Đã đánh dấu đã đọc"}

@router.post("/mark-all-read")
def mark_all_read(db: Session = Depends(get_db)):
    db.query(AlertEvent).filter(AlertEvent.is_read == False).update({"is_read": True})
    db.commit()
    return {"message": "Đã đánh dấu tất cả đã đọc"}

@router.post("/check")
def check_alerts(db: Session = Depends(get_db)):
    """
    Kiểm tra tất cả active alerts dựa vào giá mới nhất.
    Gọi sau khi nhập liệu mới. Tạo AlertEvent khi trigger.
    """
    latest = db.query(PriceData).order_by(PriceData.date.desc()).first()
    if not latest:
        return {"triggered": 0}

    # Lấy giá 7 ngày trước để tính % thay đổi
    week_ago = db.query(PriceData).order_by(PriceData.date.desc()).offset(7).first()

    price_map = {
        "pp": latest.price_pp,
        "pe": latest.price_pe,
        "pvc": getattr(latest, "price_pvc", 0.0) or 0.0,
    }
    old_price_map = {}
    if week_ago:
        old_price_map = {
            "pp": week_ago.price_pp,
            "pe": week_ago.price_pe,
            "pvc": getattr(week_ago, "price_pvc", 0.0) or 0.0,
        }

    alerts = db.query(PriceAlert).filter(PriceAlert.is_active == True).all()
    triggered_count = 0

    for alert in alerts:
        current = price_map.get(alert.commodity, 0.0)
        if current == 0.0:
            continue

        fired = False
        message = ""

        if alert.alert_type == "above" and current > alert.threshold_value:
            fired = True
            message = f"Giá {alert.commodity.upper()} ({current:.1f}) vượt ngưỡng {alert.threshold_value:.1f} USD/tấn"

        elif alert.alert_type == "below" and current < alert.threshold_value:
            fired = True
            message = f"Giá {alert.commodity.upper()} ({current:.1f}) dưới ngưỡng {alert.threshold_value:.1f} USD/tấn"

        elif alert.alert_type == "change_pct":
            old = old_price_map.get(alert.commodity, 0.0)
            if old and old > 0:
                change_pct = abs((current - old) / old * 100)
                if change_pct >= alert.threshold_value:
                    fired = True
                    direction = "tăng" if current > old else "giảm"
                    message = f"Giá {alert.commodity.upper()} {direction} {change_pct:.1f}% trong 7 ngày (ngưỡng: {alert.threshold_value:.1f}%)"

        if fired:
            # Tránh tạo trùng event cho cùng một thời điểm kích hoạt và alert_id
            # Lấy event gần nhất của alert này
            last_ev = db.query(AlertEvent).filter(
                AlertEvent.alert_id == alert.id
            ).order_by(AlertEvent.triggered_at.desc()).first()
            
            # Chỉ tạo event mới nếu tin nhắn hoặc giá kích hoạt khác nhau, hoặc cách nhau >1 ngày
            should_fire = True
            if last_ev:
                time_diff = (datetime.utcnow() - last_ev.triggered_at).total_seconds()
                if last_ev.message == message and time_diff < 86400:
                    should_fire = False
                    
            if should_fire:
                ev = AlertEvent(
                    alert_id=alert.id,
                    commodity=alert.commodity,
                    price_at_trigger=current,
                    message=message,
                    triggered_at=datetime.utcnow(),
                    is_read=False
                )
                db.add(ev)
                triggered_count += 1

    db.commit()
    return {"triggered": triggered_count}


# ─────────────────────────────────────────────
# Sprint 3 rebuild: alert_log table endpoints
# ─────────────────────────────────────────────

class AlertLogRow(BaseModel):
    id: int
    created_at: datetime
    alert_type: str
    severity: str
    target_commodity: Optional[str]
    target_country: Optional[str]
    target_basis: Optional[str]
    current_value: Optional[float]
    threshold_value: Optional[float]
    delta_pct: Optional[float]
    message: str
    acknowledged: bool
    acknowledged_at: Optional[datetime]

    class Config:
        from_attributes = True


@router.get("/from-log", response_model=dict)
def list_alert_log(
    acknowledged: Optional[bool] = Query(None, description="Filter by acknowledged status"),
    alert_type: Optional[str] = Query(None, description="e.g. price_change_pct, freight_change_pct"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """
    List recent alerts from the alert_log table (new unified alert log).
    This is polled by AlertPanel.jsx for real-time alerts.
    """
    q = db.query(AlertLog)
    if acknowledged is not None:
        q = q.filter(AlertLog.acknowledged == acknowledged)
    if alert_type:
        q = q.filter(AlertLog.alert_type == alert_type)

    total = q.count()
    rows = q.order_by(AlertLog.created_at.desc()).offset(offset).limit(limit).all()

    return {
        "total": total,
        "unread_count": db.query(AlertLog).filter(AlertLog.acknowledged == False).count(),
        "alerts": [AlertLogRow.model_validate(r).model_dump(mode="json") for r in rows],
    }


@router.post("/from-log/{alert_id}/acknowledge")
def acknowledge_alert_log(alert_id: int, db: Session = Depends(get_db)):
    """Acknowledge a single alert from alert_log."""
    alert = db.query(AlertLog).filter(AlertLog.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.acknowledged = True
    alert.acknowledged_at = datetime.utcnow()
    db.commit()
    return {"message": "Alert acknowledged"}


@router.post("/from-log/acknowledge-all")
def acknowledge_all_alert_log(db: Session = Depends(get_db)):
    """Acknowledge all alerts in alert_log."""
    db.query(AlertLog).filter(AlertLog.acknowledged == False).update({
        "acknowledged": True,
        "acknowledged_at": datetime.utcnow(),
    })
    db.commit()
    return {"message": "All alerts acknowledged"}

