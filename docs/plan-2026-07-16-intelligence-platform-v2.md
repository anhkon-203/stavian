# Plan: Stavian Intelligence Platform v2.0
## Từ RSS Crawler → Geopolitical Intelligence Platform

**Ngày**: 2026-07-16
**Người thực hiện**: AI Agent
**Dựa trên**: World Monitor platform + Yêu cầu user về "nhà phân tích địa chính trị thực sự"

---

## 1. Tổng quan mục tiêu

### Hiện tại
- RSS Crawler đơn giản: cào 10 feeds, keyword filter, LLM extract summary
- Mỗi tin xử lý riêng lẻ, không có correlation
- Alert khi có tin mới

### Mục tiêu (World Monitor style)
- **Signal Correlation Engine**: phát hiện khi nhiều signals di chuyển cùng direction
- **Multi-Source Corroboration**: chỉ alert khi 3+/5 nguồn xác nhận cùng event
- **Geopolitical Hotspots**: tracking 10+ chokepoints + disruption scoring
- **AI Market Brief**: daily summary như World Monitor's Country Brief
- **Causal Reasoning**: không chỉ extract mà phải giải thích "TẠI SAO tin này ảnh hưởng đến giá nhựa"

---

## 2. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    STAVIAN INTELLIGENCE PLATFORM v2.0                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐        │
│  │  RAW SIGNALS    │    │   CORRELATION   │    │   AI OUTPUT     │        │
│  │  (50+ feeds)    │───▶│     ENGINE      │───▶│                 │        │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘        │
│         │                       │                       │                   │
│         ▼                       ▼                       ▼                   │
│  ┌───────────────┐      ┌───────────────┐      ┌───────────────┐         │
│  │ News RSS/API  │      │ Signal Fusion │      │ Market Brief  │         │
│  │ Maritime AIS  │      │ Cross-validate│      │ Hotspot Alert │         │
│  │ Commodities   │      │ Trend detection│      │ Impact Report │         │
│  │ Geopolitics   │      │ Anomaly score │      │ DDP Update    │         │
│  │ Macro/FX      │      └───────────────┘      └───────────────┘         │
│  │ Climate/Dis.  │                                                     │
│  └───────────────┘                                                     │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Backend Implementation Plan

### Phase 1: Signal Ingestion Layer (Tuần 1-2)

#### 3.1.1 Data Sources mới

| Category | Source | API/Method | Refresh | Priority |
|----------|--------|------------|---------|----------|
| **Commodities** | OilPrice.com | RSS + scraping | 15min | P0 |
| **Commodities** | EIA (U.S. Energy) | API v2 | 30min | P0 |
| **Commodities** | ICIS | PDF + RSS | Daily | P1 |
| **Commodities** | Platts (S&P Global) | PDF + RSS | Daily | P1 |
| **Freight** | YQN (existing) | Playwright | 5min | P0 |
| **Freight** | Freightos Baltic Index | API | Daily | P1 |
| **Maritime** | MarineTraffic | API (AIS) | Real-time | P2 |
| **Maritime** | FleetMon | API | Real-time | P2 |
| **Geopolitics** | ACLED | API | Daily | P1 |
| **Geopolitics** | UCDP | RSS | Daily | P1 |
| **News** | Reuters | RSS | 15min | P0 |
| **News** | AP | RSS | 15min | P0 |
| **News** | Bloomberg | RSS | 15min | P0 |
| **Trade Policy** | WTO | RSS | Daily | P1 |
| **Macro** | FRED (existing) | API | Daily | P0 |
| **Climate** | NASA FIRMS | API | Near-real | P2 |

#### 3.1.2 Signal Models mới

