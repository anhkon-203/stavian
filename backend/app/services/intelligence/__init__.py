"""
Intelligence Platform v2.0 - Services

Core intelligence services:
- signal_fetcher: Fetch signals from multiple sources
- correlation_engine: Corroboration and event detection
- hotspot_tracker: Geopolitical hotspot monitoring
- brief_generator: Daily market brief generation
"""

from app.services.intelligence.signal_fetcher import (
    SignalFetcher,
    SignalSources,
    run_signal_ingestion,
    run_news_ingestion,
    initialize_sources,
    initialize_hotspots,
)

from app.services.intelligence.correlation_engine import (
    CorrelationEngine,
    CausalReasoningEngine,
    run_correlation_pipeline,
)

from app.services.intelligence.hotspot_tracker import (
    HotspotTracker,
    run_hotspot_update,
)

from app.services.intelligence.brief_generator import (
    BriefGenerator,
    generate_daily_brief,
)

__all__ = [
    "SignalFetcher",
    "SignalSources",
    "run_signal_ingestion",
    "initialize_sources",
    "initialize_hotspots",
    "CorrelationEngine",
    "CausalReasoningEngine",
    "run_correlation_pipeline",
    "HotspotTracker",
    "run_hotspot_update",
    "BriefGenerator",
    "generate_daily_brief",
]
