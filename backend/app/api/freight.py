from typing import Optional, List
from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories.freight_repository import (
    FreightRouteRepository,
    FreightRateSnapshotRepository,
)

router = APIRouter()


@router.get("/routes")
def list_routes(
    origin_warehouse_code: Optional[str] = None,
    destination_country: Optional[str] = None,
    db: Session = Depends(get_db),
):
    route_repo = FreightRouteRepository(db)
    routes = route_repo.list_active(
        origin_warehouse_code=origin_warehouse_code,
        destination_country=destination_country,
    )
    return [
        {
            "id": r.id,
            "origin_warehouse_code": r.origin_warehouse_code,
            "destination_country": r.destination_country,
            "multiplier": r.multiplier,
            "is_active": r.is_active,
        }
        for r in routes
    ]


@router.get("/rates")
def list_rates(
    origin_warehouse_code: Optional[str] = None,
    destination_country: Optional[str] = None,
    start_date: Optional[str] = Query(None, description="Format: YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="Format: YYYY-MM-DD"),
    db: Session = Depends(get_db),
):
    route_repo = FreightRouteRepository(db)
    snapshot_repo = FreightRateSnapshotRepository(db)

    # Parse dates if provided
    start = None
    end = None
    if start_date:
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid start_date format. Use YYYY-MM-DD")
    if end_date:
        try:
            end = datetime.strptime(end_date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid end_date format. Use YYYY-MM-DD")

    # If date range is provided or we filtered down to a specific route
    if start or end or (origin_warehouse_code and destination_country):
        # Find matching routes first
        routes = route_repo.list_active(
            origin_warehouse_code=origin_warehouse_code,
            destination_country=destination_country,
        )
        if not routes:
            return []

        route_ids = [r.id for r in routes]
        route_map = {r.id: r for r in routes}

        results = []
        for r_id in route_ids:
            snapshots = snapshot_repo.list_by_route(r_id, start_date=start, end_date=end)
            r = route_map[r_id]
            for s in snapshots:
                results.append({
                    "route_id": r.id,
                    "origin_warehouse_code": r.origin_warehouse_code,
                    "destination_country": r.destination_country,
                    "snapshot_date": s.snapshot_date.strftime("%Y-%m-%d"),
                    "bdry_index_value": s.bdry_index_value,
                    "computed_rate_usd_per_feu": s.computed_rate_usd_per_feu,
                })
        return results

    # If no date range and no specific route combo, return the latest snapshot per route
    else:
        # If one of the route filters was provided (e.g. only warehouse or only destination)
        routes = route_repo.list_active(
            origin_warehouse_code=origin_warehouse_code,
            destination_country=destination_country,
        )
        if not routes:
            return []
            
        route_map = {r.id: r for r in routes}
        snapshots = snapshot_repo.list_latest_per_route()
        
        results = []
        for s in snapshots:
            if s.route_id in route_map:
                r = route_map[s.route_id]
                results.append({
                    "route_id": r.id,
                    "origin_warehouse_code": r.origin_warehouse_code,
                    "destination_country": r.destination_country,
                    "snapshot_date": s.snapshot_date.strftime("%Y-%m-%d"),
                    "bdry_index_value": s.bdry_index_value,
                    "computed_rate_usd_per_feu": s.computed_rate_usd_per_feu,
                })
        return results
