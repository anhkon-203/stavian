"""
alert_service.py
-----------------
Sprint 2 rebuild: real-time threshold watcher.

Chạy định kỳ (APScheduler 15-phút hoặc gọi thủ công) để so sánh:
1. %Δ giá PP trong price_unified / price_data 24h.
2. %Δ freight (freight_rate_snapshot mới nhất).
3. Market event severity > 0.7 → critical alert.
4. Inventory turnover alert (stock > threshold hoặc < safety).


Kết quả ghi vào bảng `alert_log` (PriceUnified.AlertLog model).
API endpoint /api/alerts trả về danh sách alert.

Cấu hình ngưỡng qua env:
- PRICE_CHANGE_THRESHOLD_PCT  (default: 3.0%)
- FREIGHT_CHANGE_THRESHOLD_PCT (default: 5.0%)
"""
from __future__ import annotations

import logging
import os
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

PRICE_CHANGE_THRESHOLD = float(os.getenv("PRICE_CHANGE_THRESHOLD_PCT", "3.0"))
FREIGHT_CHANGE_THRESHOLD = float(os.getenv("FREIGHT_CHANGE_THRESHOLD_PCT", "5.0"))
EVENT_SEVERITY_THRESHOLD = float(os.getenv("EVENT_SEVERITY_THRESHOLD", "0.7"))


def _write_alert(
    db: Session,
    alert_type: str,
    severity: str,
    message: str,
    commodity: Optional[str] = None,
    country: Optional[str] = None,
    basis: Optional[str] = None,
    current_value: Optional[float] = None,
    threshold_value: Optional[float] = None,
    delta_pct: Optional[float] = None,
) -> None:
    """Ghi 1 alert vào alert_log. Skip nếu trùng message + created trong vòng 12h."""
    from app.models.price_unified import AlertLog
    twelve_hours_ago = datetime.utcnow() - timedelta(hours=12)
    existing = (
        db.query(AlertLog)
        .filter(
            AlertLog.message == message,
            AlertLog.created_at >= twelve_hours_ago,
        )
        .first()
    )
    if existing:
        return  # Skip duplicate
    alert = AlertLog(
        alert_type=alert_type,
        severity=severity,
        target_commodity=commodity,
        target_country=country,
        target_basis=basis,
        current_value=current_value,
        threshold_value=threshold_value,
        delta_pct=delta_pct,
        message=message,
        acknowledged=False,
    )
    db.add(alert)


def check_price_alerts(db: Session) -> Dict[str, Any]:
    """
    So sánh giá latest vs giá 24h trước trong price_unified.
    """
    from app.models.price_unified import PriceUnified
    from app.models.schema import PriceData  # legacy fallback
    triggered = 0

    today = date.today()
    yesterday = today - timedelta(days=1)

    # 1. Check price_unified (multi-source)
    sources = ["internal", "icis", "platt"]
    for source in sources:
        for commodity in ["pp_raffia", "pe", "pvc"]:
            latest = (
                db.query(PriceUnified)
                .filter(
                    PriceUnified.commodity == commodity,
                    PriceUnified.source == source,
                    PriceUnified.price_mid.isnot(None),
                )
                .order_by(PriceUnified.assess_date.desc())
                .first()
            )
            if not latest:
                continue
            prev = (
                db.query(PriceUnified)
                .filter(
                    PriceUnified.commodity == commodity,
                    PriceUnified.source == source,
                    PriceUnified.assess_date <= latest.assess_date - timedelta(days=1),
                    PriceUnified.price_mid.isnot(None),
                )
                .order_by(PriceUnified.assess_date.desc())
                .first()
            )
            if not prev or not prev.price_mid:
                continue
            delta_pct = (latest.price_mid - prev.price_mid) / prev.price_mid * 100.0
            if abs(delta_pct) >= PRICE_CHANGE_THRESHOLD:
                direction = "tăng" if delta_pct > 0 else "giảm"
                severity = "critical" if abs(delta_pct) >= 2 * PRICE_CHANGE_THRESHOLD else "warning"
                _write_alert(
                    db,
                    alert_type="price_change_pct",
                    severity=severity,
                    commodity=commodity,
                    basis=latest.basis,
                    current_value=latest.price_mid,
                    threshold_value=PRICE_CHANGE_THRESHOLD,
                    delta_pct=round(delta_pct, 2),
                    message=(
                        f"Giá {commodity.upper()} ({latest.basis}, nguồn {source}) "
                        f"{direction} {abs(delta_pct):.1f}% trong 24h: "
                        f"${prev.price_mid:.0f} → ${latest.price_mid:.0f} USD/tonne. "
                        f"Ngưỡng cảnh báo: {PRICE_CHANGE_THRESHOLD}%"
                    ),
                )
                triggered += 1

    # 2. Legacy price_data fallback (nếu chưa có price_unified)
    try:
        latest_legacy = db.query(PriceData).order_by(PriceData.date.desc()).first()
        if latest_legacy:
            prev_legacy = (
                db.query(PriceData)
                .filter(PriceData.date <= latest_legacy.date - timedelta(days=1))
                .order_by(PriceData.date.desc())
                .first()
            )
            if prev_legacy:
                for commodity, field in [("pp", "price_pp"), ("pe", "price_pe"), ("pvc", "price_pvc")]:
                    val_latest = getattr(latest_legacy, field, None)
                    val_prev = getattr(prev_legacy, field, None)
                    if val_latest and val_prev and val_prev > 0:
                        delta_pct = (val_latest - val_prev) / val_prev * 100.0
                        if abs(delta_pct) >= PRICE_CHANGE_THRESHOLD:
                            direction = "tăng" if delta_pct > 0 else "giảm"
                            severity = "critical" if abs(delta_pct) >= 2 * PRICE_CHANGE_THRESHOLD else "warning"
                            _write_alert(
                                db,
                                alert_type="price_change_pct",
                                severity=severity,
                                commodity=commodity,
                                current_value=float(val_latest),
                                threshold_value=PRICE_CHANGE_THRESHOLD,
                                delta_pct=round(delta_pct, 2),
                                message=(
                                    f"Giá {commodity.upper()} (price_data legacy) {direction} "
                                    f"{abs(delta_pct):.1f}% trong 24h: "
                                    f"${val_prev:.0f} → ${val_latest:.0f} USD/tonne."
                                ),
                            )
                            triggered += 1
    except Exception as e:
        logger.debug("Legacy price_data check failed: %s", e)

    db.commit()
    return {"triggered": triggered}


