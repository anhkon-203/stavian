"""
Intelligence Platform v2.0 - Hotspot Tracker

Track geopolitical hotspots that affect plastics pricing:
- Maritime chokepoints (Red Sea, Suez, Malacca, etc.)
- Conflict zones
- Sanctioned countries
"""

import os
import sys
import json
import logging
from datetime import datetime, date, timedelta
from typing import List, Dict, Optional, Tuple

# Add backend to path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(backend_dir)

from sqlalchemy.orm import Session
from sqlalchemy import and_, func

from app.core.database import SessionLocal
from app.models.intelligence_schema import Hotspot, RawSignal, CorroboratedEvent

logger = logging.getLogger(__name__)


class HotspotTracker:
    """
    Track geopolitical hotspots affecting plastics pricing.
    
    Monitors:
    - Maritime chokepoints (13 major ones)
    - Conflict zones
    - Sanctioned countries
    - Trade route disruptions
    
    Calculates:
    - Disruption score (0-100)
    - Risk level (0.0-1.0)
    - Transit change (week-over-week)
    - Price impact estimate
    """
    
    # Hotspot configurations
    HOTSPOT_CONFIGS = {
        "red_sea": {
            "name": "Red Sea / Bab el-Mandeb",
            "risk_factors": ["houthi_attacks", "transit_volume", "military_activity"],
            "impact_path": "freight_cost",
            "affected_commodities": ["all_resins"],
            "base_risk": 0.3,
            "critical_threshold": 50,
        },
        "bab_el_mandeb": {
            "name": "Bab el-Mandeb Strait",
            "risk_factors": ["transit_volume", "conflict_risk"],
            "impact_path": "freight_cost",
            "affected_commodities": ["all_resins"],
            "base_risk": 0.25,
            "critical_threshold": 50,
        },
        "suez_canal": {
            "name": "Suez Canal",
            "risk_factors": ["congestion", "wait_times", "political_stability"],
            "impact_path": "freight_cost",
            "affected_commodities": ["all_resins"],
            "base_risk": 0.15,
            "critical_threshold": 40,
        },
        "strait_of_malacca": {
            "name": "Strait of Malacca",
            "risk_factors": ["piracy", "congestion", "territorial_disputes"],
            "impact_path": "freight_cost",
            "affected_commodities": ["all_resins"],
            "base_risk": 0.1,
            "critical_threshold": 30,
        },
        "strait_of_hormuz": {
            "name": "Strait of Hormuz",
            "risk_factors": ["iran_tensions", "oil_flow", "military_presence"],
            "impact_path": "feedstock_cost",
            "affected_commodities": ["PE", "PP"],
            "base_risk": 0.35,
            "critical_threshold": 60,
        },
        "panama_canal": {
            "name": "Panama Canal",
            "risk_factors": ["water_level", "queue_length", "climate"],
            "impact_path": "freight_cost",
            "affected_commodities": ["all_resins"],
            "base_risk": 0.2,
            "critical_threshold": 40,
        },
        "south_china_sea": {
            "name": "South China Sea",
            "risk_factors": ["territorial_disputes", "military_activity", "fishing_disputes"],
            "impact_path": "trade_route_risk",
            "affected_commodities": ["all_resins"],
            "base_risk": 0.15,
            "critical_threshold": 50,
        },
    }
    
    # Keyword mapping for risk factor detection
    RISK_KEYWORDS = {
        "houthi_attacks": ["hou", "houthi", "yemen attack", "red sea attack", "bab el-mandeb attack"],
        "transit_volume": ["transit", "vessel count", "shipping", "traffic"],
        "military_activity": ["military", "warship", "navy", "uss", "destroyer"],
        "conflict_risk": ["conflict", "war", "attack", "strike", "clash"],
        "piracy": ["pirat", "armed rob", "attack"],
        "congestion": ["congest", "delay", "queue", "wait", "backlog"],
        "territorial_disputes": ["disput", "claim", "territory", "sCOReef", "spratly", "paracel"],
        "iran_tensions": ["iran", "hormuz", "tension", "sanction", "nuclear"],
        "oil_flow": ["oil flow", "tanker", "lNG", "crude shipment"],
        "water_level": ["drought", "water level", "rainfall", "el niño"],
        "climate": ["drought", "el niño", "la niña", "weather"],
    }
    
    def __init__(self, db: Session = None):
        self.db = db
    
    def get_all_hotspots(self) -> List[Hotspot]:
        """Get all hotspots with current status."""
        return self.db.query(Hotspot).all()
    
    def get_hotspot(self, name: str) -> Optional[Hotspot]:
        """Get hotspot by name."""
        return self.db.query(Hotspot).filter(Hotspot.name == name).first()
    
    def update_hotspot_from_events(self, hotspot_name: str) -> Hotspot:
        """
        Update hotspot status based on recent corroborate events.
        
        Analyzes:
        - Recent signals mentioning the hotspot
        - Active corroborated events in the region
        - Severity and frequency of incidents
        """
        hotspot = self.get_hotspot(hotspot_name)
        if not hotspot:
            logger.warning(f"[HotspotTracker] Hotspot not found: {hotspot_name}")
            return None
        
        config = self.HOTSPOT_CONFIGS.get(hotspot_name, {})
        
        # Get relevant signals from last 48 hours
        recent_signals = self.db.query(RawSignal).filter(
            RawSignal.location.ilike(f"%{hotspot.get('display_name', hotspot_name)}%"),
            RawSignal.fetched_at >= datetime.utcnow() - timedelta(hours=48)
        ).all()
        
        # Get corroborate events for this region
        region = hotspot.region
        recent_events = self.db.query(CorroboratedEvent).filter(
            CorroboratedEvent.region.ilike(f"%{region}%"),
            CorroboratedEvent.is_resolved == False,
            CorroboratedEvent.event_date >= date.today() - timedelta(days=7)
        ).all()
        
        # Calculate risk factors
        risk_factors = self._calculate_risk_factors(
            signals=recent_signals,
            events=recent_events,
            config=config
        )
        
        # Calculate disruption score
        disruption_score = self._calculate_disruption_score(
            risk_factors=risk_factors,
            config=config,
            incident_count=len(recent_events)
        )
        
        # Update hotspot
        hotspot.risk_level = risk_factors.get("overall_risk", 0.0)
        hotspot.disruption_score = disruption_score
        hotspot.active_incidents = len(recent_events)
        hotspot.last_update = datetime.utcnow()
        
        # Update status based on disruption score
        if disruption_score >= config.get("critical_threshold", 50):
            hotspot.status = "disrupted"
            hotspot.urgency = "critical"
        elif disruption_score >= config.get("critical_threshold", 50) * 0.7:
            hotspot.status = "elevated"
            hotspot.urgency = "elevated"
        else:
            hotspot.status = "normal"
            hotspot.urgency = "normal"
        
        # Calculate estimated price impact
        hotspot.estimated_price_impact = self._estimate_price_impact(
            disruption_score=disruption_score,
            impact_path=hotspot.price_impact_path
        )
        
        # Update incident types
        hotspot.incident_types = list(risk_factors.keys())
        
        # Get latest headline
        if recent_events:
            latest_event = sorted(recent_events, key=lambda e: e.event_date, reverse=True)[0]
            hotspot.current_headline = latest_event.headline
            hotspot.current_description = latest_event.description
            hotspot.source_url = latest_event.source_urls[0] if latest_event.source_urls else None
        
        # Update historical risk
        self._update_historical_risk(hotspot)
        
        self.db.commit()
        
        logger.info(f"[HotspotTracker] Updated {hotspot_name}: disruption={disruption_score}, risk={hotspot.risk_level}")
        
        return hotspot
    
    def _calculate_risk_factors(
        self,
        signals: List[RawSignal],
        events: List[CorroboratedEvent],
        config: Dict
    ) -> Dict[str, float]:
        """Calculate individual risk factor scores."""
        risk_factors = {}
        
        # Check each risk factor
        for factor_name, keywords in self.RISK_KEYWORDS.items():
            score = 0.0
            count = 0
            
            # Check signals
            for signal in signals:
                text = (signal.headline + " " + (signal.summary or "")).lower()
                if any(kw.lower() in text for kw in keywords):
                    score += 1.0
                    count += 1
            
            # Check events
            for event in events:
                text = (event.headline + " " + (event.description or "")).lower()
                if any(kw.lower() in text for kw in keywords):
                    score += 2.0  # Events weighted higher
                    count += 1
            
            # Normalize to 0-1
            if count > 0:
                risk_factors[factor_name] = min(1.0, score / (len(signals) + len(events) * 2 + 1))
            else:
                risk_factors[factor_name] = 0.0
        
        # Calculate overall risk
        if risk_factors:
            # Weighted average based on factor importance
            weights = {
                "houthi_attacks": 0.3,
                "iran_tensions": 0.25,
                "military_activity": 0.15,
                "conflict_risk": 0.15,
                "piracy": 0.05,
                "congestion": 0.05,
                "territorial_disputes": 0.05,
            }
            
            overall_risk = sum(
                risk_factors.get(factor, 0) * weights.get(factor, 0.1)
                for factor in risk_factors
            )
            overall_risk += config.get("base_risk", 0.1)
            risk_factors["overall_risk"] = min(1.0, overall_risk)
        
        return risk_factors
    
    def _calculate_disruption_score(
        self,
        risk_factors: Dict[str, float],
        config: Dict,
        incident_count: int
    ) -> float:
        """
        Calculate disruption score (0-100).
        
        Combines:
        - Risk factor scores (weighted)
        - Incident count
        - Base risk
        """
        # Risk factor contribution (max 60 points)
        risk_score = sum(risk_factors.values()) / len(risk_factors) if risk_factors else 0
        risk_contribution = risk_score * 60
        
        # Incident contribution (max 30 points)
        incident_contribution = min(30, incident_count * 10)
        
        # Base risk contribution (max 10 points)
        base_risk_contribution = config.get("base_risk", 0.1) * 100
        
        total_score = risk_contribution + incident_contribution + base_risk_contribution
        
        return min(100, max(0, total_score))
    
    def _estimate_price_impact(self, disruption_score: float, impact_path: str) -> float:
        """
        Estimate price impact in $/ton based on disruption score.
        
        Impact paths:
        - freight_cost: Red Sea, Suez, Malacca disruptions
        - feedstock_cost: Hormuz, oil disruptions
        - trade_route_risk: South China Sea, geopolitical
        """
        impact_ranges = {
            "freight_cost": (0, 35),  # $0-35/ton
            "feedstock_cost": (0, 50),  # $0-50/ton
            "trade_route_risk": (0, 20),  # $0-20/ton
        }
        
        low, high = impact_ranges.get(impact_path, (0, 25))
        
        # Scale by disruption score
        if disruption_score < 30:
            return 0
        elif disruption_score < 50:
            return low + (high - low) * 0.3
        elif disruption_score < 70:
            return low + (high - low) * 0.6
        else:
            return low + (high - low) * 0.9
    
    def _update_historical_risk(self, hotspot: Hotspot):
        """Update historical risk data (last 30 days)."""
        # Get recent risk scores from historical data
        historical = hotspot.historical_risk or []
        
        # Add current risk
        historical.append({
            "date": datetime.utcnow().isoformat(),
            "risk_level": hotspot.risk_level,
            "disruption_score": hotspot.disruption_score,
            "status": hotspot.status,
        })
        
        # Keep last 30 days
        cutoff = datetime.utcnow() - timedelta(days=30)
        historical = [
            h for h in historical
            if datetime.fromisoformat(h["date"]) >= cutoff
        ]
        
        hotspot.historical_risk = historical
    
    def update_all_hotspots(self) -> List[Hotspot]:
        """Update status for all hotspots."""
        updated = []
        
        for hotspot_name in self.HOTSPOT_CONFIGS.keys():
            hotspot = self.update_hotspot_from_events(hotspot_name)
            if hotspot:
                updated.append(hotspot)
        
        return updated
    
    def get_active_alerts(self) -> List[Dict]:
        """Get all hotspots with active alerts."""
        hotspots = self.db.query(Hotspot).filter(
            Hotspot.is_alert_active == True,
            Hotspot.status.in_(["disrupted", "elevated"])
        ).all()
        
        return [
            {
                "hotspot_id": h.id,
                "name": h.name,
                "display_name": h.display_name,
                "status": h.status,
                "risk_level": h.risk_level,
                "disruption_score": h.disruption_score,
                "estimated_impact": h.estimated_price_impact,
                "triggered_at": h.alert_triggered_at.isoformat() if h.alert_triggered_at else None,
            }
            for h in hotspots
        ]
    
    def get_hotspot_summary(self) -> Dict:
        """Get summary of all hotspots for dashboard."""
        hotspots = self.get_all_hotspots()
        
        total = len(hotspots)
        disrupted = sum(1 for h in hotspots if h.status == "disrupted")
        elevated = sum(1 for h in hotspots if h.status == "elevated")
        normal = sum(1 for h in hotspots if h.status == "normal")
        
        avg_risk = sum(h.risk_level for h in hotspots) / total if total else 0
        avg_disruption = sum(h.disruption_score for h in hotspots) / total if total else 0
        
        # Critical hotspots
        critical = [
            {
                "name": h.name,
                "display_name": h.display_name,
                "risk_level": h.risk_level,
                "disruption_score": h.disruption_score,
            }
            for h in hotspots
            if h.disruption_score >= 70
        ]
        
        return {
            "total_hotspots": total,
            "status_breakdown": {
                "disrupted": disrupted,
                "elevated": elevated,
                "normal": normal,
            },
            "average_risk": round(avg_risk, 2),
            "average_disruption": round(avg_disruption, 1),
            "critical_hotspots": critical,
            "active_alerts": len(self.get_active_alerts()),
        }


def run_hotspot_update(db=None) -> Dict:
    """Run hotspot update as scheduled task."""
    db_created = False
    if db is None:
        db = SessionLocal()
        db_created = True
    
    try:
        tracker = HotspotTracker(db)
        updated = tracker.update_all_hotspots()
        
        logger.info(f"[HotspotUpdate] Updated {len(updated)} hotspots")
        
        return {
            "updated": len(updated),
            "summary": tracker.get_hotspot_summary(),
        }
        
    except Exception as e:
        logger.error(f"[HotspotUpdate] Error: {e}", exc_info=True)
        return {"error": str(e)}
    finally:
        if db_created:
            db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    result = run_hotspot_update()
    print(f"Result: {result}")