```python
# backend/app/models/intelligence_schema.py (NEW)

class SignalSource(Base):
    """Nguồn dữ liệu + freshness tracking"""
    __tablename__ = "signal_sources"
    
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True)           # "Reuters", "EIA", "YQN"
    category = Column(String)                    # "commodity", "freight", "geopolitics"
    source_type = Column(String)                 # "rss", "api", "scraper"
    endpoint = Column(String)
    last_fetch = Column(DateTime)
    refresh_interval_seconds = Column(Integer)
    is_active = Column(Boolean, default=True)
    health_status = Column(String)               # "healthy", "degraded", "down"
    error_message = Column(String, nullable=True)

class RawSignal(Base):
    """Signal thô chưa xử lý"""
    __tablename__ = "raw_signals"
    
    id = Column(Integer, primary_key=True)
    source_id = Column(Integer, ForeignKey("signal_sources.id"))
    signal_type = Column(String)                 # "price", "event", "disruption", "policy"
    headline = Column(String)
    content = Column(Text)
    raw_data = Column(JSON)                     # Full payload
    timestamp = Column(DateTime, index=True)
    extracted_at = Column(DateTime, default=datetime.utcnow)
    location = Column(String, nullable=True)     # "Red Sea", "Strait of Malacca"
    tags = Column(JSON)                         # ["freight", "disruption", "middle-east"]

class CorroboratedEvent(Base):
    """Event đã được xác nhận bởi nhiều nguồn"""
    __tablename__ = "corroborated_events"
    
    id = Column(Integer, primary_key=True)
    event_hash = Column(String, unique=True)    # Hash của event content
    headline = Column(String)
    description = Column(Text)
    event_date = Column(Date)
    region = Column(String)                     # "Middle East", "Southeast Asia", "Global"
    event_type = Column(String)                 # "disruption", "policy_change", "price_shock"
    
    # Corroboration tracking
    total_sources = Column(Integer, default=0)
    confirming_sources = Column(Integer, default=0)
    source_names = Column(JSON)                  # ["Reuters", "FreightWaves", "Lloyd's"]
    confidence = Column(Float)                   # confirming/total ratio
    
    # Impact assessment
    affected_commodities = Column(JSON)         # ["PP", "PE", "all"]
    affected_routes = Column(JSON)              # ["Asia-Europe", "Middle East-Asia"]
    estimated_price_impact = Column(Float)       # +$15-25/ton
    price_impact_direction = Column(String)     # "bullish", "bearish", "neutral"
    impact_confidence = Column(Float)
    
    # Status
    severity = Column(Float)                    # 0.0-1.0
    is_resolved = Column(Boolean, default=False)
    resolved_at = Column(DateTime, nullable=True)
    
    # AI Analysis
    causal_mechanism = Column(Text)             # "Tại sao điều này ảnh hưởng giá nhựa"
    market_impact_analysis = Column(Text)
    recommended_actions = Column(JSON)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime)

class Hotspot(Base):
    """Geopolitical hotspot tracking"""
    __tablename__ = "hotspots"
    
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True)          # "Red Sea", "Bab el-Mandeb"
    location_coords = Column(JSON)               # lat/lng
    region = Column(String)
    hotspot_type = Column(String)                # "chokepoint", "conflict_zone", "sanctioned"
    
    # Current status
    status = Column(String)                     # "normal", "elevated", "disrupted", "closed"
    risk_level = Column(Float)                  # 0.0-1.0
    transit_change_pct = Column(Float)          # week-over-week change
    last_transit_count = Column(Integer)
    last_update = Column(DateTime)
    
    # Disruption scoring
    disruption_score = Column(Float)            # 0-100
    active_incidents = Column(Integer)
    
    # Historical
    avg_transit_daily = Column(Integer)
    baseline_risk = Column(Float)
    
    updated_at = Column(DateTime)

class IntelligenceBrief(Base):
    """Daily AI-generated market brief"""
    __tablename__ = "intelligence_briefs"
    
    id = Column(Integer, primary_key=True)
    brief_date = Column(Date, unique=True)
    language = Column(String)                   # "vi", "en"
    
    # Summary
    executive_summary = Column(Text)
    recommendation = Column(String)              # "HOLD", "BUY", "SELL"
    confidence = Column(Float)
    
    # Signals breakdown
    bullish_signals = Column(JSON)              # [{"signal": "...", "source": "...", "evidence": "..."}]
    bearish_signals = Column(JSON)
    neutral_signals = Column(JSON)
    
    # Hotspot summary
    active_hotspots = Column(JSON)
    new_alerts = Column(JSON)
    resolving_alerts = Column(JSON)
    
    # Evidence chain
    evidence_sources = Column(JSON)             # List of source IDs used
    cited_events = Column(JSON)                 # Event IDs for citation
    
    created_at = Column(DateTime, default=datetime.utcnow)
```

