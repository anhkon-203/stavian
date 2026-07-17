"""
Intelligence Platform v2.0 - API Router

Endpoints for:
- Signal sources and raw signals
- Corroborated events
- Hotspot status
- Intelligence briefs
"""

import os
import sys
from datetime import datetime, date, timedelta
from typing import Optional, List
import logging

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pydantic import BaseModel

# Add backend to path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(backend_dir)

from app.core.database import get_db
from app.core.config import settings

# Services
from app.services.intelligence import (
    SignalFetcher,
    run_signal_ingestion,
    run_news_ingestion,
    initialize_sources,
    initialize_hotspots,
    CorrelationEngine,
    run_correlation_pipeline,
    HotspotTracker,
    run_hotspot_update,
    BriefGenerator,
    generate_daily_brief,
)

# Models
from app.models.intelligence_schema import (
    SignalSource,
    RawSignal,
    CorroboratedEvent,
    Hotspot,
    IntelligenceBrief,
)

router = APIRouter(tags=["intelligence"])


# =============================================================================
# PYDANTIC SCHEMAS
# =============================================================================

class SignalSourceSchema(BaseModel):
    id: int
    name: str
    display_name: str
    category: str
    source_type: str
    is_active: bool
    health_status: str
    last_fetch: Optional[datetime]
    reliability_weight: float
    is_verified: bool

    class Config:
        from_attributes = True


class RawSignalSchema(BaseModel):
    id: int
    signal_type: str
    headline: str
    content: Optional[str]
    source_url: Optional[str]
    event_timestamp: Optional[datetime]
    fetched_at: datetime
    location: Optional[str]
    region: Optional[str]
    tags: Optional[List[str]]
    relevance_score: Optional[float]
    source_name: Optional[str] = None

    class Config:
        from_attributes = True


class EventSourceSchema(BaseModel):
    name: str
    weight: float
    confirmed: bool
    timestamp: datetime
    headline: str


class PriceImpactSchema(BaseModel):
    low: Optional[float]
    high: Optional[float]
    direction: Optional[str]
    confidence: Optional[float]
    time_to_market: Optional[str]
    affected_commodities: Optional[List[str]]


class CorroboratedEventSchema(BaseModel):
    id: int
    event_hash: str
    headline: str
    description: Optional[str]
    event_date: date
    region: Optional[str]
    event_type: str
    event_subtype: Optional[str]
    total_sources: int
    confirming_sources: int
    source_names: Optional[List[str]]
    confidence: Optional[float]
    status: str
    severity: float
    urgency: str
    price_impact: Optional[PriceImpactSchema]
    causal_mechanism: Optional[str]
    recommended_actions: Optional[List[str]]
    is_resolved: bool
    created_at: datetime

    class Config:
        from_attributes = True


class HotspotSchema(BaseModel):
    id: int
    name: str
    display_name: str
    region: str
    hotspot_type: str
    status: str
    risk_level: float
    disruption_score: float
    transit_change_pct: Optional[float]
    active_incidents: int
    estimated_price_impact: Optional[float]
    price_impact_path: Optional[str]
    affected_commodities: Optional[List[str]]
    current_headline: Optional[str]
    location_coords: Optional[dict]
    last_update: datetime

    class Config:
        from_attributes = True


class SignalSummarySchema(BaseModel):
    id: int
    headline: str
    type: str
    region: Optional[str]
    severity: float
    confidence: Optional[float]
    price_impact: str
    direction: str
    sources: List[str]
    time_impact: Optional[str]


class HotspotSummarySchema(BaseModel):
    name: str
    display_name: str
    status: str
    risk_level: float
    disruption_score: float
    region: str
    estimated_impact: Optional[float]


