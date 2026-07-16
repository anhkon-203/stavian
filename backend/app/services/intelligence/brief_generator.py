"""
Intelligence Platform v2.0 - Brief Generator

Generate daily market briefs summarizing all intelligence signals.
"""

import os
import sys
import json
import logging
from datetime import datetime, date, timedelta
from typing import List, Dict, Optional

# Add backend to path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(backend_dir)

from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.database import SessionLocal
from app.models.intelligence_schema import (
    CorroboratedEvent,
    Hotspot,
    IntelligenceBrief,
    SignalSource,
)
from app.models.schema import PriceData
from app.services.intelligence.hotspot_tracker import HotspotTracker

logger = logging.getLogger(__name__)


class BriefGenerator:
    """
    Generate daily AI market brief.
    
    Summarizes:
    - Bullish/bearish signals
    - Active hotspots
    - Price indicators
    - Recommendations
    """
    
    def __init__(self, db: Session = None):
        self.db = db
        self.hotspot_tracker = HotspotTracker(db)
    
    def generate_brief(
        self, 
        brief_date: date = None, 
        language: str = "vi"
    ) -> IntelligenceBrief:
        """Generate daily brief for given date."""
        
        if brief_date is None:
            brief_date = date.today()
        
        # Check if brief already exists
        existing = self.db.query(IntelligenceBrief).filter(
            IntelligenceBrief.brief_date == brief_date,
            IntelligenceBrief.language == language
        ).first()
        
        if existing and existing.is_latest:
            logger.info(f"[BriefGenerator] Brief already exists for {brief_date}")
            return existing
        
        # Generate new brief
        brief = self._build_brief(brief_date, language)
        
        # Mark old briefs as not latest
        self.db.query(IntelligenceBrief).filter(
            IntelligenceBrief.brief_date == brief_date,
            IntelligenceBrief.language == language,
            IntelligenceBrief.id != brief.id
        ).update({"is_latest": False})
        
        self.db.commit()
        return brief
    
    def _build_brief(
        self, 
        brief_date: date, 
        language: str
    ) -> IntelligenceBrief:
        """Build the brief content."""
        
        # Get events from last 48 hours
        since = brief_date - timedelta(days=2)
        events = self.db.query(CorroboratedEvent).filter(
            CorroboratedEvent.event_date >= since,
            CorroboratedEvent.is_resolved == False,
        ).order_by(CorroboratedEvent.severity.desc()).all()
        
        # Get active hotspots
        hotspots = self.hotspot_tracker.get_all_hotspots()
        
        # Get price indicators
        price_data = self._get_price_indicators(brief_date)
        
        # Categorize signals
        bullish = []
        bearish = []
        neutral = []
        
        for event in events:
            if event.price_impact_direction == "bullish":
                bullish.append(self._event_to_signal_summary(event))
            elif event.price_impact_direction == "bearish":
                bearish.append(self._event_to_signal_summary(event))
            else:
                neutral.append(self._event_to_signal_summary(event))
        
        # Calculate corroboration stats
        total_signals = len(events)
        high_confidence = sum(1 for e in events if (e.confidence or 0) >= 0.7)
        corroboration_rate = high_confidence / total_signals if total_signals > 0 else 0
        
        # Generate recommendation
        recommendation, confidence, rationale = self._generate_recommendation(
            bullish, bearish, hotspots, price_data
        )
        
        # Build executive summary
        summary = self._build_executive_summary(
            bullish, bearish, hotspots, price_data, language
        )
        
        # Create brief
        brief = IntelligenceBrief(
            brief_date=brief_date,
            language=language,
            executive_summary=summary,
            recommendation=recommendation,
            recommendation_confidence=confidence,
            recommendation_rationale=rationale,
            bullish_signals=bullish[:5],  # Top 5
            bearish_signals=bearish[:5],
            neutral_signals=neutral[:5],
            top_events=[
                {
                    "id": e.id,
                    "headline": e.headline[:100],
                    "severity": e.severity,
                    "type": e.event_type,
                }
                for e in events[:10]
            ],
            active_hotspots=self._get_hotspot_summary_list(hotspots),
            price_indicators=price_data.get("current"),
            price_indicators_change=price_data.get("change"),
            total_signals_processed=total_signals,
            corroborated_events=high_confidence,
            corroboration_rate=corroboration_rate,
            cited_events=[e.id for e in events[:20]],
            data_freshness="All sources < 1 hour",
            version=1,
            is_latest=True,
        )
        
        self.db.add(brief)
        self.db.flush()
        
        logger.info(f"[BriefGenerator] Generated brief for {brief_date}: {recommendation}")
        
        return brief
    
    def _event_to_signal_summary(self, event: CorroboratedEvent) -> Dict:
        """Convert event to signal summary format."""
        return {
            "id": event.id,
            "headline": event.headline[:100],
            "type": event.event_type,
            "region": event.region,
            "severity": event.severity,
            "confidence": event.confidence,
            "price_impact": f"${event.estimated_price_impact_low or 0}-{event.estimated_price_impact_high or 0}/ton",
            "direction": event.price_impact_direction,
            "sources": event.source_names[:3] if event.source_names else [],
            "time_impact": event.time_to_market,
        }
    
    def _get_price_indicators(self, brief_date: date) -> Dict:
        """Get current price indicators and changes."""
        # Get current and previous week data
        current = self.db.query(PriceData).filter(
            PriceData.date <= brief_date
        ).order_by(PriceData.date.desc()).first()
        
        previous = self.db.query(PriceData).filter(
            PriceData.date <= brief_date - timedelta(days=7)
        ).order_by(PriceData.date.desc()).first()
        
        result = {
            "current": {},
            "change": {}
        }
        
        if current:
            result["current"] = {
                "brent": current.price_brent,
                "naphtha": current.price_naphtha,
                "freight_index": current.freight_index,
                "usd_vnd": current.usd_vnd,
            }
        
        if current and previous:
            for field in ["price_brent", "price_naphtha", "freight_index", "usd_vnd"]:
                current_val = getattr(current, field, 0)
                previous_val = getattr(previous, field, 0)
                if previous_val and previous_val != 0:
                    change_pct = ((current_val - previous_val) / previous_val) * 100
                    result["change"][field] = f"{change_pct:+.1f}%"
        
        return result
    
    def _get_hotspot_summary_list(self, hotspots: List[Hotspot]) -> List[Dict]:
        """Convert hotspots to summary list."""
        return [
            {
                "name": h.name,
                "display_name": h.display_name,
                "status": h.status,
                "risk_level": h.risk_level,
                "disruption_score": h.disruption_score,
                "region": h.region,
                "estimated_impact": h.estimated_price_impact,
            }
            for h in hotspots
            if h.status != "normal"
        ]
    
    def _generate_recommendation(
        self,
        bullish: List[Dict],
        bearish: List[Dict],
        hotspots: List[Hotspot],
        price_data: Dict
    ) -> tuple:
        """
        Generate trading/inventory recommendation based on signals.
        
        Returns:
            Tuple of (recommendation, confidence, rationale)
        """
        # Count weighted signals
        bullish_score = sum(
            s["severity"] * (s["confidence"] or 0.5) 
            for s in bullish
        )
        bearish_score = sum(
            s["severity"] * (s["confidence"] or 0.5) 
            for s in bearish
        )
        
        # Check hotspot risk
        critical_hotspots = [h for h in hotspots if h.disruption_score >= 70]
        high_risk_hotspots = [h for h in hotspots if h.disruption_score >= 50]
        
        # Price momentum
        price_change = price_data.get("change", {})
        brent_up = price_change.get("price_brent", "").startswith("+")
        freight_up = price_change.get("freight_index", "").startswith("+")
        
        # Decision logic
        net_score = bullish_score - bearish_score
        
        # Adjust for hotspots
        if critical_hotspots:
            net_score += 0.5  # Freight disruptions add bullish pressure
        if high_risk_hotspots:
            net_score += 0.25
        
        # Adjust for price momentum
        if brent_up:
            net_score += 0.3
        if freight_up:
            net_score += 0.2
        
        # Determine recommendation
        if net_score > 1.5:
            recommendation = "HOLD"  # Prices likely to rise, hold inventory
            confidence = min(0.9, 0.5 + abs(net_score) * 0.1)
            rationale_vi = f"Có {len(bullish)} tín hiệu tích cực với tổng điểm {bullish_score:.1f}. Giá dầu tăng và các hotspot ({len(critical_hotspots)} khu vực nguy hiểm) tạo áp lực giá."
            rationale_en = f"{len(bullish)} bullish signals with total score {bullish_score:.1f}. Rising oil prices and {len(critical_hotspots)} critical hotspots creating price pressure."
        elif net_score > 0.5:
            recommendation = "HOLD"
            confidence = min(0.8, 0.5 + abs(net_score) * 0.1)
            rationale_vi = f"Tín hiệu hỗn hợp. Giữ hàng và theo dõi sát diễn biến."
            rationale_en = f"Mixed signals. Hold and monitor closely."
        elif net_score < -1.0:
            recommendation = "SELL"
            confidence = min(0.85, 0.5 + abs(net_score) * 0.1)
            rationale_vi = f"Có {len(bearish)} tín hiệu tiêu cực. Cân nhắc bán hàng để giảm rủi ro."
            rationale_en = f"{len(bearish)} bearish signals. Consider selling to reduce risk."
        else:
            recommendation = "MONITOR"
            confidence = 0.5
            rationale_vi = "Chưa có tín hiệu rõ ràng. Theo dõi thị trường trong 24-48 giờ tới."
            rationale_en = "No clear signals. Monitor market for 24-48 hours."
        
        rationale = rationale_vi if "vi" else rationale_en
        
        return recommendation, confidence, rationale
    
    def _build_executive_summary(
        self,
        bullish: List[Dict],
        bearish: List[Dict],
        hotspots: List[Hotspot],
        price_data: Dict,
        language: str = "vi"
    ) -> str:
        """Build executive summary text."""
        
        if language == "vi":
            # Vietnamese summary
            parts = []
            
            # Overview
            total_signals = len(bullish) + len(bearish)
            parts.append(f"Tổng cộng có {total_signals} tín hiệu thị trường được xác nhận trong 48 giờ qua.")
            
            # Bullish
            if bullish:
                parts.append(f"{len(bullish)} tín hiệu tích cực:")
                for signal in bullish[:3]:
                    parts.append(f"• {signal['headline'][:80]}... (Tác động: {signal['price_impact']})")
            
            # Bearish
            if bearish:
                parts.append(f"{len(bearish)} tín hiệu tiêu cực:")
                for signal in bearish[:3]:
                    parts.append(f"• {signal['headline'][:80]}... (Tác động: {signal['price_impact']})")
            
            # Hotspots
            critical = [h for h in hotspots if h.disruption_score >= 70]
            if critical:
                parts.append(f"\n⚠️ {len(critical)} hotspot nguy hiểm: {', '.join([h.display_name for h in critical])}")
            
            return "\n".join(parts)
        
        else:
            # English summary
            parts = []
            
            parts.append(f"Total of {len(bullish) + len(bearish)} market signals confirmed in the last 48 hours.")
            
            if bullish:
                parts.append(f"\n📈 {len(bullish)} Bullish Signals:")
                for signal in bullish[:3]:
                    parts.append(f"• {signal['headline'][:80]}... (Impact: {signal['price_impact']})")
            
            if bearish:
                parts.append(f"\n📉 {len(bearish)} Bearish Signals:")
                for signal in bearish[:3]:
                    parts.append(f"• {signal['headline'][:80]}... (Impact: {signal['price_impact']})")
            
            critical = [h for h in hotspots if h.disruption_score >= 70]
            if critical:
                parts.append(f"\n⚠️ {len(critical)} Critical Hotspots: {', '.join([h.display_name for h in critical])}")
            
            return "\n".join(parts)
    
    def get_latest_brief(self, language: str = "vi") -> Optional[IntelligenceBrief]:
        """Get the latest brief for given language."""
        return self.db.query(IntelligenceBrief).filter(
            IntelligenceBrief.language == language,
            IntelligenceBrief.is_latest == True
        ).order_by(IntelligenceBrief.brief_date.desc()).first()
    
    def get_brief_history(
        self, 
        days: int = 7, 
        language: str = "vi"
    ) -> List[IntelligenceBrief]:
        """Get brief history for last N days."""
        since = date.today() - timedelta(days=days)
        
        return self.db.query(IntelligenceBrief).filter(
            IntelligenceBrief.brief_date >= since,
            IntelligenceBrief.language == language,
        ).order_by(IntelligenceBrief.brief_date.desc()).all()


def generate_daily_brief(db=None) -> Dict:
    """Scheduled task to generate daily brief."""
    db_created = False
    if db is None:
        db = SessionLocal()
        db_created = True
    
    try:
        generator = BriefGenerator(db)
        
        # Generate for today
        brief_vi = generator.generate_brief(date.today(), "vi")
        brief_en = generator.generate_brief(date.today(), "en")
        
        logger.info(f"[DailyBrief] Generated briefs for {date.today()}")
        
        return {
            "vi_brief_id": brief_vi.id,
            "en_brief_id": brief_en.id,
            "date": str(date.today()),
            "recommendation_vi": brief_vi.recommendation,
            "recommendation_en": brief_en.recommendation,
        }
        
    except Exception as e:
        logger.error(f"[DailyBrief] Error: {e}", exc_info=True)
        return {"error": str(e)}
    finally:
        if db_created:
            db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    result = generate_daily_brief()
    print(f"Result: {result}")
