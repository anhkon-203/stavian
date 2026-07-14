import logging
import math
from typing import Dict, Any, List, Optional

from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.sap_schema import Sku, Warehouse, InventoryLot, PPContract, CustomerBid, SalesOrder
from app.models.schema import PriceData
from app.models.freight_schema import FreightRoute, FreightRateSnapshot
from app.models.tariff_schema import Tariff

from app.repositories.sap_repository import SkuRepository, WarehouseRepository
from app.repositories.freight_repository import FreightRouteRepository, FreightRateSnapshotRepository
from app.repositories.tariff_repository import TariffRepository
from app.services.ddp_engine_service import get_target_price_for_sku, calculate_financing_cost
from app.services.forecasting.ensemble import get_ensemble_forecast

logger = logging.getLogger(__name__)

INSURANCE_COST_USD_PER_TON = 2.0
DOMESTIC_COST_USD_PER_TON = 5.0
TONS_PER_FEU = 20.0
COUNTRIES = ["Philippines", "Indonesia", "Thailand", "Bangladesh", "China"]

def _calculate_ddp_raw(
    db: Session,
    commodity: str,
    sourcing_price: float,
    origin_warehouse_code: str,
    destination_country: str
) -> Dict[str, Any]:
    """
    Tính toán DDP thô từ giá mua, kho trung chuyển/xuất phát và nước đích.
    """
    route_repo = FreightRouteRepository(db)
    snapshot_repo = FreightRateSnapshotRepository(db)
    tariff_repo = TariffRepository(db)

    # 1. Freight
    freight_cost_ton = 0.0
    route = route_repo.get_by_warehouse_and_country(origin_warehouse_code, destination_country)
    if route:
        snapshots = snapshot_repo.list_by_route(route.id)
        if snapshots:
            latest_snapshot = snapshots[0]
            freight_cost_ton = round(float(latest_snapshot.computed_rate_usd_per_feu) / TONS_PER_FEU, 2)

    # 2. Insurance & Domestic
    insurance = INSURANCE_COST_USD_PER_TON
    domestic = DOMESTIC_COST_USD_PER_TON

    # 3. Tariff
    cif = sourcing_price + freight_cost_ton + insurance
    tariff_pct = 0.0
    tariff = tariff_repo.get_tariff(commodity, destination_country)
    if tariff:
        tariff_pct = float(tariff.tariff_pct)
    tariff_cost = round(cif * tariff_pct, 2)

    total_ddp = round(sourcing_price + freight_cost_ton + insurance + domestic + tariff_cost, 2)

    return {
        "ddp": total_ddp,
        "freight": freight_cost_ton,
        "insurance": insurance,
        "domestic": domestic,
        "tariff_pct": tariff_pct,
        "tariff_cost": tariff_cost
    }

