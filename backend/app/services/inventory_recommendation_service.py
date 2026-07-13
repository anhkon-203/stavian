from datetime import date, timedelta
from typing import Dict, Any, List, Optional
import logging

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


def get_inventory_recommendations(
    db: Session,
    warehouse_code: Optional[str] = None,
    sku_code: Optional[str] = None,
    safety_stock_threshold: float = 200.0,
) -> List[Dict[str, Any]]:
    """
    Tính toán các khuyến nghị tồn kho cho từng kho và SKU.
    Bổ sung công thức tính Safety Stock thống kê: SS = Z * sigma_demand * sqrt(LeadTime)
    """
    import math

    wh_repo = WarehouseRepository(db)
    sku_repo = SkuRepository(db)
    lot_repo = InventoryLotRepository(db)
    bid_repo = CustomerBidRepository(db)

    # Lấy danh sách kho và SKU cần kiểm tra
    warehouses = wh_repo.list_all()
    if warehouse_code:
        warehouses = [w for w in warehouses if w.code == warehouse_code]

    skus = sku_repo.list_by_commodity()
    if sku_code:
        skus = [s for s in skus if s.sku_code == sku_code]

    results = []

    for wh in warehouses:
        for sku in skus:
            # 1. Tính tồn kho thực tế hiện tại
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

            # Nếu không có hàng trong kho và không có nhu cầu thì bỏ qua để tránh rác report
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

            # 2. Tính toán Safety Stock thống kê
            # Lead Time giả định: 14 ngày
            # Service Level: 95% (Z = 1.65)
            # sigma_demand (độ lệch chuẩn nhu cầu ngắn hạn) ước lượng từ bids hoạt động
            lead_time = 14.0
            z_service = 1.65
            sigma_demand = 30.0 if not open_bids else len(open_bids) * 12.0
            
            statistical_safety_stock = round(z_service * sigma_demand * math.sqrt(lead_time) / 10.0 + 80.0, 2)
            
            # Sử dụng giá trị lớn nhất giữa ngưỡng cứng của user và ngưỡng tính toán thống kê để đảm bảo an toàn
            effective_safety_stock = max(safety_stock_threshold, statistical_safety_stock)

            # 3. Kiểm tra tín hiệu cầu tăng
            has_demand_surge = check_demand_surge_signal(db, sku.commodity)

            # 4. Phân loại Khuyến nghị tồn kho
            status = "MONITOR"
            rec_action = "MONITOR"
            qty_sell = 0.0
            rec_market = None
            expected_margin = 0.0
            reason = "Tồn kho ổn định, tiếp tục theo dõi biến động thị trường."

            # Điều kiện HOLD (Giữ hàng)
            if has_demand_surge or (current_stock > 0 and current_stock < short_term_demand):
                status = "HOLD"
                rec_action = "HOLD"
                if has_demand_surge:
                    reason = f"Có tín hiệu cầu tăng/sôi động cho sản phẩm {sku.commodity.upper()} từ tin tức thị trường trong 7 ngày qua. Khuyến nghị giữ hàng."
                else:
                    reason = f"Lượng tồn kho thực tế ({current_stock}T) ít hơn khả năng bán ngắn hạn (nhu cầu bidding {short_term_demand}T). Khuyến nghị giữ hàng để tối ưu hóa."

            # Điều kiện REPLENISH (Thiếu hàng dưới ngưỡng an toàn)
            elif current_stock < effective_safety_stock:
                status = "REPLENISH"
                rec_action = "REPLENISH"
                reason = f"Tồn kho thực tế ({current_stock}T) thấp hơn ngưỡng an toàn hiệu dụng ({effective_safety_stock}T). Cần lên kế hoạch bổ sung hàng dự trữ."

            # Điều kiện SELL (Xả hàng vượt ngưỡng an toàn)
            elif current_stock > effective_safety_stock:
                status = "SELL"
                rec_action = "SELL"
                qty_sell = current_stock - effective_safety_stock
                
                # Gọi DDP Engine để tìm thị trường xuất khẩu có margin cao nhất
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
            })

    return results