#### 3.1.3 Signal Ingestion Services

```
backend/app/services/intelligence/
├── signal_ingestion/
│   ├── base_fetcher.py          # Abstract base + retry logic
│   ├── rss_fetcher.py           # RSS/Atom feeds
│   ├── api_fetcher.py           # REST API calls
│   └── scraper_fetcher.py       # Playwright/BeautifulSoup
│
├── sources/
│   ├── oilprice_adapter.py      # OilPrice.com
│   ├── eia_adapter.py           # EIA API v2
│   ├── reuters_adapter.py        # Reuters RSS
│   ├── marine_traffic_adapter.py # AIS data
│   ├── acled_adapter.py          # Conflict data
│   └── yqn_adapter.py           # YQN (existing)
│
├── correlation/
│   ├── correlation_engine.py    # Main engine
│   ├── corroboration.py         # Multi-source validation
│   ├── signal_fusion.py         # Combine related signals
│   └── anomaly_detection.py      # Statistical anomaly
│
├── analysis/
│   ├── impact_assessor.py       # Assess price impact
│   ├── causal_reasoning.py       # LLM-based causal chain
│   ├── hotspot_tracker.py        # Track geopolitical hotspots
│   └── brief_generator.py       # Generate daily briefs
│
└── services/
    ├── intelligence_service.py    # Main service facade
    ├── alert_service.py          # Alert management
    └── cache_service.py         # Intelligence caching
```

### Phase 2: Correlation Engine (Tuần 3-4)

#### 3.2.1 Signal Correlation Logic

```python
# Pseudo-code cho correlation engine

class CorrelationEngine:
    
    def process_raw_signals(self, signals: List[RawSignal]) -> List[CorroboratedEvent]:
        """
        1. Group signals by content similarity (embedding + cosine)
        2. Check if group meets corroboration threshold (3/5)
        3. Assess impact on plastics market
        4. Generate causal reasoning
        """
        
        # Step 1: Group similar signals
        groups = self._group_by_similarity(signals)
        
        # Step 2: Build corroboration matrix
        for group in groups:
            corroboration = self._build_corroboration_matrix(group)
            
            # Only create event if 3+ sources confirm
            if corroboration['confirming'] >= 3:
                event = self._create_corroborated_event(group, corroboration)
                event.impact = self._assess_impact(event)
                event.causal_mechanism = self._generate_causal_reasoning(event)
                yield event
    
    def _build_corroboration_matrix(self, group: List[RawSignal]) -> Dict:
        """
        Đánh giá mức độ xác nhận của các nguồn.
        Chỉ fire alert khi 5 nguồn độc lập confirm cùng event.
        """
        sources = {}
        for signal in group:
            source = signal.source
            
            # Weight by source reliability
            weight = SOURCE_WEIGHTS.get(source, 0.5)
            
            sources[source] = {
                'signal': signal,
                'weight': weight,
                'confirmed': True,
                'timestamp': signal.timestamp
            }
        
        # Calculate weighted confidence
        total_weight = sum(s['weight'] for s in sources.values())
        confirming_weight = sum(s['weight'] for s in sources.values() if s['confirmed'])
        
        return {
            'sources': sources,
            'total': len(sources),
            'confirming': sum(1 for s in sources.values() if s['confirmed']),
            'confidence': confirming_weight / total_weight if total_weight else 0,
            'source_names': list(sources.keys())
        }
    
    def _assess_impact(self, event: CorroboratedEvent) -> Dict:
        """
        Đánh giá tác động lên giá nhựa PP/PE/PVC.
        """
        # Impact framework
        IMPACT_MAP = {
            'freight_disruption': {
                'affected_commodities': ['all'],
                'price_impact_range': (10, 40),  # $10-40/ton
                'direction': 'bullish',  # Higher costs
                'time_to_market': '1-2 weeks'
            },
            'feedstock_price_shock': {
                'affected_commodities': ['all'],
                'price_impact_range': (20, 80),
                'direction': 'bullish',
                'time_to_market': 'immediate'
            },
            'trade_policy_change': {
                'affected_commodities': ['PP', 'PE'],  # specific
                'price_impact_range': (5, 25),
                'direction': 'bullish',
                'time_to_market': '2-4 weeks'
            },
            'geopolitical_sanction': {
                'affected_commodities': ['PE'],  # Naphtha impact
                'price_impact_range': (15, 50),
                'direction': 'bullish',
                'time_to_market': 'immediate'
            }
        }
        
        return IMPACT_MAP.get(event.event_type, {
            'affected_commodities': ['all'],
            'price_impact_range': (5, 15),
            'direction': 'neutral',
            'time_to_market': 'unknown'
        })
```

