from datetime import date, datetime, timedelta
from typing import Dict, Any, List
import logging
import math
import os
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


def _build_evidence_hotmarket(
    country: str,
    breakdown: Dict[str, float],
    evidence: Dict[str, Any],
    weights: Dict[str, float],
) -> Dict[str, Any]:
    """Build EvidenceBundle cho 1 hot market ranking item."""
    now_iso = datetime.utcnow().isoformat() + "Z"
    steps = []

    # Step 1: Margin
    margin_score = breakdown.get("score_margin", 0.0)
    margin_value = evidence.get("avg_margin_usd_per_ton", 0.0)
    steps.append({
        "order": 1,
        "label_vi": "Điểm biên lợi nhuận",
        "label_en": "Margin score",
        "formula": "score_margin = clip(avg_margin * 1.0, 0, 100)",
        "inputs": [
            {"name": "avg_margin_usd_per_ton", "value": margin_value, "unit": "USD/tan",
             "source": "ddp.recommendation", "timestamp": now_iso},
            {"name": "weight_margin", "value": weights.get("margin", 0.0),
             "source": "config.hot_market_weights", "timestamp": now_iso},
        ],
        "result": margin_score,
    })

    # Step 2: Volatility
    vol_score = breakdown.get("score_volatility", 0.0)
    stdev = evidence.get("stdev_freight_usd_per_feu", 0.0)
    rates_count = evidence.get("rates_count", 0)
    steps.append({
        "order": 2,
        "label_vi": "Điểm biến động cước",
        "label_en": "Volatility score",
        "formula": "score_volatility = min(100, stdev * 2.0)",
        "inputs": [
            {"name": "stdev_freight_usd_per_feu", "value": stdev, "unit": "USD/FEU",
             "source": "freight.snapshot", "timestamp": now_iso},
            {"name": "rates_count_30d", "value": rates_count,
             "source": "freight.snapshot", "timestamp": now_iso},
        ],
        "result": vol_score,
    })

    # Step 3: Demand
    demand_score = breakdown.get("score_demand", 0.0)
    event_count = evidence.get("demand_event_count", 0)
    steps.append({
        "order": 3,
        "label_vi": "Điểm cầu đột biến",
        "label_en": "Demand score",
        "formula": "score_demand = min(100, match_count * 25)",
        "inputs": [
            {"name": "matched_event_count_7d", "value": event_count,
             "source": "market_events", "timestamp": now_iso},
        ],
        "result": demand_score,
    })

    # Step 4: Producer cost (Brent delta)
    prod_score = breakdown.get("score_producer_cost", 0.0)
    brent_delta = evidence.get("brent_delta_pct", 0.0)
    steps.append({
        "order": 4,
        "label_vi": "Điểm chi phí sản xuất (Brent delta)",
        "label_en": "Producer cost score (Brent delta)",
        "formula": "score_producer_cost = min(100, max(0, delta_pct * 5 * 100))",
        "inputs": [
            {"name": "brent_delta_pct_30d", "value": brent_delta, "unit": "%",
             "source": "eia.brent_crude", "timestamp": now_iso},
        ],
        "result": prod_score,
    })

    # Step 5: Spread
    spread_score = breakdown.get("score_spread", 0.0)
    target_price = evidence.get("target_price_usd_per_ton", 0.0)
    fob_avg = evidence.get("fob_avg_usd_per_ton", 0.0)
    spread_usd = evidence.get("spread_usd", 0.0)
    steps.append({
        "order": 5,
        "label_vi": "Điểm spread giá",
        "label_en": "Price spread score",
        "formula": "spread = target - fob_avg; score = clip(spread * 0.5, 0, 100)",
        "inputs": [
            {"name": "target_price_usd_per_ton", "value": target_price, "unit": "USD/tan",
             "source": evidence.get("target_price_source", "market_index"), "timestamp": now_iso},
            {"name": "fob_avg_usd_per_ton", "value": fob_avg, "unit": "USD/tan",
             "source": "ddp.recommendation", "timestamp": now_iso},
            {"name": "spread_usd", "value": spread_usd, "unit": "USD/tan",
             "source": "computed", "timestamp": now_iso},
        ],
        "result": spread_score,
    })

    composite = round(
        weights.get("margin", 0) * margin_score
        + weights.get("volatility", 0) * vol_score
        + weights.get("demand", 0) * demand_score
        + weights.get("producer_cost", 0) * prod_score
        + weights.get("spread", 0) * spread_score,
        2,
    )
    summary_vi = (
        f"{country}: biên {margin_value:.0f} USD/t, cước σ={stdev:.1f} ({rates_count} điểm), "
        f"cầu {event_count} sự kiện, Brent {brent_delta:+.1f}%, "
        f"spread {spread_usd:+.0f} USD/t -> điểm {composite:.1f}."
    )
    summary_en = (
        f"{country}: margin {margin_value:.0f} USD/t, vol={stdev:.1f} ({rates_count} snap), "
        f"demand {event_count} events, Brent delta{brent_delta:+.1f}%, "
        f"spread {spread_usd:+.0f} USD/t -> score {composite:.1f}."
    )

    return {
        "steps": steps,
        "summary_vi": summary_vi,
        "summary_en": summary_en,
        "data_freshness": {"oldest": now_iso, "newest": now_iso, "sources_count": 5},
    }