class IntelligenceBriefSchema(BaseModel):
    id: int
    brief_date: date
    language: str
    executive_summary: str
    market_outlook: Optional[str]
    recommendation: Optional[str]
    recommendation_confidence: Optional[float]
    recommendation_rationale: Optional[str]
    bullish_signals: Optional[List[SignalSummarySchema]]
    bearish_signals: Optional[List[SignalSummarySchema]]
    active_hotspots: Optional[List[HotspotSummarySchema]]
    price_indicators: Optional[dict]
    price_indicators_change: Optional[dict]
    total_signals_processed: int
    corroborated_events: int
    corroboration_rate: float
    created_at: datetime

    class Config:
        from_attributes = True


class IntelligenceStatusSchema(BaseModel):
    total_sources: int
    active_sources: int
    total_signals: int
    total_events: int
    active_events: int
    total_hotspots: int
    critical_hotspots: int
    latest_brief: Optional[str]


class RunPipelineRequest(BaseModel):
    action: str  # "ingestion", "news", "correlation", "hotspots", "brief", "all"


class RunPipelineResponse(BaseModel):
    success: bool
    message: str
    results: Optional[dict]


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def _signal_to_schema(signal: RawSignal) -> dict:
    """Convert RawSignal to schema with source name."""
    return {
        "id": signal.id,
        "signal_type": signal.signal_type,
        "headline": signal.headline,
        "content": signal.content,
        "source_url": signal.source_url,
        "event_timestamp": signal.event_timestamp,
        "fetched_at": signal.fetched_at,
        "location": signal.location,
        "region": signal.region,
        "tags": signal.tags,
        "relevance_score": signal.relevance_score,
        "source_name": signal.source.name if signal.source else None,
    }


def _event_to_schema(event: CorroboratedEvent) -> dict:
    """Convert CorroboratedEvent to schema."""
    return {
        "id": event.id,
        "event_hash": event.event_hash,
        "headline": event.headline,
        "description": event.description,
        "event_date": event.event_date,
        "region": event.region,
        "event_type": event.event_type,
        "event_subtype": event.event_subtype,
        "total_sources": event.total_sources,
        "confirming_sources": event.confirming_sources,
        "source_names": event.source_names,
        "confidence": event.confidence,
        "status": event.status,
        "severity": event.severity,
        "urgency": event.urgency,
        "price_impact": {
            "low": event.estimated_price_impact_low,
            "high": event.estimated_price_impact_high,
            "direction": event.price_impact_direction,
            "confidence": event.impact_confidence,
            "time_to_market": event.time_to_market,
            "affected_commodities": event.affected_commodities,
        } if event.estimated_price_impact_low else None,
        "causal_mechanism": event.causal_mechanism,
        "recommended_actions": event.recommended_actions,
        "is_resolved": event.is_resolved,
        "created_at": event.created_at,
    }


def _hotspot_to_schema(hotspot: Hotspot) -> dict:
    """Convert Hotspot to schema."""
    return {
        "id": hotspot.id,
        "name": hotspot.name,
        "display_name": hotspot.display_name,
        "region": hotspot.region,
        "hotspot_type": hotspot.hotspot_type,
        "status": hotspot.status,
        "risk_level": hotspot.risk_level,
        "disruption_score": hotspot.disruption_score,
        "transit_change_pct": hotspot.transit_change_pct,
        "active_incidents": hotspot.active_incidents,
        "estimated_price_impact": hotspot.estimated_price_impact,
        "price_impact_path": hotspot.price_impact_path,
        "affected_commodities": hotspot.affected_commodities,
        "current_headline": hotspot.current_headline,
        "location_coords": hotspot.location_coords,
        "last_update": hotspot.last_update,
    }


def _brief_to_schema(brief: IntelligenceBrief) -> dict:
    """Convert IntelligenceBrief to schema."""
    return {
        "id": brief.id,
        "brief_date": brief.brief_date,
        "language": brief.language,
        "executive_summary": brief.executive_summary,
        "market_outlook": brief.market_outlook,
        "recommendation": brief.recommendation,
        "recommendation_confidence": brief.recommendation_confidence,
        "recommendation_rationale": brief.recommendation_rationale,
        "bullish_signals": [
            SignalSummarySchema(**s) for s in (brief.bullish_signals or [])
        ],
        "bearish_signals": [
            SignalSummarySchema(**s) for s in (brief.bearish_signals or [])
        ],
        "active_hotspots": [
            HotspotSummarySchema(**h) for h in (brief.active_hotspots or [])
        ],
        "price_indicators": brief.price_indicators,
        "price_indicators_change": brief.price_indicators_change,
        "total_signals_processed": brief.total_signals_processed,
        "corroborated_events": brief.corroborated_events,
        "corroboration_rate": brief.corroboration_rate,
        "created_at": brief.created_at,
    }


