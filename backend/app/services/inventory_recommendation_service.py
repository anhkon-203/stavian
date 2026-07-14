from datetime import date, timedelta
from typing import Dict, Any, List, Optional
import logging
import math

from sqlalchemy.orm import Session

from app.models.sap_schema import Warehouse, Sku, InventoryLot, CustomerBid
from app.models.schema import MarketEvent
from app.repositories.sap_repository import (
    WarehouseRepository,
    SkuRepository,
    InventoryLotRepository,
    CustomerBidRepository,
)
from app.services.ddp_engine_service import get_ddp_recommendations
from app.services.forecasting.ensemble import get_ensemble_forecast

logger = logging.getLogger(__name__)


def check_demand_surge_signal(db: Session, commodity: str) -> bool:
    """
    Quét MarketEvent trong 7 ngày qua để kiểm tra xem có tín hiệu cầu tăng sắp tới không.
    """
    today = date.today()
    start_7d = today - timedelta(days=7)
    events = (
        db.query(MarketEvent)
        .filter(
            MarketEvent.event_date >= start_7d,
        )
        .all()
    )

    keywords = ["surge", "shortage", "demand increase", "supply disruption", "force majeure", "tightness"]
    for e in events:
        event_comms = [c.lower() for c in e.commodity] if isinstance(e.commodity, list) else []
        if not event_comms or not any(commodity.lower() in c for c in event_comms):
            continue

        text = (e.summary + " " + e.region).lower()
        if e.direction == "bullish_price" or any(kw in text for kw in keywords):
            return True

    return False


def _estimate_best_market_ddp(db: Session, warehouse_code: str, sku_code: str) -> Dict[str, Any]:
    ddp_recs = get_ddp_recommendations(db, warehouse_code=warehouse_code, sku_code=sku_code)
    best_market = None
    best_rec = None
    max_margin = -9999.0
    for lot_rec in ddp_recs:
        for rec in lot_rec.get("recommendations", []):
            if rec.get("margin", -9999.0) > max_margin:
                max_margin = float(rec.get("margin", -9999.0))
                best_market = rec.get("destination_country")
                best_rec = rec
    return {
        "best_market": best_market,
        "margin": max_margin if max_margin > -9999.0 else 0.0,
        "ddp": float(best_rec.get("ddp", 0.0)) if best_rec else 0.0,
        "target_price": float(best_rec.get("target_price", 0.0)) if best_rec else 0.0,
        "forecast_direction": best_rec.get("ai_forecast_direction") if best_rec else "stable",
        "forecast_trend": best_rec.get("ai_forecast_trend") if best_rec else "0%",
    }


