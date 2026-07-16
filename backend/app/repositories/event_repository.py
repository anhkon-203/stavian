"""
EventRepository — domain-specific data access for MarketEvent records.
Extends BaseRepository with commodity/time-aware filtering.
"""
from datetime import date, timedelta
from typing import Optional, List, Dict, Any

from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.models.schema import MarketEvent
from app.repositories.base_repository import BaseRepository


class EventRepository(BaseRepository[MarketEvent]):
    """
    Data access layer for MarketEvent.
    Provides date-window filtering and commodity matching.
    """

    def __init__(self, db: Session):
        super().__init__(MarketEvent, db)

    # ------------------------------------------------------------------
    # Query methods
    # ------------------------------------------------------------------

    def get_recent(self, days: int = 45) -> List[MarketEvent]:
        """Return all events within the last N days, sorted descending by date."""
        cutoff = date.today() - timedelta(days=days)
        today = date.today()
        return (
            self.db.query(MarketEvent)
            .filter(MarketEvent.event_date >= cutoff)
            .filter(MarketEvent.event_date <= today)
            .order_by(desc(MarketEvent.event_date))
            .all()
        )

    def get_by_commodity(self, commodity: str, days: int = 45, limit: int = 3) -> List[MarketEvent]:
        """
        Return events matching a specific commodity OR 'all', within the last N days.
        commodity: 'pp', 'pe', 'pvc'
        """
        cutoff = date.today() - timedelta(days=days)
        today = date.today()
        all_recent = (
            self.db.query(MarketEvent)
            .filter(MarketEvent.event_date >= cutoff)
            .filter(MarketEvent.event_date <= today)
            .order_by(desc(MarketEvent.event_date))
            .all()
        )

        matching = []
        for ev in all_recent:
            ev_comms = self._parse_commodity(ev.commodity)
            if "all" in ev_comms or commodity.lower() in ev_comms:
                matching.append(ev)
            if len(matching) >= limit:
                break
        return matching

    def get_all_sorted(self) -> List[MarketEvent]:
        """Return all events (up to today), most recent first."""
        today = date.today()
        return (
            self.db.query(MarketEvent)
            .filter(MarketEvent.event_date <= today)
            .order_by(desc(MarketEvent.event_date))
            .all()
        )

    def exists_by_source_and_date(self, source: str, event_date: date) -> bool:
        """Deduplication check — true if an event with same source+date exists."""
        return (
            self.db.query(MarketEvent)
            .filter(MarketEvent.source == source, MarketEvent.event_date == event_date)
            .first()
        ) is not None

    # ------------------------------------------------------------------
    # Serialization helper
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_commodity(commodity_field: Any) -> List[str]:
        """Normalize the commodity field (string, JSON array, or list) to lowercase list."""
        if isinstance(commodity_field, list):
            return [c.lower() for c in commodity_field]
        if isinstance(commodity_field, str):
            if commodity_field.startswith("["):
                import json
                try:
                    return [c.lower() for c in json.loads(commodity_field)]
                except Exception:
                    pass
            return [c.strip().lower() for c in commodity_field.split(",")]
        return []

    @staticmethod
    def to_dict(ev: MarketEvent) -> Dict[str, Any]:
        """Serialize a MarketEvent to a clean API-friendly dict."""
        commodity_str = ev.commodity
        if isinstance(commodity_str, list):
            commodity_str = ", ".join(commodity_str)
        elif isinstance(commodity_str, str) and commodity_str.startswith("["):
            import json
            try:
                commodity_str = ", ".join(json.loads(commodity_str))
            except Exception:
                pass

        direction_map = {
            "bullish_price": "Bullish",
            "bearish_price": "Bearish",
            "neutral": "Neutral",
        }
        impact = direction_map.get(ev.direction, ev.direction)
        severity_label = "High" if ev.severity >= 0.7 else ("Medium" if ev.severity >= 0.4 else "Low")

        return {
            "id": ev.id,
            "date": ev.event_date.strftime("%Y-%m-%d") if ev.event_date else None,
            "commodity": commodity_str,
            "region": ev.region,
            "eventType": ev.event_type,
            "impact": impact,
            "severity": severity_label,
            "severity_score": ev.severity,
            "summary": ev.summary,
            "source": ev.source,
        }
