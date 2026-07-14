import hashlib
import logging
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.schema import PriceData, MarketEvent
from app.models.sap_schema import InventoryLot, SalesOrder, CustomerBid, Sku, Warehouse, FinancingCost
from app.models.freight_schema import FreightRoute, FreightRateSnapshot
from app.models.tariff_schema import Tariff

logger = logging.getLogger(__name__)

def get_db_state_hash(db: Session) -> str:
    """
    Tính toán mã băm (MD5 hash) đại diện cho trạng thái hiện tại của dữ liệu
    trong các bảng liên quan đến phân hệ Trung Tâm Tình Báo Thị Trường.
    Nếu dữ liệu không đổi, mã băm sẽ không thay đổi.
    """
    try:
        # 1. PriceData: Lấy thông tin giá trị của 5 bản ghi mới nhất theo ngày
        latest_prices = db.query(PriceData).order_by(PriceData.date.desc()).limit(5).all()
        prices_part = "|".join([
            f"{p.date}:{p.price_pp}:{p.price_pe}:{p.price_pvc}:{p.price_brent}:{p.price_naphtha}:{p.freight_index}:{p.usd_vnd}:{p.usd_cny}"
            for p in latest_prices
        ])

        # 2. MarketEvent: Số lượng sự kiện và ID lớn nhất
        event_stats = db.query(func.count(MarketEvent.id), func.max(MarketEvent.id)).first()
        event_part = f"{event_stats[0] or 0}:{event_stats[1] or 0}"

        # 3. InventoryLot: Số lượng lô, ID lớn nhất và tổng tồn kho còn lại (quantity_remaining_tons)
        lot_stats = db.query(
            func.count(InventoryLot.id), 
            func.max(InventoryLot.id), 
            func.sum(InventoryLot.quantity_remaining_tons)
        ).first()
        lot_part = f"{lot_stats[0] or 0}:{lot_stats[1] or 0}:{lot_stats[2] or 0.0:.2f}"

        # 4. CustomerBid: Tổng hợp số lượng thầu theo từng trạng thái (open, won, lost...)
        bid_stats = db.query(CustomerBid.status, func.count(CustomerBid.id)).group_by(CustomerBid.status).all()
        bid_part = "|".join([f"{status}:{count}" for status, count in bid_stats])

        # 5. SalesOrder: Số lượng đơn hàng và ID lớn nhất
        order_stats = db.query(func.count(SalesOrder.id), func.max(SalesOrder.id)).first()
        order_part = f"{order_stats[0] or 0}:{order_stats[1] or 0}"

        # 6. FreightRateSnapshot: Số lượng cước tàu và ID lớn nhất
        freight_stats = db.query(func.count(FreightRateSnapshot.id), func.max(FreightRateSnapshot.id)).first()
        freight_part = f"{freight_stats[0] or 0}:{freight_stats[1] or 0}"

        # 7. Tariff: Số lượng biểu thuế và ID lớn nhất
        tariff_stats = db.query(func.count(Tariff.id), func.max(Tariff.id)).first()
        tariff_part = f"{tariff_stats[0] or 0}:{tariff_stats[1] or 0}"

        # Kết hợp các phần lại thành chuỗi trạng thái
        state_str = f"P[{prices_part}]|E[{event_part}]|L[{lot_part}]|B[{bid_part}]|O[{order_part}]|F[{freight_part}]|T[{tariff_part}]"
        
        # Băm bằng MD5
        db_hash = hashlib.md5(state_str.encode('utf-8')).hexdigest()
        logger.debug(f"[CacheService] Computed DB state hash: {db_hash}")
        return db_hash
    except Exception as e:
        logger.error(f"[CacheService] Failed to compute DB state hash: {e}", exc_info=True)
        # Fallback về timestamp hiện tại nếu có lỗi để bỏ qua cache (đảm bảo an toàn)
        import time
        return f"fallback:{time.time()}"