def _build_timing_recommendation(
    db: Session,
    sku: Sku,
    warehouse: Warehouse,
    current_stock: float,
    effective_safety_stock: float,
    short_term_demand: float,
    has_demand_surge: bool,
    status: str,
) -> Dict[str, Any]:
    commodity = sku.commodity.lower()
    rationale = "Dự báo giá và biên lợi nhuận 30 ngày tới chưa đủ rõ ràng để xác định cửa sổ tối ưu."
    recommended_window_days = [0, 14]
    confidence = 0.55
    timing_action = "MONITOR"

    try:
        fc = get_ensemble_forecast(commodity, steps=30, db=db)
        forecast_prices = [float(p) for p in fc.get("forecast", []) if p is not None]
        if len(forecast_prices) < 5:
            raise ValueError("Forecast series too short")

        market_context = _estimate_best_market_ddp(db, warehouse.code, sku.sku_code)
        ddp = float(market_context.get("ddp") or 0.0)

        margins = [max(0.0, price - ddp) for price in forecast_prices]
        window_size = 7
        best_start = 0
        best_avg = sum(margins[:window_size]) / window_size
        for i in range(1, max(1, len(margins) - window_size + 1)):
            avg = sum(margins[i:i + window_size]) / window_size
            if avg > best_avg:
                best_avg = avg
                best_start = i

        recommended_window_days = [best_start, min(best_start + window_size - 1, len(forecast_prices) - 1)]
        confidence = round(min(0.95, 0.55 + (len(forecast_prices) / 30.0) * 0.15 + (0.15 if market_context.get("best_market") else 0.0)), 2)

        if status == "REPLENISH":
            timing_action = "REPLENISH_NOW"
            rationale = (
                f"Tồn kho {current_stock}T dưới ngưỡng an toàn {effective_safety_stock}T. "
                f"Nhu cầu ngắn hạn ước {short_term_demand}T, nên cần bổ sung hàng sớm để tránh thiếu hàng."
            )
        elif has_demand_surge:
            if current_stock > effective_safety_stock:
                timing_action = "SELL_NOW"
                rationale = (
                    f"Tín hiệu cầu tăng đang mạnh, tồn kho dư {current_stock - effective_safety_stock}T. "
                    f"Cửa sổ khuyến nghị: ngày {recommended_window_days[0]} đến {recommended_window_days[1]}. "
                    f"Nên xả hàng sớm để tận dụng biên lợi nhuận và phục vụ nhu cầu tăng đột biến."
                )
            else:
                timing_action = "HOLD_NOW"
                rationale = (
                    f"Có tín hiệu cầu tăng, nên khuyến nghị giữ hàng trong {recommended_window_days[1]} ngày tới. "
                    f"Cửa sổ tối ưu: ngày {recommended_window_days[0]} đến {recommended_window_days[1]}."
                )
        else:
            direction = (market_context.get("forecast_direction") or "stable").lower()
            if direction == "down" and current_stock > effective_safety_stock:
                timing_action = "SELL_NOW"
                rationale = (
                    f"Dự báo giá {commodity.upper()} giảm trong 30 ngày tới, trong khi tồn kho dư {current_stock - effective_safety_stock}T. "
                    f"Nên xả hàng sớm để khóa biên lợi nhuận hiện tại."
                )
            elif direction == "up":
                timing_action = f"HOLD_{recommended_window_days[0]}_{recommended_window_days[1]}D"
                rationale = (
                    f"Dự báo giá {commodity.upper()} tăng, tồn kho đang ở mức {current_stock}T. "
                    f"Cửa sổ tối ưu bán/xuất khẩu là ngày {recommended_window_days[0]} đến {recommended_window_days[1]}."
                )
            else:
                timing_action = f"HOLD_{recommended_window_days[0]}_{recommended_window_days[1]}D"
                rationale = (
                    f"Xu hướng giá trung tính, tồn kho ở mức {current_stock}T. "
                    f"Cửa sổ tối ưu được tính từ dự báo 30 ngày là ngày {recommended_window_days[0]} đến {recommended_window_days[1]}."
                )
    except Exception as exc:
        logger.debug("Timing recommendation failed for %s/%s: %s", warehouse.code, sku.sku_code, exc)
        if status == "REPLENISH":
            timing_action = "REPLENISH_NOW"
            rationale = "Tồn kho dưới ngưỡng an toàn, cần bổ sung hàng sớm."
        elif has_demand_surge and current_stock > effective_safety_stock:
            timing_action = "SELL_NOW"
            rationale = "Tín hiệu cầu tăng và tồn kho dư, nên xả hàng sớm."
        elif has_demand_surge:
            timing_action = "HOLD_NOW"
            rationale = "Tín hiệu cầu tăng, khuyến nghị giữ hàng ngắn hạn."

    return {
        "timing_action": timing_action,
        "recommended_window_days": recommended_window_days,
        "confidence": confidence,
        "rationale": rationale,
        "evidence": None,  # Phase 2 sẽ build; None giữ backward compat
    }


