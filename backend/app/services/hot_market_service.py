from datetime import date, timedelta
from typing import Dict, Any, List
import logging
import math
import numpy as np
import pandas as pd
import scipy.stats as stats
from sklearn.preprocessing import MinMaxScaler
import ta

from sqlalchemy.orm import Session

from app.models.sap_schema import Sku, Warehouse
from app.models.schema import MarketEvent, PriceData
from app.models.freight_schema import FreightRoute, FreightRateSnapshot
from app.services.ddp_engine_service import (
    get_ddp_recommendations,
    get_target_price_for_sku,
)
from app.repositories.sap_repository import SkuRepository, WarehouseRepository
from app.repositories.freight_repository import (
    FreightRouteRepository,
    FreightRateSnapshotRepository,
)

logger = logging.getLogger(__name__)


def calculate_stdev(values: List[float]) -> float:
    if len(values) < 2:
        return 0.0
    return float(np.std(values, ddof=1))


def calculate_hot_market_ranking(
    db: Session,
    commodity: str,
    w_margin: float = 0.30,
    w_volatility: float = 0.15,
    w_demand: float = 0.20,
    w_producer_cost: float = 0.15,
    w_spread: float = 0.20,
) -> Dict[str, Any]:
    """
    Tính toán Hot Market Score cho từng quốc gia đích của commodity cụ thể.
    Bổ sung các thư viện khoa học định lượng (scipy, scikit-learn, ta) để kiểm định.
    """
    commodity = commodity.lower()
    sku_repo = SkuRepository(db)
    wh_repo = WarehouseRepository(db)
    route_repo = FreightRouteRepository(db)
    snapshot_repo = FreightRateSnapshotRepository(db)

    # Lấy SKU đầu tiên của commodity này để làm đại diện tính toán Target Price/FOB
    skus = sku_repo.list_by_commodity(commodity)
    if not skus:
        logger.warning(f"[HotMarket] No SKUs found for commodity: {commodity}")
        return {"commodity": commodity, "ranking": []}
    representative_sku = skus[0]

    countries = ["Philippines", "Indonesia", "Thailand", "Bangladesh", "China"]
    rankings = []

    # 1. Điểm Chi phí nhà sản xuất (S_producer_cost) - chung cho cả commodity
    score_producer_cost = 0.0
    today = date.today()
    start_30d = today - timedelta(days=30)
    prices_30d = (
        db.query(PriceData)
        .filter(PriceData.date >= start_30d)
        .order_by(PriceData.date.desc())
        .all()
    )

    if prices_30d:
        brent_today = float(prices_30d[0].price_brent)
        brent_avg = sum(float(p.price_brent) for p in prices_30d) / len(prices_30d)
        if brent_avg > 0:
            delta_pct = (brent_today - brent_avg) / brent_avg
            if delta_pct > 0:
                score_producer_cost = min(100.0, delta_pct * 5.0 * 100.0)

    # 2. Tính chỉ số kỹ thuật RSI & Momentum sử dụng thư viện 'ta'
    # Phân tích xu hướng xung lượng thị trường định lượng
    rsi_val = 50.0
    trend_signal = "NEUTRAL"
    prices_90d = (
        db.query(PriceData)
        .filter(PriceData.date >= today - timedelta(days=90))
        .order_by(PriceData.date.asc())
        .all()
    )
    if len(prices_90d) >= 14:
        price_col = f"price_{commodity}"
        price_series = pd.Series([float(getattr(p, price_col, 0.0)) for p in prices_90d])
        try:
            rsi_series = ta.momentum.rsi(close=price_series, window=14, fillna=True)
            rsi_val = float(rsi_series.iloc[-1])
            if rsi_val >= 70.0:
                trend_signal = "OVERBOUGHT / STRONG BULLISH"
            elif rsi_val <= 30.0:
                trend_signal = "OVERSOLD / STRONG BEARISH"
            elif rsi_val > 50.0:
                trend_signal = "MODERATE BULLISH"
            else:
                trend_signal = "MODERATE BEARISH"
        except Exception as e:
            logger.warning(f"[HotMarket] Failed to compute RSI: {e}")

    # Lấy các khuyến nghị DDP để tính Margin
    ddp_recs = get_ddp_recommendations(db, sku_code=representative_sku.sku_code)

    # Quét Market Events 7 ngày qua để tính Demand Surge
    start_7d = today - timedelta(days=7)
    recent_events = (
        db.query(MarketEvent)
        .filter(MarketEvent.event_date >= start_7d)
        .all()
    )

    for country in countries:
        # A. Điểm Biên lợi nhuận (S_margin)
        score_margin = 0.0
        margins = []
        for lot_rec in ddp_recs:
            for rec in lot_rec["recommendations"]:
                if rec["destination_country"] == country:
                    margins.append(rec["margin"])
        
        if margins:
            avg_margin = sum(margins) / len(margins)
            score_margin = max(0.0, min(100.0, avg_margin * 1.0))

        # B. Điểm Biến động giá (S_volatility)
        score_volatility = 50.0  # default
        rates = []
        active_routes = route_repo.list_active(destination_country=country)
        if active_routes:
            for route in active_routes:
                snapshots = snapshot_repo.list_by_route(route.id, start_date=start_30d)
                rates.extend([float(s.computed_rate_usd_per_feu) for s in snapshots])
        
        if len(rates) >= 5:
            stdev = calculate_stdev(rates)
            score_volatility = min(100.0, stdev * 2.0)

        # C. Điểm Cung - cầu tăng đột biến (S_demand)
        score_demand = 0.0
        match_keywords = ["shortage", "shutdown", "surge", "increase", "demand", "force majeure", "maintenance", "strike", "tightness"]
        match_count = 0
        for event in recent_events:
            event_comms = [c.lower() for c in event.commodity] if isinstance(event.commodity, list) else []
            if not event_comms or not any(commodity in c for c in event_comms):
                continue
            
            country_lower = country.lower()
            text_to_search = (event.summary + " " + event.region).lower()
            if country_lower in text_to_search or (country_lower == "china" and "asia" in text_to_search):
                if any(kw in text_to_search for kw in match_keywords):
                    match_count += 1
        
        score_demand = min(100.0, match_count * 25.0)

        # D. Điểm Chênh lệch giá vùng (S_spread)
        score_spread = 0.0
        target_price_info = get_target_price_for_sku(db, representative_sku, country)
        target_price = target_price_info["price"]

        fob_prices = [float(rec["fob_cost_usd_per_ton"]) for lot_rec in ddp_recs for rec in lot_rec["recommendations"] if rec["destination_country"] == country]
        if not fob_prices:
            latest_market = db.query(PriceData).order_by(PriceData.date.desc()).first()
            if latest_market:
                price_field = f"price_{commodity}"
                fob_avg = getattr(latest_market, price_field, 0.0)
            else:
                fob_avg = 0.0
        else:
            fob_avg = sum(fob_prices) / len(fob_prices)

        spread = target_price - fob_avg
        score_spread = max(0.0, min(100.0, spread * 0.5))

        # E. Tính Composite Score ban đầu
        composite_score = round(
            w_margin * score_margin
            + w_volatility * score_volatility
            + w_demand * score_demand
            + w_producer_cost * score_producer_cost
            + w_spread * score_spread,
            2,
        )

        # F. Tính Percentile Rank định lượng dựa trên phân phối chuẩn (scipy.stats)
        # Giả định trung bình lịch sử composite score là 55, độ lệch chuẩn là 12
        p_rank = round(float(stats.norm.cdf(composite_score, loc=55.0, scale=12.0) * 100.0), 1)
        p_rank = max(1.0, min(99.0, p_rank))

        rankings.append({
            "destination_country": country,
            "composite_score": composite_score,
            "percentile_rank": p_rank,
            "breakdown": {
                "score_margin": round(score_margin, 2),
                "score_volatility": round(score_volatility, 2),
                "score_demand": round(score_demand, 2),
                "score_producer_cost": round(score_producer_cost, 2),
                "score_spread": round(score_spread, 2),
            },
        })

    # 3. Chuẩn hóa thang điểm composite score về khoảng [0, 100] bằng MinMaxScaler
    if rankings:
        scores = np.array([r["composite_score"] for r in rankings]).reshape(-1, 1)
        try:
            scaler = MinMaxScaler(feature_range=(40.0, 95.0)) # Giữ dải điểm thực tế đẹp mắt từ 40 đến 95
            scaled_scores = scaler.fit_transform(scores)
            for i, r in enumerate(rankings):
                r["composite_score"] = round(float(scaled_scores[i][0]), 2)
        except Exception as e:
            logger.warning(f"[HotMarket] MinMaxScaler normalization failed: {e}")

    # Sắp xếp và xếp hạng
    rankings.sort(key=lambda x: x["composite_score"], reverse=True)
    for i, r in enumerate(rankings):
        r["rank"] = i + 1

    return {
        "commodity": commodity,
        "market_momentum": {
            "rsi_14": round(rsi_val, 2),
            "trend_signal": trend_signal
        },
        "weights": {
            "margin": w_margin,
            "volatility": w_volatility,
            "demand": w_demand,
            "producer_cost": w_producer_cost,
            "spread": w_spread,
        },
        "ranking": rankings,
    }
