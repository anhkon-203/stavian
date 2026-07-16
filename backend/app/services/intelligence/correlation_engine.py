"""
Intelligence Platform v2.0 - Correlation Engine

Core engine for:
- Multi-source signal corroboration
- Event deduplication and grouping
- Impact assessment on plastics market
- Causal reasoning generation
"""

import os
import sys
import json
import logging
from datetime import datetime, date, timedelta
from typing import List, Dict, Optional, Tuple
from collections import defaultdict
import hashlib

import numpy as np
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func

# Add backend to path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(backend_dir)

from app.models.intelligence_schema import (
    SignalSource,
    RawSignal,
    CorroboratedEvent,
    Hotspot,
    IntelligenceBrief,
    create_event_hash,
    SOURCE_WEIGHTS,
    EVENT_IMPACT_MAP,
)
from app.core.database import SessionLocal

logger = logging.getLogger(__name__)

# Configuration
CORROBORATION_THRESHOLD = 3  # Minimum 3 sources to confirm event
MAX_SOURCES_FOR_EVENT = 5   # Maximum sources per event
SIGNAL_GROUPING_WINDOW_HOURS = 24  # Group signals within 24h window
SIMILARITY_THRESHOLD = 0.7  # Text similarity threshold for grouping


class CorrelationEngine:
    """
    Core correlation engine for intelligence platform.
    
    Responsibilities:
    1. Process incoming raw signals
    2. Group similar signals by content similarity
    3. Build corroboration matrix across sources
    4. Create corroborated events when threshold met
    5. Assess impact on plastics market
    6. Generate causal reasoning
    """
    
    def __init__(self, db: Session = None):
        self.db = db
        self._sources_cache = None
    
    @property
    def sources(self) -> Dict[str, SignalSource]:
        """Lazy load sources cache."""
        if self._sources_cache is None:
            self._sources_cache = {s.name: s for s in self.db.query(SignalSource).all()}
        return self._sources_cache
    
    def get_source(self, name: str) -> Optional[SignalSource]:
        """Get or create signal source."""
        if name not in self.sources:
            # Create new source
            source = SignalSource(
                name=name,
                display_name=name,
                category="news",
                source_type="rss",
                is_active=True,
            )
            self.db.add(source)
            self.db.flush()
            self._sources_cache[name] = source
        return self.sources[name]
    
    def process_signals(self, signals: List[RawSignal]) -> List[CorroboratedEvent]:
        """
        Main entry point: process raw signals into corroborated events.
        
        Args:
            signals: List of RawSignal objects
            
        Returns:
            List of new CorroboratedEvent objects created
        """
        if not signals:
            return []
        
        logger.info(f"[CorrelationEngine] Processing {len(signals)} raw signals")
        
        # Step 1: Group signals by content similarity
        groups = self._group_signals(signals)
        logger.info(f"[CorrelationEngine] Grouped into {len(groups)} groups")
        
        # Step 2: Build corroboration for each group
        corroborated_events = []
        for group_key, group_signals in groups.items():
            corroboration = self._build_corroboration_matrix(group_signals)
            
            # Only create event if threshold met
            if corroboration['confirming'] >= CORROBORATION_THRESHOLD:
                event = self._create_corroborated_event(group_signals, corroboration)
                
                # Assess impact
                impact = self._assess_impact(event)
                event.estimated_price_impact_low = impact.get('low')
                event.estimated_price_impact_high = impact.get('high')
                event.price_impact_direction = impact.get('direction')
                event.impact_confidence = impact.get('confidence')
                event.time_to_market = impact.get('time_to_market')
                event.affected_commodities = impact.get('affected_commodities')
                
                # Set status based on severity
                if event.severity >= 0.7:
                    event.urgency = "critical"
                elif event.severity >= 0.5:
                    event.urgency = "elevated"
                
                corroborated_events.append(event)
                logger.info(f"[CorrelationEngine] Created corroborated event: {event.headline[:50]}... (sources: {corroboration['confirming']})")
        
        return corroborated_events
    
    def _group_signals(self, signals: List[RawSignal]) -> Dict[str, List[RawSignal]]:
        """
        Group signals by content similarity and time window.
        Uses TF-IDF similarity for text matching.
        """
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
        
        if len(signals) <= 1:
            return {0: signals}
        
        # Extract text for comparison
        texts = []
        for s in signals:
            text = f"{s.headline} {s.summary or ''} {s.location or ''}"
            texts.append(text)
        
        try:
            # Compute TF-IDF similarity
            vectorizer = TfidfVectorizer(max_features=1000, ngram_range=(1, 2))
            tfidf_matrix = vectorizer.fit_transform(texts)
            similarity_matrix = cosine_similarity(tfidf_matrix)
            
            # Group by connected components
            groups = defaultdict(list)
            assigned = set()
            
            for i in range(len(signals)):
                if i in assigned:
                    continue
                
                group_id = len(groups)
                groups[group_id] = [signals[i]]
                assigned.add(i)
                
                # Find similar signals
                for j in range(i + 1, len(signals)):
                    if j in assigned:
                        continue
                    
                    # Check time window
                    time_diff = abs(
                        (signals[i].event_timestamp or signals[i].fetched_at) -
                        (signals[j].event_timestamp or signals[j].fetched_at)
                    ).total_seconds() / 3600  # hours
                    
                    if time_diff > SIGNAL_GROUPING_WINDOW_HOURS:
                        continue
                    
                    # Check similarity
                    if similarity_matrix[i][j] >= SIMILARITY_THRESHOLD:
                        groups[group_id].append(signals[j])
                        assigned.add(j)
            
            return dict(groups)
            
        except Exception as e:
            logger.warning(f"[CorrelationEngine] TF-IDF grouping failed: {e}, using fallback")
            # Fallback: group by location if available
            return self._group_by_location(signals)
    
    def _group_by_location(self, signals: List[RawSignal]) -> Dict[str, List[RawSignal]]:
        """Fallback grouping by location."""
        groups = defaultdict(list)
        for s in signals:
            key = s.location or "unknown"
            groups[key].append(s)
        return dict(groups)
    
    def _build_corroboration_matrix(self, signals: List[RawSignal]) -> Dict:
        """
        Build corroboration matrix for a group of signals.
        
        Returns:
            Dict with:
            - sources: {source_name: {signal, weight, confirmed, timestamp}}
            - total: total sources
            - confirming: sources confirming
            - confidence: weighted confidence score
            - source_names: list of source names
        """
        sources = {}
        
        for signal in signals:
            # Get source info
            source_name = signal.source.name if signal.source else "unknown"
            weight = SOURCE_WEIGHTS.get(source_name, 0.5)
            
            # Override with source reliability if available
            if signal.source and signal.source.reliability_weight:
                weight = signal.source.reliability_weight
            
            sources[source_name] = {
                'signal': signal,
                'weight': weight,
                'confirmed': True,  # Signal exists = confirmed
                'timestamp': signal.event_timestamp or signal.fetched_at,
                'headline': signal.headline,
            }
        
        # Calculate weighted confidence
        total_weight = sum(s['weight'] for s in sources.values())
        confirming_weight = sum(s['weight'] for s in sources.values() if s['confirmed'])
        
        return {
            'sources': sources,
            'total': len(sources),
            'confirming': sum(1 for s in sources.values() if s['confirmed']),
            'confidence': confirming_weight / total_weight if total_weight > 0 else 0,
            'source_names': list(sources.keys()),
            'source_weights': {k: v['weight'] for k, v in sources.items()},
        }
    
    def _create_corroborated_event(
        self, 
        signals: List[RawSignal], 
        corroboration: Dict
    ) -> CorroboratedEvent:
        """Create CorroboratedEvent from signal group."""
        
        # Use first signal as primary
        primary = signals[0]
        
        # Generate unique hash
        event_hash = create_event_hash(
            primary.headline,
            (primary.event_timestamp or datetime.utcnow()).date(),
            primary.region or ""
        )
        
        # Check if already exists
        existing = self.db.query(CorroboratedEvent).filter(
            CorroboratedEvent.event_hash == event_hash
        ).first()
        
        if existing:
            # Update existing event
            return self._update_existing_event(existing, signals, corroboration)
        
        # Create new event
        event = CorroboratedEvent(
            event_hash=event_hash,
            headline=primary.headline,
            description=self._generate_description(signals),
            event_date=(primary.event_timestamp or datetime.utcnow()).date(),
            region=primary.region,
            event_type=self._classify_event_type(signals),
            event_subtype=self._classify_event_subtype(signals),
            total_sources=corroboration['total'],
            confirming_sources=corroboration['confirming'],
            source_names=corroboration['source_names'],
            source_ids=[s.source.id for s in signals if s.source],
            raw_signal_ids=[s.id for s in signals],
            confidence=corroboration['confidence'],
            severity=self._calculate_severity(signals, corroboration),
            source_urls=[s.source_url for s in signals if s.source_url],
            status="active",
        )
        
        self.db.add(event)
        self.db.flush()
        
        return event
    
    def _update_existing_event(
        self,
        event: CorroboratedEvent,
        signals: List[RawSignal],
        corroboration: Dict
    ) -> CorroboratedEvent:
        """Update existing event with new signals."""
        
        # Add new sources
        existing_sources = set(event.source_names or [])
        new_sources = [s for s in corroboration['source_names'] if s not in existing_sources]
        
        if new_sources:
            event.source_names = list(existing_sources) + new_sources
            event.confirming_sources = len(event.source_names)
            event.total_sources = len(event.source_names)
            event.last_confirmed_at = datetime.utcnow()
            
            # Recalculate confidence
            weights = [SOURCE_WEIGHTS.get(s, 0.5) for s in event.source_names]
            event.confidence = sum(weights) / len(weights) if weights else 0
        
        # Add new raw signals
        existing_signal_ids = set(event.raw_signal_ids or [])
        event.raw_signal_ids = list(existing_signal_ids | {s.id for s in signals})
        
        return event
    
    def _generate_description(self, signals: List[RawSignal]) -> str:
        """Generate coherent description from multiple signals."""
        descriptions = []
        for s in signals[:3]:  # Take first 3
            if s.summary:
                descriptions.append(s.summary)
            elif s.content:
                descriptions.append(s.content[:200])
        
        if descriptions:
            return " | ".join(descriptions)
        return signals[0].headline
    
    def _classify_event_type(self, signals: List[RawSignal]) -> str:
        """Classify event type from signal content."""
        text = " ".join([s.headline.lower() + " " + (s.summary or "").lower() for s in signals])
        
        # Check keywords for classification
        if any(kw in text for kw in ["freight", "shipping", "port", "canal", "vessel", "route"]):
            if any(kw in text for kw in ["attack", "disrupt", "close", "congestion", "delay"]):
                return "freight_disruption"
        
        if any(kw in text for kw in ["oil", "brent", "crude", "naphtha", "feedstock"]):
            if any(kw in text for kw in ["price", "surge", "jump", "rise", "increase"]):
                return "feedstock_price_shock"
        
        if any(kw in text for kw in ["tariff", "tax", "quota", "duty", "anti-dumping"]):
            return "trade_policy_change"
        
        if any(kw in text for kw in ["sanction", "ban", "restrict", "embargo"]):
            return "geopolitical_sanction"
        
        if any(kw in text for kw in ["war", "conflict", "attack", "military", "strike"]):
            return "conflict"
        
        if any(kw in text for kw in ["plant", "factory", "shutdown", "maintenance", "capacity", "output"]):
            return "capacity_change"
        
        if any(kw in text for kw in ["demand", "consumption", "order", "purchase"]):
            if any(kw in text for kw in ["drop", "fall", "decline", "slow"]):
                return "demand_shock"
            return "demand_shift"
        
        return "market_event"
    
    def _classify_event_subtype(self, signals: List[RawSignal]) -> str:
        """More specific subtype classification."""
        text = " ".join([s.headline.lower() + " " + (s.summary or "").lower() for s in signals])
        
        if "hou" in text or "yemen" in text:
            return "houthi_attack"
        if "suez" in text:
            return "suez_canal"
        if "panama" in text:
            return "panama_canal"
        if "malacca" in text:
            return "malacca_strait"
        if "red sea" in text or "bab el" in text:
            return "red_sea_disruption"
        if "iran" in text or "hormuz" in text:
            return "iran_tensions"
        
        return None
    
    def _calculate_severity(self, signals: List[RawSignal], corroboration: Dict) -> float:
        """Calculate event severity (0.0-1.0)."""
        # Base from corroboration (more sources = more confident)
        source_factor = min(1.0, corroboration['confirming'] / 3)
        
        # Check for severity keywords
        text = " ".join([s.headline.lower() + " " + (s.summary or "").lower() for s in signals])
        
        severity_keywords = {
            'critical': 0.9,
            'severe': 0.8,
            'major': 0.7,
            'significant': 0.6,
            'moderate': 0.5,
            'low': 0.3,
        }
        
        severity_score = 0.5
        for kw, score in severity_keywords.items():
            if kw in text:
                severity_score = max(severity_score, score)
                break
        
        # Adjust by location (chokepoints are more critical)
        locations = set(s.location for s in signals if s.location)
        critical_locations = {"red sea", "bab el-mandeb", "suez", "hormuz", "malacca"}
        if locations & critical_locations:
            severity_score = min(1.0, severity_score + 0.1)
        
        # Combine
        final_severity = (severity_score * 0.6) + (source_factor * 0.4)
        
        return round(final_severity, 2)
    
    def _assess_impact(self, event: CorroboratedEvent) -> Dict:
        """
        Assess price impact on plastics market.
        
        Returns:
            Dict with:
            - low: low estimate ($/ton)
            - high: high estimate ($/ton)
            - direction: "bullish", "bearish", "neutral"
            - confidence: confidence score
            - time_to_market: "immediate", "1-2 weeks", etc.
            - affected_commodities: ["PP", "PE", "all_resins"]
        """
        event_type = event.event_type
        severity = event.severity
        
        # Get impact template
        impact_template = EVENT_IMPACT_MAP.get(
            event_type, 
            EVENT_IMPACT_MAP.get("market_event", {
                "affected_commodities": ["all_resins"],
                "price_impact_range": (5, 15),
                "direction": "neutral",
                "time_to_market": "delayed",
                "weight": 0.5,
            })
        )
        
        low, high = impact_template["price_impact_range"]
        
        # Adjust by severity
        adjusted_low = low * severity
        adjusted_high = high * severity
        
        # Direction-specific adjustments
        direction = impact_template["direction"]
        if direction == "bearish":
            adjusted_low, adjusted_high = adjusted_high, adjusted_low
            adjusted_low = -abs(adjusted_low)
            adjusted_high = -abs(adjusted_high)
        
        return {
            "low": round(adjusted_low, 2),
            "high": round(adjusted_high, 2),
            "direction": direction,
            "confidence": event.confidence or 0.5,
            "time_to_market": impact_template["time_to_market"],
            "affected_commodities": impact_template["affected_commodities"],
        }
    
    def get_active_events(
        self, 
        min_confidence: float = 0.5,
        min_severity: float = 0.0,
        region: Optional[str] = None,
        event_type: Optional[str] = None,
        since_days: int = 7
    ) -> List[CorroboratedEvent]:
        """Get active corroborated events with filters."""
        query = self.db.query(CorroboratedEvent).filter(
            CorroboratedEvent.is_resolved == False,
            CorroboratedEvent.event_date >= date.today() - timedelta(days=since_days),
            CorroboratedEvent.confidence >= min_confidence,
            CorroboratedEvent.severity >= min_severity,
        )
        
        if region:
            query = query.filter(CorroboratedEvent.region.ilike(f"%{region}%"))
        
        if event_type:
            query = query.filter(CorroboratedEvent.event_type == event_type)
        
        return query.order_by(CorroboratedEvent.severity.desc()).all()
    
    def get_signals_for_event(self, event: CorroboratedEvent) -> List[RawSignal]:
        """Get all raw signals for a corroborated event."""
        if not event.raw_signal_ids:
            return []
        
        return self.db.query(RawSignal).filter(
            RawSignal.id.in_(event.raw_signal_ids)
        ).all()


