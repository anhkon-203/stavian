from datetime import date
from typing import Dict, Any, List
import logging

from sqlalchemy.orm import Session

from app.repositories.freight_repository import (
    FreightRouteRepository,
    FreightRateSnapshotRepository,
)
from app.models.freight_schema import FreightRateSnapshot

logger = logging.getLogger(__name__)


def sync_today_freight_rates(db: Session, bdry_index_value: float) -> Dict[str, Any]:
    """
    Tính và lưu snapshot cước biển cho tất cả các tuyến đang active dựa trên giá trị BDRY index chung.
    Logic idempotent: Nếu đã có snapshot cho ngày hôm nay, cập nhật lại giá trị thay vì báo lỗi hoặc tạo bản ghi trùng.
    """
    if not bdry_index_value or bdry_index_value <= 0:
        logger.warning(
            f"[FreightService] Skip syncing freight rates due to invalid BDRY index: {bdry_index_value}"
        )
        return {"status": "skipped", "reason": f"invalid bdry index: {bdry_index_value}", "synced_count": 0}

    route_repo = FreightRouteRepository(db)
    snapshot_repo = FreightRateSnapshotRepository(db)

    active_routes = route_repo.list_active()
    today = date.today()
    synced_count = 0
    updated_count = 0
    inserted_count = 0

    for route in active_routes:
        computed_rate = round(bdry_index_value * route.multiplier, 2)
        existing_snapshot = snapshot_repo.get_by_route_and_date(route.id, today)

        if existing_snapshot:
            existing_snapshot.bdry_index_value = bdry_index_value
            existing_snapshot.computed_rate_usd_per_feu = computed_rate
            updated_count += 1
        else:
            snapshot = FreightRateSnapshot(
                route_id=route.id,
                snapshot_date=today,
                bdry_index_value=bdry_index_value,
                computed_rate_usd_per_feu=computed_rate,
            )
            snapshot_repo.create(snapshot)
            inserted_count += 1
        synced_count += 1

    db.commit()
    logger.info(
        f"[FreightService] Synced today's freight rates for {synced_count} routes (inserted: {inserted_count}, updated: {updated_count})"
    )
    return {
        "status": "success",
        "synced_count": synced_count,
        "inserted_count": inserted_count,
        "updated_count": updated_count,
    }