#### 3.2.2 Hotspot Tracking

```python
class HotspotTracker:
    """
    Track 13 maritime chokepoints + geopolitical hotspots.
    Tương tự World Monitor nhưng tập trung vào tác động lên plastics.
    """
    
    HOTSPOTS = {
        'red_sea': {
            'name': 'Red Sea / Bab el-Mandeb',
            'type': 'chokepoint',
            'region': 'Middle East',
            'risk_factors': ['houthi_attacks', 'transit_volume'],
            'price_impact_path': 'freight_cost',
            'impact_on': ['all_ resins']
        },
        'suez_canal': {
            'name': 'Suez Canal',
            'type': 'chokepoint',
            'region': 'Egypt',
            'risk_factors': ['congestion', 'wait_times'],
            'price_impact_path': 'freight_cost',
            'impact_on': ['Europe_destinations']
        },
        'malacca': {
            'name': 'Strait of Malacca',
            'type': 'chokepoint',
            'region': 'Southeast Asia',
            'risk_factors': ['piracy', 'congestion'],
            'price_impact_path': 'freight_cost',
            'impact_on': ['all_resins']
        },
        'hormuz': {
            'name': 'Strait of Hormuz',
            'type': 'chokepoint',
            'region': 'Middle East',
            'risk_factors': ['iran_tensions', 'oil_flow'],
            'price_impact_path': ' feedstock_cost',
            'impact_on': ['PE', 'PP']  # Naphtha pathway
        },
        'panama': {
            'name': 'Panama Canal',
            'type': 'chokepoint',
            'region': 'Americas',
            'risk_factors': ['water_level', 'queue_length'],
            'price_impact_path': 'freight_cost',
            'impact_on': ['US_destinations']
        },
        'south_china_sea': {
            'name': 'South China Sea',
            'type': 'disputed_waters',
            'region': 'Southeast Asia',
            'risk_factors': ['territorial_disputes', 'military_activity'],
            'price_impact_path': 'trade_route_risk',
            'impact_on': ['all_resins']
        }
    }
    
    def calculate_disruption_score(self, hotspot_name: str) -> float:
        """
        Tính disruption score 0-100.
        Dựa trên: transit change + incident count + risk factors.
        """
        hotspot = self.HOTSPOTS[hotspot_name]
        
        # Base from transit change
        transit_change = self._get_transit_change(hotspot_name)
        transit_score = min(100, abs(transit_change) * 5)
        
        # Incident factor
        incidents = self._get_active_incidents(hotspot_name)
        incident_score = min(50, incidents * 20)
        
        # Risk factor weighting
        risk_weight = sum(
            self._get_risk_factor_score(hotspot_name, rf) 
            for rf in hotspot['risk_factors']
        ) / len(hotspot['risk_factors'])
        
        # Weighted average
        disruption_score = (
            transit_score * 0.4 +
            incident_score * 0.3 +
            risk_weight * 0.3
        )
        
        return round(disruption_score, 1)
```