class CausalReasoningEngine:
    """
    Generate causal reasoning for events.
    Uses LLM to explain "TẠI SAO tin này ảnh hưởng đến giá nhựa".
    """
    
    def __init__(self, db: Session = None):
        self.db = db
    
    def generate_analysis(self, event: CorroboratedEvent) -> Dict:
        """
        Generate full causal analysis for an event.
        
        Returns:
            Dict with causal_chain, price_estimate, alternative_scenarios, etc.
        """
        from app.core.config import settings
        from openai import OpenAI
        
        if not settings.LLM_API_KEY:
            logger.warning("[CausalReasoning] LLM not configured, returning basic analysis")
            return self._generate_basic_analysis(event)
        
        try:
            client = OpenAI(
                api_key=settings.LLM_API_KEY,
                base_url=settings.LLM_BASE_URL
            )
            
            prompt = self._build_analysis_prompt(event)
            
            response = client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=[
                    {"role": "system", "content": "You are a senior petrochemical market analyst. Respond ONLY with valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                response_format={"type": "json_object"}
            )
            
            content = response.choices[0].message.content
            analysis = json.loads(content)
            
            return analysis
            
        except Exception as e:
            logger.error(f"[CausalReasoning] Failed to generate analysis: {e}")
            return self._generate_basic_analysis(event)
    
    def _build_analysis_prompt(self, event: CorroboratedEvent) -> str:
        """Build prompt for causal analysis."""
        return f"""You are a senior petrochemical market analyst. Analyze the following event and explain its causal impact on plastic resin prices (PP, PE, PVC).

EVENT DETAILS:
- Headline: {event.headline}
- Description: {event.description or 'N/A'}
- Region: {event.region or 'Global'}
- Event Type: {event.event_type}
- Severity: {event.severity} (0-1 scale)
- Confidence: {event.confidence or 0.5} (0-1 scale)
- Affected Commodities: {event.affected_commodities or ['all_resins']}
- Price Impact Estimate: ${event.estimated_price_impact_low or 0} - ${event.estimated_price_impact_high or 0}/ton
- Direction: {event.price_impact_direction or 'neutral'}

Provide a JSON response with this structure:
{{
    "causal_chain": {{
        "trigger": "What happened (1 sentence)",
        "transmission": "How it transmits through supply chain (1-2 sentences)",
        "market_impact": "How it affects PP/PE/PVC prices (1-2 sentences)",
        "timeline": "When will impact be felt (immediate/delayed)"
    }},
    "price_estimate": {{
        "low": 0,
        "mid": 0,
        "high": 0,
        "currency": "USD",
        "timeframe": "weeks"
    }},
    "confidence": 0.0,
    "alternative_scenarios": [
        {{
            "scenario": "What if situation escalates",
            "price_impact": "+$X/ton",
            "probability": 0.0
        }}
    ],
    "historical_precedent": {{
        "similar_event": "Event name",
        "date": "YYYY-MM-DD",
        "price_impact": "+X%",
        "duration": "X weeks"
    }},
    "recommended_actions": [
        "HOLD inventory",
        "Monitor freight rates"
    ]
}}
"""
    
    def _generate_basic_analysis(self, event: CorroboratedEvent) -> Dict:
        """Generate basic analysis without LLM."""
        impact = EVENT_IMPACT_MAP.get(event.event_type, EVENT_IMPACT_MAP["market_event"])
        
        low = event.estimated_price_impact_low or impact["price_impact_range"][0]
        high = event.estimated_price_impact_high or impact["price_impact_range"][1]
        
        return {
            "causal_chain": {
                "trigger": event.headline[:100],
                "transmission": f"Event type: {event.event_type}",
                "market_impact": f"Affects: {event.affected_commodities}",
                "timeline": impact["time_to_market"]
            },
            "price_estimate": {
                "low": low,
                "mid": (low + high) / 2,
                "high": high,
                "currency": "USD",
                "timeframe": "weeks"
            },
            "confidence": event.confidence or 0.5,
            "alternative_scenarios": [],
            "historical_precedent": None,
            "recommended_actions": ["Monitor market closely"]
        }
    
    def update_event_with_analysis(self, event: CorroboratedEvent) -> CorroboratedEvent:
        """Update event with causal reasoning analysis."""
        analysis = self.generate_analysis(event)
        
        event.causal_mechanism = (
            f"{analysis['causal_chain']['trigger']}. "
            f"{analysis['causal_chain']['transmission']}. "
            f"{analysis['causal_chain']['market_impact']}"
        )
        event.market_impact_analysis = json.dumps(analysis, indent=2)
        event.recommended_actions = analysis.get("recommended_actions", [])
        event.alternative_scenarios = analysis.get("alternative_scenarios", [])
        event.historical_precedent = analysis.get("historical_precedent")
        
        return event


def run_correlation_pipeline(db: Session = None) -> Dict:
    """
    Run the full correlation pipeline.
    Called by scheduler or manually.
    
    Returns:
        Dict with processing results
    """
    db_created = False
    if db is None:
        db = SessionLocal()
        db_created = True
    
    try:
        engine = CorrelationEngine(db)
        
        # Get unprocessed signals from last 48 hours
        signals = db.query(RawSignal).filter(
            RawSignal.processed == False,
            RawSignal.fetched_at >= datetime.utcnow() - timedelta(hours=48)
        ).all()
        
        logger.info(f"[CorrelationPipeline] Found {len(signals)} unprocessed signals")
        
        if not signals:
            return {"processed": 0, "events_created": 0}
        
        # Process signals
        events = engine.process_signals(signals)
        
        # Mark signals as processed
        for signal in signals:
            signal.processed = True
            signal.processed_at = datetime.utcnow()
        
        # Generate causal reasoning for high-severity events
        causal_engine = CausalReasoningEngine(db)
        for event in events:
            if event.severity >= 0.6:
                causal_engine.update_event_with_analysis(event)
        
        db.commit()
        
        logger.info(f"[CorrelationPipeline] Created {len(events)} corroborated events")
        
        return {
            "processed": len(signals),
            "events_created": len(events),
            "events": [e.id for e in events]
        }
        
    except Exception as e:
        logger.error(f"[CorrelationPipeline] Error: {e}", exc_info=True)
        if db_created:
            db.rollback()
        return {"error": str(e)}
    finally:
        if db_created:
            db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    result = run_correlation_pipeline()
    print(f"Result: {result}")