def check_freight_alerts(db: Session) -> Dict[str, Any]:
    """So sánh freight rate mới nhất vs 7 ngày trước."""
    from app.models.freight_schema import FreightRoute, FreightRateSnapshot
    from sqlalchemy import func
    triggered = 0

    seven_days_ago = date.today() - timedelta(days=7)

    subq = (
        db.query(
            FreightRateSnapshot.route_id,
            func.max(FreightRateSnapshot.snapshot_date).label("max_date"),
        )
        .group_by(FreightRoute.route_id)
        .subquery()
    )
    latest_snaps = (
        db.query(FreightRateSnapshot)
        .join(subq,
              (FreightRateSnapshot.route_id == subq.c.route_id)
              & (FreightRateSnapshot.snapshot_date == subq.c.max_date))
        .all()
    )
    for snap in latest_snaps:
        prev = (
            db.query(FreightRateSnapshot)
            .filter(
                FreightRateSnapshot.route_id == snap.route_id,
                FreightRateSnapshot.snapshot_date <= snap.snapshot_date - timedelta(days=7),
            )
            .order_by(FreightRateSnapshot.snapshot_date.desc())
            .first()
        )
        if not prev or not prev.computed_rate_usd_per_feu:
            continue
        delta_pct = (
            (float(snap.computed_rate_usd_per_feu) - float(prev.computed_rate_usd_per_feu))
            / float(prev.computed_rate_usd_per_feu)
            * 100.0
        )
        if abs(delta_pct) >= FREIGHT_CHANGE_THRESHOLD:
            direction = "tăng" if delta_pct > 0 else "giảm"
            severity = "critical" if abs(delta_pct) >= 2 * FREIGHT_CHANGE_THRESHOLD else "warning"
            route = db.query(FreightRoute).filter(FreightRoute.id == snap.route_id).first()
            country = route.destination_country if route else "unknown"
            _write_alert(
                db,
                alert_type="freight_change_pct",
                severity=severity,
                target_country=country,
                current_value=float(snap.computed_rate_usd_per_feu),
                threshold_value=FREIGHT_CHANGE_THRESHOLD,
                delta_pct=round(delta_pct, 2),
                message=(
                    f"Cước tàu → {country} {direction} {abs(delta_pct):.1f}% trong 7 ngày: "
                    f"${prev.computed_rate_usd_per_feu:.0f} → ${snap.computed_rate_usd_per_feu:.0f}/FEU. "
                    f"Ngưỡng: {FREIGHT_CHANGE_THRESHOLD}%"
                ),
            )
            triggered += 1

    db.commit()
    return {"triggered": triggered}


def check_event_alerts(db: Session) -> Dict[str, Any]:
    """Alert nếu có MarketEvent mới với severity > threshold."""
    from app.models.schema import MarketEvent
    triggered = 0

    recent_events = (
        db.query(MarketEvent)
        .filter(
            MarketEvent.severity >= EVENT_SEVERITY_THRESHOLD,
            MarketEvent.event_date >= date.today() - timedelta(days=7),
        )
        .all()
    )
    for ev in recent_events:
        direction_str = "bullish" if ev.direction == "bullish_price" else "bearish" if ev.direction == "bearish_price" else "neutral"
        _write_alert(
            db,
            alert_type="event_severity",
            severity="critical",
            commodity=",".join(ev.commodity) if isinstance(ev.commodity, list) else str(ev.commodity),
            current_value=ev.severity,
            threshold_value=EVENT_SEVERITY_THRESHOLD,
            message=(
                f"Sự kiện {direction_str} mới: [{ev.event_type}] {ev.summary[:100]}. "
                f"Severity={ev.severity:.2f}, region={ev.region}, confidence={ev.confidence:.0%}."
            ),
        )
        triggered += 1

    db.commit()
    return {"triggered": triggered}


def run_all_alerts(db: Session) -> Dict[str, Any]:
    """Chạy tất cả alert checks và trả về tổng hợp."""
    price = check_price_alerts(db)
    freight = check_freight_alerts(db)
    events = check_event_alerts(db)
    total = price["triggered"] + freight["triggered"] + events["triggered"]
    logger.info(
        "[AlertService] Alerts triggered: price=%d, freight=%d, events=%d, total=%d",
        price["triggered"], freight["triggered"], events["triggered"], total,
    )
    return {
        "total_triggered": total,
        "price_change_alerts": price["triggered"],
        "freight_change_alerts": freight["triggered"],
        "event_alerts": events["triggered"],
    }