### Phase 3: AI Analysis Layer (Tuần 5-6)

#### 3.3.1 Causal Reasoning Engine

```python
class CausalReasoningEngine:
    """
    Phân tích causal chain: "Sự kiện X → Tại sao → Tác động Y lên giá nhựa"
    Sử dụng LLM với structured prompt.
    """
    
    def generate_causal_analysis(self, event: CorroboratedEvent) -> Dict:
        prompt = f"""
        You are a senior petrochemical market analyst. Analyze the following event
        and explain its causal impact on plastic resin prices (PP, PE, PVC).

        EVENT:
        Headline: {event.headline}
        Description: {event.description}
        Region: {event.region}
        Event Type: {event.event_type}
        Affected Commodities: {event.affected_commodities}
        
        Provide a JSON response with this structure:
        {{
            "causal_chain": {{
                "step1_trigger": "What happened",
                "step2_transmission": "How it transmits through supply chain",
                "step3_market_impact": "How it affects PP/PE/PVC prices",
                "step4_timeline": "When will impact be felt (immediate/delayed)"
            }},
            "price_estimate": {{
                "low": 0,      // $ per ton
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
                }},
                {{
                    "scenario": "What if situation de-escalates",
                    "price_impact": "-$X/ton",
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
                "Monitor freight rates",
                "Consider forward contracts"
            ]
        }}
        """
        
        # ... LLM call
        return analysis
```

#### 3.3.2 Daily Brief Generator

```python
class BriefGenerator:
    """
    Tạo daily market brief như World Monitor's Country Brief.
    Tóm tắt tất cả signals + hotspots + recommendations.
    """
    
    def generate_daily_brief(self, date: date, language: str = 'vi') -> IntelligenceBrief:
        # 1. Collect signals from last 24h
        signals = self._get_recent_signals(date)
        
        # 2. Get active hotspots
        hotspots = self._get_active_hotspots()
        
        # 3. Get corroborating events
        events = self._get_recent_events(date, min_confidence=0.6)
        
        # 4. Categorize signals
        bullish = []
        bearish = []
        neutral = []
        
        for event in events:
            if event.price_impact_direction == 'bullish':
                bullish.append({
                    'headline': event.headline,
                    'source': event.source_names,
                    'evidence': event.causal_mechanism,
                    'price_impact': event.estimated_price_impact
                })
            elif event.price_impact_direction == 'bearish':
                bearish.append(...)
            else:
                neutral.append(...)
        
        # 5. Generate recommendation
        recommendation = self._generate_recommendation(bullish, bearish)
        
        # 6. Build executive summary
        summary = self._build_summary(bullish, bearish, hotspots)
        
        return IntelligenceBrief(
            brief_date=date,
            language=language,
            executive_summary=summary,
            recommendation=recommendation,
            confidence=len(events) / 10,  # More events = higher confidence
            bullish_signals=bullish,
            bearish_signals=bearish,
            neutral_signals=neutral,
            active_hotspots=hotspots,
            cited_events=[e.id for e in events]
        )
```

### Phase 4: API Endpoints (Tuần 7-8)

#### 3.4.1 New Endpoints

