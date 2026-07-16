"""
freight.py
----------
Sprint 2 rebuild: API endpoints cho freight.

Endpoints:
- POST /api/freight/sync-now       : Trigger sync ngay (không đợi cron)
- GET  /api/freight/status          : Trạng thái scraper + last sync
- GET  /api/freight/routes          : Danh sách route trong DB + snapshot mới nhất
"""
from __future__ import annotations

import os
import logging
from datetime import date, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.freight_route_service import sync_today_freight_rates, _freight_provider
from app.repositories.freight_repository import (
    FreightRouteRepository,
    FreightRateSnapshotRepository,
)
from app.models.freight_schema import FreightRoute, FreightRateSnapshot

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/freight", tags=["freight"])

STATE_FILE = Path(__file__).resolve().parent.parent.parent / "state" / "yqn_state.json"


@router.post("/sync-now")
def sync_now(db: Session = Depends(get_db)):
    """Trigger sync freight rates ngay lập tức. Trả về stats."""
    try:
        result = sync_today_freight_rates(db)
        return {"status": "ok", "synced_at": datetime.utcnow().isoformat(), **result}
    except Exception as exc:
        logger.error("sync_now failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"sync failed: {exc}")


@router.get("/status")
def status():
    """Thông tin trạng thái provider + state file."""
    provider_name = _freight_provider.name()
    state_exists = STATE_FILE.exists()
    state_mtime = None
    if state_exists:
        try:
            state_mtime = datetime.fromtimestamp(STATE_FILE.stat().st_mtime).isoformat()
        except Exception:
            pass
    creds = {
        "YQN_USERNAME_set": bool(os.getenv("YQN_USERNAME")),
        "YQN_PASSWORD_set": bool(os.getenv("YQN_PASSWORD")),
        "FREIGHTOS_API_KEY_set": bool(os.getenv("FREIGHTOS_API_KEY")),
        "FREIGHT_PROVIDER": os.getenv("FREIGHT_PROVIDER", "(auto)"),
    }
    return {
        "provider": provider_name,
        "creds": creds,
        "state_file": str(STATE_FILE),
        "state_exists": state_exists,
        "state_mtime": state_mtime,
    }


@router.get("/routes")
def list_routes(db: Session = Depends(get_db),
                active_only: bool = Query(True, description="Chỉ trả về route active")):
    repo = FreightRouteRepository(db)
    snap_repo = FreightRateSnapshotRepository(db)
    routes = repo.list_active() if active_only else db.query(FreightRoute).all()
    out = []
    for r in routes:
        last_snap = snap_repo.get_latest_for_route(r.id)
        out.append({
            "id": r.id,
            "origin_warehouse_code": r.origin_warehouse_code,
            "origin_country": r.origin_country,
            "destination_country": r.destination_country,
            "origin_port_code": r.origin_port_code,
            "destination_port_code": r.destination_port_code,
            "provider": r.provider,
            "is_active": r.is_active,
            "last_snapshot": (
                {
                    "date": last_snap.snapshot_date.isoformat() if last_snap else None,
                    "rate_usd_per_feu": float(last_snap.computed_rate_usd_per_feu) if last_snap else None,
                }
                if last_snap else None
            ),
        })
    return {"count": len(out), "routes": out}
