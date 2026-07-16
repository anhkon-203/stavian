"""
data_lake.py
------------
Sprint 2/4: API để query trực tiếp bảng price_unified.

Endpoints:
- GET /api/data-lake/prices      : Lấy price_unified với filter (commodity, basis, source, date range).
- GET /api/data-lake/summary     : Thống kê số records theo source/commodity/basis.
- GET /api/data-lake/diff/{id}   : So sánh 2 price records (về giá mid, nguồn, basis).

Đây là "glass box" — người dùng có thể thấy dữ liệu đến từ đâu,
tăng trust cho POC.
"""
from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.price_unified import PriceUnified

logger = logging.getLogger(__name__)
router = APIRouter(tags=["data-lake"])


class PriceRow(BaseModel):
    id: int
    assess_date: date
    commodity: str
    grade: Optional[str]
    basis: str
    origin: Optional[str]
    price_low: Optional[float]
    price_high: Optional[float]
    price_mid: Optional[float]
    currency: str
    source: str
    confidence: float
    is_outlier_flagged: bool
    notes: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


@router.get("/prices")
def get_prices(
    commodity: Optional[str] = Query(None, description="e.g. pp_raffia"),
    basis: Optional[str] = Query(None, description="e.g. CFR FE Asia"),
    source: Optional[str] = Query(None, description="internal | icis | platt | rss"),
    min_date: Optional[date] = Query(None, description="YYYY-MM-DD"),
    max_date: Optional[date] = Query(None, description="YYYY-MM-DD"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    q = db.query(PriceUnified)
    if commodity:
        q = q.filter(PriceUnified.commodity == commodity)
    if basis:
        q = q.filter(PriceUnified.basis == basis)
    if source:
        q = q.filter(PriceUnified.source == source)
    if min_date:
        q = q.filter(PriceUnified.assess_date >= min_date)
    if max_date:
        q = q.filter(PriceUnified.assess_date <= max_date)

    total = q.count()
    rows = q.order_by(PriceUnified.assess_date.desc()).offset(offset).limit(limit).all()

    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "prices": [PriceRow.model_validate(r).model_dump(mode="json") for r in rows],
    }


@router.get("/summary")
def get_summary(db: Session = Depends(get_db)):
    """Thống kê số records theo source / commodity / basis."""
    from sqlalchemy import func
    rows = (
        db.query(
            PriceUnified.source,
            PriceUnified.commodity,
            PriceUnified.basis,
            func.count(PriceUnified.id).label("count"),
        )
        .group_by(PriceUnified.source, PriceUnified.commodity, PriceUnified.basis)
        .all()
    )
    return {
        "breakdown": [
            {
                "source": r[0],
                "commodity": r[1],
                "basis": r[2],
                "record_count": r[3],
            }
            for r in rows
        ],
        "total_records": sum(r[3] for r in rows),
    }


@router.get("/latest")
def get_latest_by_basis(
    commodity: str = Query(..., description="e.g. pp_raffia"),
    basis: str = Query(..., description="e.g. CFR FE Asia"),
    db: Session = Depends(get_db),
):
    """Lấy record mới nhất theo commodity + basis, cho từng source."""
    rows = (
        db.query(PriceUnified)
        .filter(PriceUnified.commodity == commodity, PriceUnified.basis == basis)
        .order_by(PriceUnified.assess_date.desc())
        .limit(5)
        .all()
    )
    return {
        "commodity": commodity,
        "basis": basis,
        "records": [PriceRow.model_validate(r).model_dump(mode="json") for r in rows],
    }