```python
# backend/app/api/intelligence.py

@router.get("/intelligence/signals")
async def get_signals(
    category: Optional[str] = None,
    since: Optional[datetime] = None,
    limit: int = 50
):
    """Lấy raw signals với filter."""
    pass

@router.get("/intelligence/events")
async def get_corroborated_events(
    min_confidence: float = 0.6,
    since: Optional[date] = None,
    region: Optional[str] = None,
    commodity: Optional[str] = None
):
    """Lấy các sự kiện đã được corroborate."""
    pass

@router.get("/intelligence/hotspots")
async def get_hotspots():
    """Lấy trạng thái các hotspot."""
    pass

@router.get("/intelligence/brief")
async def get_daily_brief(date: Optional[date] = None, lang: str = 'vi'):
    """Lấy daily market brief."""
    pass

@router.get("/intelligence/alerts")
async def get_intelligence_alerts(
    active_only: bool = True,
    min_severity: float = 0.5
):
    """Lấy các alerts đang active."""
    pass

@router.post("/intelligence/analyze")
async def analyze_article(url: str):
    """Phân tích một article cụ thể."""
    pass

@router.get("/intelligence/impact/{commodity}")
async def get_impact_assessment(commodity: str):
    """Lấy đánh giá tác động lên một commodity cụ thể."""
    pass
```

---

## 4. Frontend Implementation Plan

### Phase 1: New Intelligence Page (Tuần 1-3)

#### 4.1.1 New Tab Structure

```jsx
// frontend/src/pages/intelligence/tabs.jsx (UPDATE)

export const INTEL_TABS = {
  // ... existing tabs
  'signals': SignalsTab,        // NEW: Signal correlation view
  'hotspots': HotspotsTab,     // NEW: Geopolitical hotspots
  'brief': BriefTab,           // NEW: Daily AI brief
};
```

#### 4.1.2 Components

```
frontend/src/pages/intelligence/
├── SignalsTab.jsx             # Signal correlation dashboard
├── HotspotsTab.jsx            # Geographic hotspots map
├── BriefTab.jsx               # Daily AI brief
├── components/
│   ├── SignalCard.jsx         # Individual signal display
│   ├── CorroborationMatrix.jsx # Multi-source confirmation
│   ├── HotspotCard.jsx        # Hotspot status card
│   ├── ImpactGauge.jsx        # Price impact visualization
│   ├── BriefSummary.jsx       # Executive summary display
│   └── AlertBanner.jsx        # Breaking alert component
```

#### 4.1.3 Signal Dashboard Design

```jsx
// SignalsTab.jsx - Main signal correlation view

function SignalsTab({ language }) {
  const [activeFilter, setActiveFilter] = useState('all');
  const [signals, setSignals] = useState([]);
  
  return (
    <div className="space-y-6">
      {/* Signal Stats */}
      <div className="grid grid-cols-4 gap-4">
        <StatCard 
          label="Total Signals" 
          value={signals.length}
          trend="+12 today"
        />
        <StatCard 
          label="Corroborated" 
          value={signals.filter(s => s.confirmations >= 3).length}
          status="healthy"
        />
        <StatCard 
          label="Active Alerts" 
          value={activeAlerts.length}
          status="warning"
        />
        <StatCard 
          label="Resolving" 
          value={resolvingEvents.length}
          trend="-3"
        />
      </div>
      
      {/* Corroboration Matrix */}
      <div className="bg-white rounded-xl p-6 border">
        <h3>⚠️ Breaking Event Detected</h3>
        <CorroborationMatrix 
          event={breakingEvent}
          sources={sources}
        />
      </div>
      
      {/* Signal Feed */}
      <div className="space-y-4">
        {signals.map(signal => (
          <SignalCard 
            key={signal.id}
            signal={signal}
            expanded={expandedId === signal.id}
            onToggle={() => toggleExpand(signal.id)}
          />
        ))}
      </div>
    </div>
  );
}
```

#### 4.1.4 Hotspots Map