def get_arbitrage_recommendations(
    db: Session,
    commodity: Optional[str] = None,
    source_type: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Tính toán và xếp hạng các cơ hội kinh doanh chênh lệch giá (Arbitrage).
    So sánh giá mua từ Tồn kho, Hợp đồng và Thị trường giao ngay để bán sang các nước đích.
    """
    allowed_source_types = {"inventory", "contract", "spot"}
    if source_type and source_type.lower() not in allowed_source_types:
        source_type = None

    sku_repo = SkuRepository(db)
    wh_repo = WarehouseRepository(db)

    # Lấy danh sách các mặt hàng cần phân tích
    commodities = [commodity.lower()] if commodity else ["pp", "pe", "pvc"]
    results = []

    # Local cache cho forecasts để tăng tốc
    local_forecasts = {}

    # Lấy tỷ giá và giá spot Trung Quốc mới nhất để làm Spot Sourcing
    latest_market = db.query(PriceData).order_by(PriceData.date.desc()).first()

    for comm in commodities:
        skus = sku_repo.list_by_commodity(comm)
        if not skus:
            continue
        representative_sku = skus[0]

        # Lazy load forecast
        if comm not in local_forecasts:
            try:
                fc_data = get_ensemble_forecast(comm, steps=30, db=db)
                forecast = fc_data["forecast"]
                if len(forecast) >= 30:
                    current_val = float(forecast[0])
                    forecast_30d = float(forecast[-1])
                    change_pct = (forecast_30d - current_val) / current_val * 100.0
                    local_forecasts[comm] = {
                        "change_pct": round(change_pct, 2),
                        "forecast_30d": round(forecast_30d, 2),
                        "direction": "up" if change_pct > 1.0 else "down" if change_pct < -1.0 else "stable"
                    }
                else:
                    local_forecasts[comm] = {"change_pct": 0.0, "direction": "stable", "forecast_30d": 1000.0}
            except Exception as e:
                logger.warning(f"[Arbitrage] Failed to fetch forecast for {comm}: {e}")
                local_forecasts[comm] = {"change_pct": 0.0, "direction": "stable", "forecast_30d": 1000.0}

        comm_trend = local_forecasts[comm]

        # Thu thập các tùy chọn Mua (Sourcing Options)
        sourcing_options = []

        # 1. Tồn kho thực tế (SAP Inventory Lots)
        if not source_type or source_type.lower() == "inventory":
            lots = db.query(InventoryLot).filter(InventoryLot.status == "active").all()
            for lot in lots:
                sku = sku_repo.get(lot.sku_id)
                if sku and sku.commodity.lower() == comm:
                    wh = wh_repo.get(lot.warehouse_id)
                    if wh:
                        sourcing_options.append({
                            "type": "inventory",
                            "source_name": f"Tồn kho: Lô {lot.lot_number}",
                            "identifier": lot.lot_number,
                            "sku_code": sku.sku_code,
                            "price": float(lot.fob_cost_usd_per_ton),
                            "quantity": float(lot.quantity_remaining_tons),
                            "warehouse_code": wh.code,
                            "financing_cost": calculate_financing_cost(db, lot)
                        })

        # 2. Hợp đồng mua (PP Contracts)
        if not source_type or source_type.lower() == "contract":
            contracts = db.query(PPContract).filter(PPContract.status == "active").all()
            for contract in contracts:
                sku = sku_repo.get(contract.sku_id)
                if sku and sku.commodity.lower() == comm:
                    # Do contract chưa nhập kho, ta coi như có thể chuyển qua bất kỳ kho xuất khẩu nào (HCM01, HPH01)
                    # Hệ thống sẽ tự động tính toán kho tối ưu sau
                    sourcing_options.append({
                        "type": "contract",
                        "source_name": f"Hợp đồng: {contract.contract_number} ({contract.supplier_name})",
                        "identifier": contract.contract_number,
                        "sku_code": sku.sku_code,
                        "price": float(contract.contract_price_usd_per_ton),
                        "quantity": float(contract.quantity_tons),
                        "warehouse_code": None,  # Sẽ định tuyến động
                        "financing_cost": 0.0
                    })

        # 3. Mua từ Thị trường giao ngay (Spot Market Sourcing)
        if not source_type or source_type.lower() == "spot":
            price_field = f"price_{comm}"
            spot_price = getattr(latest_market, price_field, None) if latest_market else None
            if spot_price:
                sourcing_options.append({
                    "type": "spot",
                    "source_name": "Thị trường Giao ngay (Spot)",
                    "identifier": f"SPOT-{comm.upper()}",
                    "sku_code": representative_sku.sku_code,
                    "price": float(spot_price),
                    "quantity": 1000.0,  # Giả định khối lượng dồi dào
                    "warehouse_code": None,
                    "financing_cost": 0.0
                })

        # Tính toán chênh lệch giá cho từng tổ hợp
        for source in sourcing_options:
            for country in COUNTRIES:
                target_info = get_target_price_for_sku(db, representative_sku, country)
                target_price = target_info["price"]

                # Định tuyến kho xuất phát để tính cước biển
                if source["warehouse_code"]:
                    # Lô hàng trong kho cụ thể
                    origin_whs = [source["warehouse_code"]]
                else:
                    # Hợp đồng hoặc Spot: thử nghiệm qua các kho HCM01, HPH01 để chọn kho tối ưu nhất
                    origin_whs = ["HCM01", "HPH01"]

                best_ddp_info = None
                best_wh = None
                min_ddp = 999999.0

                for wh_code in origin_whs:
                    ddp_info = _calculate_ddp_raw(db, comm, source["price"], wh_code, country)
                    if ddp_info["ddp"] < min_ddp:
                        min_ddp = ddp_info["ddp"]
                        best_ddp_info = ddp_info
                        best_wh = wh_code

                if not best_ddp_info:
                    continue

                ddp = best_ddp_info["ddp"]
                fin = source["financing_cost"]
                margin = round(target_price - ddp - fin, 2)

                # Quyết định hành động AI
                status = "REJECT"
                action_desc = "Không khả thi"
                if margin > 50.0:
                    if comm_trend["direction"] == "up":
                        status = "RECOMMENDED"
                        action_desc = "KHUYẾN NGHỊ THỰC HIỆN (Biên tốt + Giá xu hướng tăng)"
                    else:
                        status = "FEASIBLE"
                        action_desc = "CÂN NHẮC THỰC HIỆN (Biên tốt nhưng giá tương lai có xu hướng giảm)"
                elif margin > 0.0:
                    status = "MARGINAL"
                    action_desc = "BIÊN HÒA VỐN / THẤP (Cần thương lượng thêm cước)"
                else:
                    status = "REJECT"
                    action_desc = "KHÔNG KHẢ THI (Biên lợi nhuận âm)"

                # Xây dựng lý giải chi tiết
                trend_text = "tăng" if comm_trend["direction"] == "up" else "giảm" if comm_trend["direction"] == "down" else "ổn định"
                rationale = (
                    f"Cơ hội Arbitrage chênh lệch giá của sản phẩm **{comm.upper()}**:\n"
                    f"1. **Nguồn Mua**: {source['source_name']} có giá FOB/sourcing là **${source['price']} USD/tấn**.\n"
                    f"2. **Thị trường Bán**: Xuất khẩu sang **{country}** tại mức giá mục tiêu dự kiến **${target_price} USD/tấn** (Nguồn xác định: {target_info['source']}).\n"
                    f"3. **Tối ưu hóa Vận chuyển**: Định tuyến xuất khẩu qua **{best_wh}** có chi phí landed cost tối ưu là **${ddp} USD/tấn** (trong đó cước biển: ${best_ddp_info['freight']} USD/tấn, thuế quan: ${best_ddp_info['tariff_cost']} USD/tấn).\n"
                    f"4. **AI Trend Forecast**: Dự báo giá tương lai trong 30 ngày tới sẽ **{trend_text} {abs(comm_trend['change_pct'])}%** đạt **${comm_trend['forecast_30d']} USD/tấn**.\n\n"
                    f"**Kết luận**: {action_desc}."
                )

                results.append({
                    "commodity": comm,
                    "source_type": source["type"],
                    "source_name": source["source_name"],
                    "source_price": source["price"],
                    "sku_code": source["sku_code"],
                    "destination_country": country,
                    "target_price": target_price,
                    "target_price_source": target_info["source"],
                    "transit_warehouse": best_wh,
                    "freight_cost": best_ddp_info["freight"],
                    "tariff_pct": best_ddp_info["tariff_pct"],
                    "tariff_cost": best_ddp_info["tariff_cost"],
                    "insurance_cost": best_ddp_info["insurance"],
                    "domestic_cost": best_ddp_info["domestic"],
                    "financing_cost": fin,
                    "ddp": ddp,
                    "net_margin": margin,
                    "status": status,
                    "action_text": action_desc,
                    "rationale": rationale,
                    "ai_forecast_direction": comm_trend["direction"],
                    "ai_forecast_trend": f"{'+' if comm_trend['change_pct'] > 0 else ''}{comm_trend['change_pct']}%"
                })

    # Sắp xếp theo net_margin giảm dần
    results.sort(key=lambda x: x["net_margin"], reverse=True)
    return results