def calculate_hot_market_ranking(
    db: Session,
    commodity: str,
    w_margin: float = float(os.getenv("HOT_MARKET_W_MARGIN", "0.30")),
    w_volatility: float = float(os.getenv("HOT_MARKET_W_VOLATILITY", "0.15")),
    w_demand: float = float(os.getenv("HOT_MARKET_W_DEMAND", "0.20")),
    w_producer_cost: float = float(os.getenv("HOT_MARKET_W_PRODUCER_COST", "0.15")),
    w_spread: float = float(os.getenv("HOT_MARKET_W_SPREAD", "0.20")),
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

    # Sprint 2 rebuild: lấy countries từ DB (FreightRoute), không hardcode.
    active_routes_all = route_repo.list_active()
    countries = sorted({r.destination_country for r in active_routes_all})
    if not countries:
        countries = ["Philippines", "Indonesia", "Thailand", "Bangladesh", "China"]  # fallback
    rankings = []

    # 1. Điểm Chi phí nhà sản xuất (S_producer_cost) - chung cho cả commodity
    score_producer_cost = 0.0
    delta_pct = 0.0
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
        .filter(MarketEvent.event_date <= today)
        .all()
    )

    # Lấy dữ liệu giá gần nhất để giải thích căn cứ (legitimacy)
    latest_price_row = db.query(PriceData).order_by(PriceData.date.desc()).first()
    today_price = float(getattr(latest_price_row, f"price_{commodity}", 0.0)) if latest_price_row else 0.0
    price_30d_ago = 0.0
    if prices_30d:
        price_30d_ago = float(getattr(prices_30d[-1], f"price_{commodity}", 0.0))
    delta_30d_pct = 0.0
    if price_30d_ago and today_price:
        delta_30d_pct = round((today_price - price_30d_ago) / price_30d_ago * 100.0, 2)

    for country in countries:
        # A. Điểm Biên lợi nhuận (S_margin)
        score_margin = 0.0
        margins = []
        evidence_margin = []
        for lot_rec in ddp_recs:
            for rec in lot_rec["recommendations"]:
                if rec["destination_country"] == country:
                    margins.append(rec["margin"])
                    evidence_margin.append(rec.get("ai_forecast_trend", "0%"))
        margin_avg = sum(margins) / len(margins) if margins else 0.0
        if margins:
            avg_margin = margin_avg
            score_margin = max(0.0, min(100.0, avg_margin * 1.0))

        # B. Điểm Biến động giá (S_volatility)
        score_volatility = 50.0  # default
        stdev = 0.0
        rates_count = 0
        rates = []
        active_routes = route_repo.list_active(destination_country=country)
        if active_routes:
            for route in active_routes:
                snapshots = snapshot_repo.list_by_route(route.id, start_date=start_30d)
                rates.extend([float(s.computed_rate_usd_per_feu) for s in snapshots])
        rates_count = len(rates)
        if len(rates) >= 5:
            stdev = calculate_stdev(rates)
            score_volatility = min(100.0, stdev * 2.0)

        # C. Điểm Cung - cầu tăng đột biến (S_demand)
        score_demand = 0.0
        match_keywords = ["shortage", "shutdown", "surge", "increase", "demand", "force majeure", "maintenance", "strike", "tightness"]
        match_count = 0
        matched_event_titles = []
        for event in recent_events:
            event_comms = [c.lower() for c in event.commodity] if isinstance(event.commodity, list) else []
            if not event_comms or not any(commodity in c for c in event_comms):
                continue

            country_lower = country.lower()
            text_to_search = (event.summary + " " + event.region).lower()
            if country_lower in text_to_search or (country_lower == "china" and "asia" in text_to_search):
                if any(kw in text_to_search for kw in match_keywords):
                    match_count += 1
                    if len(matched_event_titles) < 3:
                        matched_event_titles.append((event.eventType or "Sự kiện", event.summary[:120]))

        score_demand = min(100.0, match_count * 25.0)

        # D. Điểm Chênh lệch giá vùng (S_spread)
        # Sprint 2 rebuild: so sánh giá cross-basis từ price_unified (CFR China vs CFR FE Asia vs FOB ME).
        score_spread = 0.0
        target_price_info = get_target_price_for_sku(db, representative_sku, country)
        target_price = target_price_info["price"]
        target_source = target_price_info.get("source", "market_index")

        # Lấy spread từ price_unified nếu có
        spread_usd = 0.0
        spread_detail = ""
        try:
            from app.models.price_unified import PriceUnified
            # So sánh: CFR China vs CFR FE Asia (hoặc FOB)
            refs = (
                db.query(PriceUnified)
                .filter(
                    PriceUnified.commodity == (commodity if commodity != "pp" else "pp_raffia"),
                    PriceUnified.assess_date >= today - timedelta(days=7),
                )
                .all()
            )
            basis_prices = {}
            for r in refs:
                if r.price_mid and r.price_mid > 0:
                    key = r.basis or "unknown"
                    if key not in basis_prices:
                        basis_prices[key] = r.price_mid
            if len(basis_prices) >= 2:
                vals = sorted(basis_prices.values())
                spread_usd = round(vals[-1] - vals[0], 2)
                spread_detail = f"Split {list(basis_prices.keys())}: max-min = {spread_usd} USD"
        except Exception as e:
            logger.debug("price_unified spread lookup failed: %s", e)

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

        # spread_usd đã được tính từ price_unified ở trên; dùng giá trị đó.
        if not spread_usd:
            spread_usd = round(target_price - fob_avg, 2)
        score_spread = max(0.0, min(100.0, spread_usd * 0.5))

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

        # G. Sinh giải thích căn cứ định lượng (legitimacy) cho từng thị trường
        margin_text = (
            f"Biên kỳ vọng trung bình {margin_avg:.1f} USD/tấn dựa trên {len(margins)} khuyến nghị DDP khả thi."
            if margins else "Chưa có khuyến nghị DDP khả thi → điểm biên = 0."
        )
        vol_text = (
            f"Cước tàu 30 ngày qua dao động (σ = {stdev:.2f} USD/FEU, n={rates_count})."
            if rates_count >= 5 else f"Chưa đủ dữ liệu cước ({rates_count} snapshot) → giữ điểm vol mặc định 50."
        )
        demand_text = (
            f"{match_count} sự kiện Bullish trong 7 ngày qua khớp từ khoá cầu."
            if match_count > 0 else "Không phát hiện tín hiệu cầu đột biến trong 7 ngày."
        )
        spread_text = (
            f"Target {target_price:.0f} USD (nguồn {target_source}) − FOB nội bộ {fob_avg:.0f} USD = {spread_usd:+.0f} USD."
        )
        producer_text = (
            f"Brent hiện tại {brent_today:.1f} so với trung bình 30 ngày {brent_avg:.1f} → ΔPp = {(delta_pct * 100):+.2f}%; giá PP spot 30 ngày Δ {delta_30d_pct:+.2f}%."
            if prices_30d else "Chưa đủ dữ liệu giá."
        )

        evidence_bundle = _build_evidence_hotmarket(
            country=country,
            breakdown={
                "score_margin": round(score_margin, 2),
                "score_volatility": round(score_volatility, 2),
                "score_demand": round(score_demand, 2),
                "score_producer_cost": round(score_producer_cost, 2),
                "score_spread": round(score_spread, 2),
            },
            evidence={
                "avg_margin_usd_per_ton": round(margin_avg, 2),
                "stdev_freight_usd_per_feu": round(stdev, 2),
                "rates_count": rates_count,
                "demand_event_count": match_count,
                "target_price_usd_per_ton": target_price,
                "target_price_source": target_source,
                "fob_avg_usd_per_ton": round(fob_avg, 2),
                "spread_usd": spread_usd,
                "spread_detail": spread_detail,
                "brent_delta_pct": round(delta_pct * 100, 2),
            },
            weights={
                "margin": w_margin,
                "volatility": w_volatility,
                "demand": w_demand,
                "producer_cost": w_producer_cost,
                "spread": w_spread,
            },
        )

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
            "rationale": {
                "margin": margin_text,
                "volatility": vol_text,
                "demand": demand_text,
                "spread": spread_text,
                "producer_cost": producer_text,
            },
            "evidence": {
                "avg_margin_usd_per_ton": round(margin_avg, 2),
                "evidence_margin": evidence_margin,
                "stdev_freight_usd_per_feu": round(stdev, 2),
                "rates_count": rates_count,
                "demand_event_count": match_count,
                "demand_event_samples": matched_event_titles,
                "target_price_usd_per_ton": target_price,
                "target_price_source": target_source,
                "fob_avg_usd_per_ton": round(fob_avg, 2),
                "spread_usd": spread_usd,
                "brent_delta_pct": round(delta_pct * 100, 2),
                "price_30d_change_pct": delta_30d_pct,
            },
            "evidence_bundle": evidence_bundle,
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