# =============================================================================
# SOURCES ENDPOINTS
# =============================================================================

@router.get("/sources", response_model=List[SignalSourceSchema])
async def get_sources(
    category: Optional[str] = None,
    active_only: bool = True,
    db: Session = Depends(get_db)
):
    """Get all signal sources."""
    query = db.query(SignalSource)
    
    if active_only:
        query = query.filter(SignalSource.is_active == True)
    
    if category:
        query = query.filter(SignalSource.category == category)
    
    return query.all()


@router.get("/sources/{source_id}")
async def get_source(
    source_id: int,
    db: Session = Depends(get_db)
):
    """Get single source details."""
    source = db.query(SignalSource).filter(SignalSource.id == source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    return source


# =============================================================================
# SIGNALS ENDPOINTS
# =============================================================================

@router.get("/signals", response_model=List[RawSignalSchema])
async def get_signals(
    category: Optional[str] = None,
    region: Optional[str] = None,
    processed: Optional[bool] = None,
    since_hours: int = 24,
    limit: int = Query(default=50, le=200),
    db: Session = Depends(get_db)
):
    """Get raw signals with filters."""
    since = datetime.utcnow() - timedelta(hours=since_hours)
    
    query = db.query(RawSignal).join(SignalSource).filter(
        RawSignal.fetched_at >= since
    )
    
    if category:
        query = query.filter(SignalSource.category == category)
    
    if region:
        query = query.filter(RawSignal.region.ilike(f"%{region}%"))
    
    if processed is not None:
        query = query.filter(RawSignal.processed == processed)
    
    signals = query.order_by(RawSignal.fetched_at.desc()).limit(limit).all()
    
    return [_signal_to_schema(s) for s in signals]


@router.get("/signals/{signal_id}")
async def get_signal(
    signal_id: int,
    db: Session = Depends(get_db)
):
    """Get single signal details."""
    signal = db.query(RawSignal).filter(RawSignal.id == signal_id).first()
    if not signal:
        raise HTTPException(status_code=404, detail="Signal not found")
    return _signal_to_schema(signal)


# =============================================================================
# EVENTS ENDPOINTS
# =============================================================================

@router.get("/events", response_model=List[CorroboratedEventSchema])
async def get_events(
    min_confidence: float = Query(default=0.5, ge=0, le=1),
    min_severity: float = Query(default=0.0, ge=0, le=1),
    region: Optional[str] = None,
    event_type: Optional[str] = None,
    status: Optional[str] = None,
    since_days: int = 7,
    limit: int = Query(default=50, le=200),
    db: Session = Depends(get_db)
):
    """Get corroborated events."""
    query = db.query(CorroboratedEvent).filter(
        CorroboratedEvent.event_date >= date.today() - timedelta(days=since_days),
        CorroboratedEvent.confidence >= min_confidence,
        CorroboratedEvent.severity >= min_severity,
    )
    
    if region:
        query = query.filter(CorroboratedEvent.region.ilike(f"%{region}%"))
    
    if event_type:
        query = query.filter(CorroboratedEvent.event_type == event_type)
    
    if status:
        query = query.filter(CorroboratedEvent.status == status)
    
    events = query.order_by(CorroboratedEvent.severity.desc()).limit(limit).all()
    
    return [_event_to_schema(e) for e in events]


@router.get("/events/{event_id}")
async def get_event(
    event_id: int,
    db: Session = Depends(get_db)
):
    """Get single event details with signals."""
    event = db.query(CorroboratedEvent).filter(CorroboratedEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    
    result = _event_to_schema(event)
    
    # Get raw signals
    if event.raw_signal_ids:
        signals = db.query(RawSignal).filter(RawSignal.id.in_(event.raw_signal_ids)).all()
        result["signals"] = [_signal_to_schema(s) for s in signals]
    
    return result


@router.get("/events/{event_id}/signals")
async def get_event_signals(
    event_id: int,
    db: Session = Depends(get_db)
):
    """Get all signals for an event."""
    event = db.query(CorroboratedEvent).filter(CorroboratedEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    
    if not event.raw_signal_ids:
        return []
    
    signals = db.query(RawSignal).filter(RawSignal.id.in_(event.raw_signal_ids)).all()
    return [_signal_to_schema(s) for s in signals]


# =============================================================================
# HOTSPOTS ENDPOINTS
# =============================================================================

@router.get("/hotspots", response_model=List[HotspotSchema])
async def get_hotspots(
    status: Optional[str] = None,
    region: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get all hotspots."""
    query = db.query(Hotspot)
    
    if status:
        query = query.filter(Hotspot.status == status)
    
    if region:
        query = query.filter(Hotspot.region.ilike(f"%{region}%"))
    
    hotspots = query.all()
    return [_hotspot_to_schema(h) for h in hotspots]


@router.get("/hotspots/summary")
async def get_hotspots_summary(
    db: Session = Depends(get_db)
):
    """Get hotspots summary for dashboard."""
    tracker = HotspotTracker(db)
    return tracker.get_hotspot_summary()


@router.get("/hotspots/alerts")
async def get_hotspot_alerts(
    db: Session = Depends(get_db)
):
    """Get active hotspot alerts."""
    tracker = HotspotTracker(db)
    return tracker.get_active_alerts()


@router.get("/hotspots/{hotspot_name}")
async def get_hotspot(
    hotspot_name: str,
    db: Session = Depends(get_db)
):
    """Get single hotspot details."""
    hotspot = db.query(Hotspot).filter(Hotspot.name == hotspot_name).first()
    if not hotspot:
        raise HTTPException(status_code=404, detail="Hotspot not found")
    return _hotspot_to_schema(hotspot)


@router.post("/hotspots/{hotspot_name}/update")
async def update_hotspot(
    hotspot_name: str,
    db: Session = Depends(get_db)
):
    """Trigger hotspot update from recent signals."""
    tracker = HotspotTracker(db)
    hotspot = tracker.update_hotspot_from_events(hotspot_name)
    if not hotspot:
        raise HTTPException(status_code=404, detail="Hotspot not found")
    return _hotspot_to_schema(hotspot)


# =============================================================================
# BRIEFS ENDPOINTS
# =============================================================================

@router.get("/brief")
async def get_brief(
    date: Optional[date] = None,
    lang: str = "vi",
    db: Session = Depends(get_db)
):
    """Get market brief for date."""
    if date is None:
        date = date.today()
    
    generator = BriefGenerator(db)
    
    # Try to get existing or generate new
    brief = db.query(IntelligenceBrief).filter(
        IntelligenceBrief.brief_date == date,
        IntelligenceBrief.language == lang,
        IntelligenceBrief.is_latest == True
    ).first()
    
    if not brief:
        brief = generator.generate_brief(date, lang)
    
    return _brief_to_schema(brief)


@router.get("/brief/latest")
async def get_latest_brief(
    lang: str = "vi",
    db: Session = Depends(get_db)
):
    """Get latest brief."""
    generator = BriefGenerator(db)
    brief = generator.get_latest_brief(lang)
    
    if not brief:
        raise HTTPException(status_code=404, detail="No brief found")
    
    return _brief_to_schema(brief)


@router.get("/brief/history")
async def get_brief_history(
    days: int = 7,
    lang: str = "vi",
    db: Session = Depends(get_db)
):
    """Get brief history."""
    generator = BriefGenerator(db)
    briefs = generator.get_brief_history(days, lang)
    return [_brief_to_schema(b) for b in briefs]


# =============================================================================
# STATUS & PIPELINE ENDPOINTS
# =============================================================================

@router.get("/status", response_model=IntelligenceStatusSchema)
async def get_intelligence_status(
    db: Session = Depends(get_db)
):
    """Get overall intelligence platform status."""
    total_sources = db.query(SignalSource).count()
    active_sources = db.query(SignalSource).filter(SignalSource.is_active == True).count()
    total_signals = db.query(RawSignal).count()
    total_events = db.query(CorroboratedEvent).count()
    active_events = db.query(CorroboratedEvent).filter(
        CorroboratedEvent.is_resolved == False
    ).count()
    total_hotspots = db.query(Hotspot).count()
    critical_hotspots = db.query(Hotspot).filter(
        Hotspot.disruption_score >= 70
    ).count()
    
    latest_brief = db.query(IntelligenceBrief).filter(
        IntelligenceBrief.is_latest == True
    ).order_by(IntelligenceBrief.brief_date.desc()).first()
    
    return {
        "total_sources": total_sources,
        "active_sources": active_sources,
        "total_signals": total_signals,
        "total_events": total_events,
        "active_events": active_events,
        "total_hotspots": total_hotspots,
        "critical_hotspots": critical_hotspots,
        "latest_brief": str(latest_brief.brief_date) if latest_brief else None,
    }


@router.post("/pipeline/run", response_model=RunPipelineResponse)
async def run_pipeline(
    request: RunPipelineRequest,
    db: Session = Depends(get_db)
):
    """Run intelligence pipeline manually."""
    results = {}
    
    if request.action in ["ingestion", "all"]:
        results["ingestion"] = run_signal_ingestion(db)
    
    if request.action in ["news", "all"]:
        results["news"] = await run_news_ingestion(db)
    
    if request.action in ["correlation", "all"]:
        results["correlation"] = run_correlation_pipeline(db)
    
    if request.action in ["hotspots", "all"]:
        results["hotspots"] = run_hotspot_update(db)
    
    if request.action in ["brief", "all"]:
        results["brief"] = generate_daily_brief(db)
    
    return RunPipelineResponse(
        success=True,
        message=f"Pipeline '{request.action}' completed",
        results=results
    )


@router.post("/initialize")
async def initialize_intelligence(
    db: Session = Depends(get_db)
):
    """Initialize signal sources and hotspots."""
    sources_count = initialize_sources(db)
    hotspots_count = initialize_hotspots(db)
    
    return {
        "success": True,
        "sources_initialized": sources_count,
        "hotspots_initialized": hotspots_count,
    }


@router.post("/news/ingest")
async def ingest_news(
    db: Session = Depends(get_db)
):
    """
    Ingest news from web scrapers.
    
    Fetches from:
    - Vietnamese: CafeF, VnExpress, VietnamBiz
    - International: Reuters, Bloomberg, CNBC
    """
    try:
        logger.info("[API] Starting news ingestion...")
        result = await run_news_ingestion(db)
        logger.info(f"[API] News ingestion result: {result}")
        
        if "error" in result:
            logger.error(f"[API] News ingestion error: {result['error']}")
            raise HTTPException(status_code=500, detail=result["error"])
        
        return {
            "success": True,
            "fetched": result.get("fetched", 0),
            "saved": result.get("saved", 0),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[NewsIngest] Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/news/ingest-async")
async def ingest_news_async():
    """
    Ingest news from web scrapers (async version).
    
    Fetches from:
    - Vietnamese: CafeF, VnExpress, VietnamBiz
    - International: Reuters, Bloomberg, CNBC
    """
    try:
        from app.services.intelligence.signal_fetcher import _fetch_news_async
        import asyncio
        
        # Run async ingestion
        signals = asyncio.run(_fetch_news_async())
        
        return {
            "success": True,
            "fetched": len(signals),
            "message": f"Fetched {len(signals)} news items. Use /news/ingest to save to database.",
        }
    except Exception as e:
        logger.error(f"[NewsIngestAsync] Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