```jsx
// HotspotsTab.jsx

function HotspotsTab({ language }) {
  return (
    <div className="space-y-6">
      {/* Hotspot Summary */}
      <div className="grid grid-cols-6 gap-2">
        {HOTSPOTS.map(h => (
          <HotspotCard key={h.id} hotspot={h} />
        ))}
      </div>
      
      {/* World Map with hotspots */}
      <div className="bg-white rounded-xl p-6 border">
        <h3>Global Hotspot Map</h3>
        <MapVisualization hotspots={hotspots} />
      </div>
      
      {/* Detailed Hotspot List */}
      <div className="space-y-4">
        {hotspots.map(h => (
          <HotspotDetailCard key={h.id} hotspot={h} />
        ))}
      </div>
    </div>
  );
}
```

---

## 5. Integration Points

### 5.1 Với DDP Service

```python
# Khi có freight disruption event
if event.event_type == 'freight_disruption':
    # Update DDP calculation
    affected_routes = event.affected_routes
    
    for route in affected_routes:
        # Recalculate DDP với freight mới
        new_ddp = recalculate_ddp(route, new_freight_rate)
        
        # Alert nếu margin thay đổi > 5%
        if margin_change > 0.05:
            trigger_ddp_alert(route, margin_change)
```

### 5.2 Với Hot Market Service

```python
# Bổ sung signals vào hot market scoring
if event.severity > 0.7 and event.affected_commodities:
    # Tăng hot score cho affected markets
    for commodity in event.affected_commodities:
        for market in get_markets_for_commodity(commodity):
            market.signals_score += event.severity * event.confidence
```

### 5.3 Với Inventory Recommendation

```python
# Kiểm tra signals trước khi recommend
def get_inventory_recommendation(lot, signals):
    base_recommendation = calculate_base_recommendation(lot)
    
    # Override based on signals
    for signal in get_relevant_signals(lot.commodity):
        if signal.severity > 0.6:
            if signal.direction == 'bullish':
                # Giá tăng → có thể HOLD
                base_recommendation = 'HOLD'
            elif signal.direction == 'bearish':
                # Giá giảm → có thể SELL
                base_recommendation = 'SELL'
    
    return base_recommendation
```

---

## 6. Data Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              DAILY DATA FLOW                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  06:00 ─────────────────────────────────────────────────────────────────▶  │
│         │                                                                  │
│         ▼                                                                  │
│  ┌─────────────────┐                                                       │
│  │  RSS/API Crawl   │  ◀── 50+ sources                                     │
│  │  (parallel)     │                                                       │
│  └────────┬────────┘                                                       │
│           │                                                                 │
│           ▼                                                                 │
│  ┌─────────────────┐                                                       │
│  │  Raw Signals DB │  ◀── 1000+ signals/day                              │
│  │  Ingestion      │                                                       │
│  └────────┬────────┘                                                       │
│           │                                                                 │
│           ▼                                                                 │
│  ┌─────────────────┐                                                       │
│  │  Deduplication  │  Remove exact duplicates                             │
│  │  + Grouping     │  Group similar events                                 │
│  └────────┬────────┘                                                       │
│           │                                                                 │
│           ▼                                                                 │
│  ┌─────────────────┐                                                       │
│  │  Corroboration  │  Check 5-source confirmation                          │
│  │  Engine         │  Calculate confidence score                          │
│  └────────┬────────┘                                                       │
│           │                                                                 │
│           ├──────────────────────────────────────▶                         │
│           │                                              │                  │
│           ▼                                              ▼                  │
│  ┌─────────────────┐                            ┌─────────────────┐          │
│  │  Corroborated   │                            │  Impact         │          │
│  │  Events         │ ──────────────────────────▶ │  Assessment     │          │
│  └────────┬────────┘                            └────────┬────────┘          │
│           │                                              │                   │
│           │                                              ▼                   │
│           │                                    ┌─────────────────┐          │
│           │                                    │  Causal         │          │
│           │                                    │  Reasoning       │          │
│           │                                    └────────┬────────┘          │
│           │                                              │                   │
│           ▼                                              ▼                   │
│  ┌─────────────────┐                            ┌─────────────────┐          │
│  │  Hotspot        │ ──────────────────────────▶ │  Daily Brief    │          │
│  │  Tracker        │                            │  Generator      │          │
│  └────────┬────────┘                            └────────┬────────┘          │
│           │                                              │                   │
│           ▼                                              ▼                   │
│  ┌─────────────────┐                            ┌─────────────────┐          │
│  │  Alert Service  │                            │  Frontend       │          │
│  │  (if threshold) │                            │  Dashboard      │          │
│  └─────────────────┘                            └─────────────────┘          │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 7. Priority Implementation Order

