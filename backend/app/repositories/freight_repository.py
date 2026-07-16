from datetime import date
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models.freight_schema import FreightRoute, FreightRateSnapshot
from app.repositories.base_repository import BaseRepository


class FreightRouteRepository(BaseRepository[FreightRoute]):
    def __init__(self, db: Session):
        super().__init__(FreightRoute, db)

    def get_by_warehouse_and_country(
        self, origin_warehouse_code: str, destination_country: str
    ) -> Optional[FreightRoute]:
        return (
            self.db.query(FreightRoute)
            .filter(
                FreightRoute.origin_warehouse_code == origin_warehouse_code,
                FreightRoute.destination_country == destination_country,
            )
            .first()
        )

    def list_active(
        self, origin_warehouse_code: Optional[str] = None, destination_country: Optional[str] = None
    ) -> List[FreightRoute]:
        query = self.db.query(FreightRoute).filter(FreightRoute.is_active == True)
        if origin_warehouse_code:
            query = query.filter(FreightRoute.origin_warehouse_code == origin_warehouse_code)
        if destination_country:
            query = query.filter(FreightRoute.destination_country == destination_country)
        return query.order_by(FreightRoute.origin_warehouse_code, FreightRoute.destination_country).all()


class FreightRateSnapshotRepository(BaseRepository[FreightRateSnapshot]):
    def __init__(self, db: Session):
        super().__init__(FreightRateSnapshot, db)

    def get_by_route_and_date(
        self, route_id: int, snapshot_date: date
    ) -> Optional[FreightRateSnapshot]:
        return (
            self.db.query(FreightRateSnapshot)
            .filter(
                FreightRateSnapshot.route_id == route_id,
                FreightRateSnapshot.snapshot_date == snapshot_date,
            )
            .first()
        )

    def list_latest_per_route(self) -> List[FreightRateSnapshot]:
        from sqlalchemy import func
        subquery = (
            self.db.query(
                FreightRateSnapshot.route_id,
                func.max(FreightRateSnapshot.snapshot_date).label("max_date")
            )
            .group_by(FreightRateSnapshot.route_id)
            .subquery()
        )
        return (
            self.db.query(FreightRateSnapshot)
            .join(
                subquery,
                (FreightRateSnapshot.route_id == subquery.c.route_id)
                & (FreightRateSnapshot.snapshot_date == subquery.c.max_date)
            )
            .all()
        )

    def list_by_route(
        self, route_id: int, start_date: Optional[date] = None, end_date: Optional[date] = None
    ) -> List[FreightRateSnapshot]:
        query = self.db.query(FreightRateSnapshot).filter(FreightRateSnapshot.route_id == route_id)
        if start_date:
            query = query.filter(FreightRateSnapshot.snapshot_date >= start_date)
        if end_date:
            query = query.filter(FreightRateSnapshot.snapshot_date <= end_date)
        return query.order_by(FreightRateSnapshot.snapshot_date.desc()).all()

    def get_latest_for_route(self, route_id: int) -> Optional[FreightRateSnapshot]:
        """Trả về snapshot mới nhất cho route (Sprint 2)."""
        snapshots = (
            self.db.query(FreightRateSnapshot)
            .filter(FreightRateSnapshot.route_id == route_id)
            .order_by(FreightRateSnapshot.snapshot_date.desc())
            .limit(1)
            .all()
        )
        return snapshots[0] if snapshots else None