def get_inventory_recommendations(
    db: Session,
    warehouse_code: Optional[str] = None,
    sku_code: Optional[str] = None,
    safety_stock_threshold: float = 200.0,
) -> List[Dict[str, Any]]:
    """
    Tính toán các khuyến nghị tồn kho cho từng kho và SKU.
    """
    wh_repo = WarehouseRepository(db)
    sku_repo = SkuRepository(db)
    lot_repo = InventoryLotRepository(db)
    bid_repo = CustomerBidRepository(db)

    warehouses = wh_repo.list_all()
    if warehouse_code:
        warehouses = [w for w in warehouses if w.code == warehouse_code]

    skus = sku_repo.list_by_commodity()
    if sku_code:
        skus = [s for s in skus if s.sku_code == sku_code]

    results = []

    for wh in warehouses:
        for sku in skus:
            active_lots = (
                db.query(InventoryLot)
                .filter(
                    InventoryLot.warehouse_id == wh.id,
                    InventoryLot.sku_id == sku.id,
                    InventoryLot.status == "active",
                )
                .all()
            )
            current_stock = sum(float(lot.quantity_remaining_tons) for lot in active_lots)

            open_bids = (
                db.query(CustomerBid)
                .filter(
                    CustomerBid.sku_id == sku.id,
                    CustomerBid.status == "open",
                )
                .all()
            )
            short_term_demand = len(open_bids) * 50.0

            if current_stock == 0.0 and short_term_demand == 0.0:
                continue

            lead_time = 14.0
            z_service = 1.65
            sigma_demand = 30.0 if not open_bids else len(open_bids) * 12.0

            statistical_safety_stock = round(z_service * sigma_demand * math.sqrt(lead_time) / 10.0 + 80.0, 2)
            effective_safety_stock = max(safety_stock_threshold, statistical_safety_stock)

            has_demand_surge = check_demand_surge_signal(db, sku.commodity)

            status = "MONITOR"
            rec_action = "MONITOR"
            qty_sell = 0.0
            rec_market = None
            expected_margin = 0.0
            reason = "Tồn kho ổn định, tiếp tục theo dõi biến động thị trường."

            if has_demand_surge or (current_stock > 0 and current_stock < short_term_demand):
                status = "HOLD"
                rec_action = "HOLD"
                if has_demand_surge:
                    reason = f"Có tín hiệu cầu tăng/sôi động cho sản phẩm {sku.commodity.upper()} từ tin tức thị trường trong 7 ngày qua. Khuyến nghị giữ hàng."
                else:
                    reason = f"Lượng tồn kho thực tế ({current_stock}T) ít hơn khả năng bán ngắn hạn (nhu cầu bidding {short_term_demand}T). Khuyến nghị giữ hàng để tối ưu hóa."

            elif current_stock < effective_safety_stock:
                status = "REPLENISH"
                rec_action = "REPLENISH"
                reason = f"Tồn kho thực tế ({current_stock}T) thấp hơn ngưỡng an toàn hiệu dụng ({effective_safety_stock}T). Cần lên kế hoạch bổ sung hàng dự trữ."

            elif current_stock > effective_safety_stock:
                status = "SELL"
                rec_action = "SELL"
                qty_sell = current_stock - effective_safety_stock

                ddp_recs = get_ddp_recommendations(db, warehouse_code=wh.code, sku_code=sku.sku_code)
                best_market = None
                max_margin = -9999.0

                for lot_rec in ddp_recs:
                    for rec in lot_rec["recommendations"]:
                        if rec["margin"] > max_margin:
                            max_margin = rec["margin"]
                            best_market = rec["destination_country"]

                if best_market:
                    rec_market = best_market
                    expected_margin = max_margin
                    reason = f"Tồn kho thực tế ({current_stock}T) vượt ngưỡng an toàn hiệu dụng ({effective_safety_stock}T). Khuyến nghị xả bớt {qty_sell}T sang thị trường {best_market} để tối ưu hóa biên lợi nhuận khả thi (biên dự kiến: {max_margin} USD/tấn)."
                else:
                    reason = f"Tồn kho thực tế ({current_stock}T) vượt ngưỡng an toàn hiệu dụng ({effective_safety_stock}T). Đang tìm kiếm thị trường phù hợp."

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

            results.append({
                "warehouse_code": wh.code,
                "warehouse_name": wh.name,
                "sku_code": sku.sku_code,
                "commodity": sku.commodity,
                "current_stock": current_stock,
                "safety_stock": effective_safety_stock,
                "statistical_safety_stock": statistical_safety_stock,
                "short_term_demand": short_term_demand,
                "has_demand_surge_signal": has_demand_surge,
                "status": status,
                "recommendation": {
                    "action": rec_action,
                    "quantity_to_sell_tons": qty_sell,
                    "recommended_market": rec_market,
                    "expected_margin_usd_per_ton": expected_margin,
                    "reason": reason,
                },
                "timing": timing,
            })

    return results