### P0 (Must Have - MVP)

1. **Signal Ingestion Layer**
   - Extend RSS fetcher với 20+ sources
   - Add commodity price APIs (EIA, OilPrice)
   - Add freight rate APIs (Freightos)

2. **Corroboration Engine**
   - Basic multi-source grouping
   - 3-source confirmation threshold
   - Event deduplication

3. **Impact Assessment**
   - Map event types → price impact
   - Estimate range ($/ton)
   - Direction (bullish/bearish)

4. **Frontend: Signals Tab**
   - Signal feed display
   - Corroboration status
   - Basic filtering

### P1 (Should Have)

5. **Hotspot Tracker**
   - 6 major chokepoints
   - Disruption scoring
   - Historical tracking

6. **AI Brief Generator**
   - Daily summary
   - Bullish/bearish categorization
   - Recommendation

7. **Frontend: Hotspots Tab**
   - Hotspot cards
   - Status indicators
   - Alert integration

### P2 (Nice to Have)

8. **Causal Reasoning Engine**
   - LLM-based causal chain
   - Historical precedent
   - Alternative scenarios

9. **Maritime AIS Integration**
   - Real-time vessel tracking
   - Transit counts
   - Anomaly detection

10. **Advanced Correlation**
    - Signal fusion across categories
    - Trend detection
    - Predictive alerts

---

## 8. Effort Estimation

| Phase | Task | Effort | Dependencies |
|-------|------|--------|--------------|
| 1.1 | Extend RSS/API sources | 3 days | None |
| 1.2 | New signal models | 2 days | None |
| 1.3 | Signal ingestion services | 5 days | 1.1, 1.2 |
| 2.1 | Correlation engine core | 4 days | 1.3 |
| 2.2 | Corroboration logic | 3 days | 2.1 |
| 2.3 | Impact assessment | 3 days | 2.2 |
| 3.1 | Causal reasoning (LLM) | 3 days | 2.3 |
| 3.2 | Brief generator | 3 days | 3.1 |
| 4.1 | API endpoints | 2 days | 2, 3 |
| 5.1 | Signals Tab UI | 3 days | 4.1 |
| 5.2 | Hotspots Tab UI | 3 days | 2.3 |
| 5.3 | Brief Tab UI | 2 days | 3.2 |
| **Total** | | **36 days** | |

---

## 9. Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| RSS feeds become unavailable | Medium | Add fallback sources, use Wayback Machine |
| LLM cost too high | High | Cache results, use cheaper model for triage |
| Signal noise overwhelming | Medium | Strict corroboration threshold (3+/5) |
| Latency too high | Medium | Async processing, background jobs |
| Data freshness | Medium | Track source freshness, alert on staleness |

---

## 10. Success Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Signal coverage | 50+ sources | Count distinct sources |
| Corroboration rate | >80% events confirmed by 3+ sources | Events / Confirmed |
| Alert accuracy | >70% alerts lead to price movement | Manual review |
| Latency (source → dashboard) | <30 min for breaking events | Timestamp diff |
| User engagement | 3+ signal views/day | Analytics |

---

## 11. Next Steps (After This Plan)

1. **Approve plan** → Move to implementation
2. **Start with Phase 1.1**: Extend RSS sources (quick win, visible progress)
3. **Build signal models** → Set up database schema
4. **Implement correlation engine** → Core intelligence logic
5. **Add frontend** → Match backend progress
6. **Iterate** based on user feedback

---

*Document generated: 2026-07-16*
*Based on: World Monitor platform analysis + User requirements*
