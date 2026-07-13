"""
PriceRepository — domain-specific data access for PriceData records.
Extends BaseRepository with commodity-aware query methods.
"""
from datetime import date, timedelta
from typing import Optional, List, Dict, Any

from sqlalchemy.orm import Session
from sqlalchemy import desc, asc

from app.models.schema import PriceData
from app.repositories.base_repository import BaseRepository


class PriceRepository(BaseRepository[PriceData]):
    """
    Data access layer for PriceData.
    Handles commodity-specific filtering, recent lookups, and upsert logic.
    """

    def __init__(self, db: Session):
        super().__init__(PriceData, db)

    # ------------------------------------------------------------------
    # Query methods
    # ------------------------------------------------------------------

    def get_by_date(self, record_date: date) -> Optional[PriceData]:
        """Fetch a single row by date (exact match)."""
        return self.db.query(PriceData).filter(PriceData.date == record_date).first()

    def get_recent(self, limit: int = 20) -> List[PriceData]:
        """Return the most recent N rows across all commodities, sorted descending."""
        return (
            self.db.query(PriceData)
            .order_by(desc(PriceData.date))
            .limit(limit)
            .all()
        )

    def get_by_commodity(
        self,
        commodity: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        limit: Optional[int] = None,
    ) -> List[PriceData]:
        """
        Return price rows, optionally filtered by date range and commodity.
        commodity: 'pp', 'pe', 'pvc' — determines which price column is populated in response.
        Results are ordered ascending by date.
        """
        query = self.db.query(PriceData)
        if start_date:
            query = query.filter(PriceData.date >= start_date)
        if end_date:
            query = query.filter(PriceData.date <= end_date)
        if limit:
            query = query.order_by(desc(PriceData.date)).limit(limit)
        else:
            query = query.order_by(asc(PriceData.date))
        return query.all()

    def get_historical_range(self, days: int = 90) -> List[PriceData]:
        """Return the last N days of data, ordered ascending."""
        cutoff = date.today() - timedelta(days=days)
        return (
            self.db.query(PriceData)
            .filter(PriceData.date >= cutoff)
            .order_by(asc(PriceData.date))
            .all()
        )

    # ------------------------------------------------------------------
    # Write methods
    # ------------------------------------------------------------------

    def upsert(self, payload: Dict[str, Any]) -> tuple[PriceData, str]:
        """
        Insert or update a PriceData row for the given date.
        Returns (record, 'created'|'updated').
        """
        from datetime import datetime

        date_val = payload.get("date")
        if isinstance(date_val, str):
            date_val = datetime.strptime(date_val, "%Y-%m-%d").date()

        existing = self.get_by_date(date_val)

        if existing:
            # Update only non-None fields from payload
            for key, val in payload.items():
                if key != "date" and val is not None and hasattr(existing, key):
                    setattr(existing, key, val)
            self.db.commit()
            self.db.refresh(existing)
            return existing, "updated"
        else:
            new_row = PriceData(date=date_val)
            for key, val in payload.items():
                if key != "date" and val is not None and hasattr(new_row, key):
                    setattr(new_row, key, val)
            return self.save(new_row), "created"

    # ------------------------------------------------------------------
    # Serialization helper
    # ------------------------------------------------------------------

    @staticmethod
    def to_dict(row: PriceData, commodity: Optional[str] = None) -> Dict[str, Any]:
        """Serialize a PriceData row to a dict, optionally scoped to a commodity."""
        record: Dict[str, Any] = {
            "id": row.id,
            "date": row.date.strftime("%Y-%m-%d") if row.date else None,
            "price_brent": row.price_brent,
            "price_naphtha": row.price_naphtha,
            "freight_index": row.freight_index,
            "usd_vnd": row.usd_vnd,
            "usd_cny": row.usd_cny,
        }

        if commodity:
            comm = commodity.lower()
            if comm == "pp":
                record["price_pp"] = row.price_pp
            elif comm == "pe":
                record["price_pe"] = row.price_pe
            elif comm == "pvc":
                record["price_pvc"] = row.price_pvc
        else:
            # Return all commodity prices when no filter
            record["price_pp"] = row.price_pp
            record["price_pe"] = row.price_pe
            record["price_pvc"] = row.price_pvc

        return record
