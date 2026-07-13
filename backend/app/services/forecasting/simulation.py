from datetime import datetime, date
import numpy as np
import pandas as pd
from app.services.forecasting.ensemble import get_ensemble_forecast

SCENARIO_META = {
    "base": {
        "scenario": "base",
        "label_vi": "Kịch bản cơ sở",
        "label_en": "Base scenario",
        "color": "#a855f7",
        "trigger_factors": [],
    },
    "bull": {
        "scenario": "bull",
        "label_vi": "Kịch bản tích cực (giá tăng)",
        "label_en": "Bullish scenario (price increase)",
        "color": "#22c55e",
        "trigger_factors": [
            {"factor": "Brent", "change_pct": 10, "impact_vi": "Tăng chi phí feedstock Naphtha", "impact_en": "Raises Naphtha feedstock cost"},
            {"factor": "Freight", "change_pct": 15, "impact_vi": "Tăng chi phí logistics nhập khẩu", "impact_en": "Raises import logistics cost"},
            {"factor": "Sentiment", "change_pct": None, "delta": 0.2, "impact_vi": "Tâm lý thị trường tích cực", "impact_en": "Positive market sentiment"},
            {"factor": "Weather", "change_pct": 10, "impact_vi": "Nguy cơ gián đoạn cảng biển", "impact_en": "Port disruption risk"},
        ],
    },
    "bear": {
        "scenario": "bear",
        "label_vi": "Kịch bản tiêu cực (giá xuống)",
        "label_en": "Bearish scenario (price decline)",
        "color": "#ef4444",
        "trigger_factors": [
            {"factor": "Brent", "change_pct": -10, "impact_vi": "Giảm chi phí feedstock Naphtha", "impact_en": "Lowers Naphtha feedstock cost"},
            {"factor": "Freight", "change_pct": -15, "impact_vi": "Giảm chi phí logistics nhập khẩu", "impact_en": "Lowers import logistics cost"},
            {"factor": "Sentiment", "change_pct": None, "delta": -0.2, "impact_vi": "Tâm lý thị trường tiêu cực", "impact_en": "Negative market sentiment"},
            {"factor": "Weather", "change_pct": -10, "impact_vi": "Thời tiết ổn định, logistics thông suốt", "impact_en": "Stable weather, smooth logistics"},
        ],
    },
}

def _fetch_market_context(commodity: str) -> dict:
    """
    Lấy context thực tế từ DB: giá hiện tại, trend 7 ngày, trend 30 ngày, mức Brent, freight.
    Trả về dict trống nếu DB không có dữ liệu.
    """
    try:
        from app.core.database import SessionLocal
        from app.models.schema import PriceData
        db = SessionLocal()
        try:
            rows = db.query(PriceData).order_by(PriceData.date.desc()).limit(35).all()
            if not rows or len(rows) < 2:
                return {}
            rows = list(reversed(rows))  # sắp xếp tăng dần
            price_col = f"price_{commodity.lower()}"
            prices = [getattr(r, price_col) for r in rows if getattr(r, price_col) is not None]
            brents  = [r.price_brent for r in rows if r.price_brent is not None]
            freights = [r.freight_index for r in rows if r.freight_index is not None]

            current_price = prices[-1]
            price_7d_ago  = prices[-8]  if len(prices) >= 8  else prices[0]
            price_30d_ago = prices[-31] if len(prices) >= 31 else prices[0]
            trend_7d_pct  = (current_price - price_7d_ago)  / price_7d_ago  * 100
            trend_30d_pct = (current_price - price_30d_ago) / price_30d_ago * 100

            # Volatility: std dev of daily returns (last 14 ngày)
            daily_returns = [(prices[i] - prices[i-1]) / prices[i-1] * 100 for i in range(max(1, len(prices)-14), len(prices))]
            volatility_pct = float(np.std(daily_returns)) if daily_returns else 0.0

            return {
                "current_price": round(current_price, 2),
                "trend_7d_pct": round(trend_7d_pct, 2),
                "trend_30d_pct": round(trend_30d_pct, 2),
                "volatility_pct": round(volatility_pct, 2),
                "latest_brent": round(brents[-1], 2) if brents else None,
                "brent_7d_pct": round((brents[-1] - brents[-8]) / brents[-8] * 100, 2) if len(brents) >= 8 else None,
                "latest_freight": round(freights[-1], 2) if freights else None,
                "freight_7d_pct": round((freights[-1] - freights[-8]) / freights[-8] * 100, 2) if len(freights) >= 8 else None,
                "last_date": rows[-1].date.strftime("%d/%m/%Y"),
            }
        finally:
            db.close()
    except Exception:
        return {}


def format_forecast_points(dates: list, forecast: list, lower: list, upper: list) -> list[dict]:
    """
    Helper to format forecast arrays into list of dicts with 'date', 'price', 'lower_bound', 'upper_bound'.
    """
    points = []
    for d, p, l, u in zip(dates, forecast, lower, upper):
        # Convert date to string format (YYYY-MM-DD)
        if isinstance(d, (datetime, date)):
            d_str = d.strftime("%Y-%m-%d")
        else:
            d_str = str(d)[:10]
            
        points.append({
            "date": d_str,
            "price": round(float(p), 2),
            "lower_bound": round(float(l), 2),
            "upper_bound": round(float(u), 2)
        })
    return points

def run_scenario_simulation(
    commodity: str,
    steps: int = 30,
    brent_change_pct: float = 0.0,
    freight_change_pct: float = 0.0,
    sentiment_shock: float = 0.0,
    weather_shock: float = 0.0
) -> list[dict]:
    """
    Runs the ensemble forecaster with the given scenario adjustments and returns
    a list of dictionaries formatted for the API response.
    Weather shock (e.g. typhoons) dynamically boosts freight index and adds positive sentiment pressure.
    """
    # Typhoon/weather disruption directly drives up freight logistics costs and adds bullish panic
    adjusted_freight_pct = freight_change_pct + (weather_shock * 1.2)
    adjusted_sentiment = sentiment_shock + (weather_shock / 100.0) * 0.4
    
    ensemble_res = get_ensemble_forecast(
        commodity=commodity,
        steps=steps,
        brent_change_pct=brent_change_pct,
        freight_change_pct=adjusted_freight_pct,
        sentiment_shock=adjusted_sentiment
    )
    
    return format_forecast_points(
        dates=ensemble_res["dates"],
        forecast=ensemble_res["forecast"],
        lower=ensemble_res["lower"],
        upper=ensemble_res["upper"]
    )

def run_standard_scenarios(commodity: str, steps: int = 30) -> dict:
    """
    Runs the three standard scenarios:
    1. Base: No changes
    2. Bull: +10% Brent, +15% Freight, positive sentiment shock (+0.2), weather shock (+10%)
    3. Bear: -10% Brent, -15% Freight, negative sentiment shock (-0.2), weather shock (0%)
    """
    base_forecast = run_scenario_simulation(
        commodity=commodity,
        steps=steps,
        brent_change_pct=0.0,
        freight_change_pct=0.0,
        sentiment_shock=0.0,
        weather_shock=0.0
    )
    
    bull_forecast = run_scenario_simulation(
        commodity=commodity,
        steps=steps,
        brent_change_pct=10.0,
        freight_change_pct=15.0,
        sentiment_shock=0.2,
        weather_shock=10.0
    )
    
    bear_forecast = run_scenario_simulation(
        commodity=commodity,
        steps=steps,
        brent_change_pct=-10.0,
        freight_change_pct=-15.0,
        sentiment_shock=-0.2,
        weather_shock=-10.0
    )
    
    def _enrich(key: str, forecast_points: list) -> dict:
        meta = SCENARIO_META[key]
        price_change_pct_30d = None
        if forecast_points and len(forecast_points) >= 1:
            first_price = forecast_points[0].get("price", 0)
            last_price = forecast_points[-1].get("price", 0)
            if first_price > 0:
                price_change_pct_30d = round((last_price - first_price) / first_price * 100, 2)
        return {
            **meta,
            "price_change_pct_30d": price_change_pct_30d,
            "forecast": forecast_points,
        }

    return {
        "base": _enrich("base", base_forecast),
        "bull": _enrich("bull", bull_forecast),
        "bear": _enrich("bear", bear_forecast),
    }

def generate_scenario_reasoning(
    commodity: str,
    brent: float,
    freight: float,
    sentiment: float,
    weather: float,
    lang: str = "vi",
    precomputed_forecast: list | None = None
) -> str:
    """
    Tạo phân tích thị trường chi tiết dựa trên dữ liệu thực từ DB + các biến kịch bản.
    Bao gồm: giá hiện tại, trend 7/30 ngày, volatility, mức Brent thực tế, và tác động kịch bản.
    Nếu truyền precomputed_forecast (list của list/ndarray), sẽ dùng ngay mà không gọi ensemble lại.
    """
    # 1. Fetch historical context
    ctx = _fetch_market_context(commodity)
    c_code = commodity.upper()
    net_impact = brent * 1.4 + freight * 0.7 + weather * 1.0 + sentiment * 120.0

    # 2. Get real TimesFM + Ensemble forecast values for the scenario
    forecast_price_1 = 0.0
    forecast_price_7 = 0.0
    forecast_price_15 = 0.0
    forecast_price_30 = 0.0

    if precomputed_forecast is not None:
        # Reuse already-computed forecast - avoid double ensemble call
        try:
            # Handle list of dicts (from formatted forecast points) or list/ndarray of floats
            if len(precomputed_forecast) > 0 and isinstance(precomputed_forecast[0], dict):
                prices = [float(pt.get("price", 0.0)) for pt in precomputed_forecast]
            else:
                prices = [float(p) for p in precomputed_forecast]

            if len(prices) >= 1:
                forecast_price_1 = prices[0]
            if len(prices) >= 7:
                forecast_price_7 = prices[6]
            if len(prices) >= 15:
                forecast_price_15 = prices[14]
            if len(prices) >= 30:
                forecast_price_30 = prices[29]
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"Failed to use precomputed_forecast: {e}")
    else:
        try:
            steps_needed = max(7, steps)
            ensemble_res = get_ensemble_forecast(
                commodity=commodity,
                steps=steps_needed,
                brent_change_pct=brent,
                freight_change_pct=freight + (weather * 1.2),
                sentiment_shock=sentiment + (weather / 100.0) * 0.4
            )
            fc_prices = ensemble_res["forecast"]
            if len(fc_prices) >= 1:
                forecast_price_1 = float(fc_prices[0])
            if len(fc_prices) >= 7:
                forecast_price_7 = float(fc_prices[6])
            if len(fc_prices) >= 15:
                forecast_price_15 = float(fc_prices[14])
            if len(fc_prices) >= 30:
                forecast_price_30 = float(fc_prices[29])
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"Failed to get scenario forecast for reasoning: {e}")

    # 3. Call LLM if API Key is configured
    from app.core.config import settings
    if settings.LLM_API_KEY:
        try:
            # Query recent market events from DB to enrich the reasoning context
            db_events_str = ""
            try:
                from app.core.database import SessionLocal
                from app.models.schema import MarketEvent
                from datetime import date, timedelta
                db = SessionLocal()
                
                # Filter for events within the last 45 days (relative to current date)
                cutoff_date = date.today() - timedelta(days=45)
                
                # Query events that affect this commodity or 'all', sorted by event_date desc
                all_events = db.query(MarketEvent).filter(MarketEvent.event_date >= cutoff_date).order_by(MarketEvent.event_date.desc()).all()
                matching_events = []
                for ev in all_events:
                    ev_comms = [c.lower() for c in ev.commodity] if isinstance(ev.commodity, list) else []
                    if "all" in ev_comms or commodity.lower() in ev_comms:
                        matching_events.append(ev)
                    if len(matching_events) >= 4:
                        break
                
                if matching_events:
                    db_events_str = "Các sự kiện thị trường/định tính gần đây ảnh hưởng trực tiếp:\n"
                    for ev in matching_events:
                        db_events_str += f"- Ngày {ev.event_date} ({ev.source}): {ev.summary} [Mức độ nghiêm trọng: {ev.severity:.1f}, Xu hướng giá: {ev.direction}]\n"
                else:
                    db_events_str = "Không có sự kiện biến động định tính lớn nào được ghi nhận trong 45 ngày gần đây.\n"
                db.close()
            except Exception as e:
                import logging
                logging.getLogger(__name__).warning(f"Failed to fetch market events for reasoning: {e}")

            from openai import OpenAI
            client = OpenAI(api_key=settings.LLM_API_KEY, base_url=settings.LLM_BASE_URL)
            
            fc_details = (
                f"- Dự kiến ngày mai: ${forecast_price_1:.1f} USD/tấn\n"
                f"- Dự kiến 7 ngày tới: ${forecast_price_7:.1f} USD/tấn\n"
            )
            if forecast_price_15 > 0:
                fc_details += f"- Dự kiến 15 ngày tới: ${forecast_price_15:.1f} USD/tấn\n"
            if forecast_price_30 > 0:
                fc_details += f"- Dự kiến 30 ngày tới: ${forecast_price_30:.1f} USD/tấn\n"

            # Xác định loại kịch bản
            if brent >= 5 and freight >= 5:
                scenario_type = "bull"
                scenario_label_vi = "TÍCH CỰC (Giá Tăng)"
                scenario_label_en = "BULLISH (Price Increase)"
                scenario_color_hint = "tăng mạnh"
            elif brent <= -5 and freight <= -5:
                scenario_type = "bear"
                scenario_label_vi = "TIÊU CỰC (Giá Xuống)"
                scenario_label_en = "BEARISH (Price Decline)"
                scenario_color_hint = "giảm mạnh"
            else:
                scenario_type = "base"
                scenario_label_vi = "CƠ SỞ (Baseline)"
                scenario_label_en = "BASE (Baseline)"
                scenario_color_hint = "ổn định"

            prompt = (
                f"Hãy đóng vai trò là chuyên gia phân tích thị trường hóa dầu cao cấp của Stavian Market Intelligence.\n"
                f"Viết bài phân tích thị trường **kịch bản {scenario_label_vi}** cho {c_code}, khoảng 400-500 từ bằng ngôn ngữ {lang}.\n\n"
                f"## Dữ liệu thực tế hiện tại\n"
                f"- Giá giao ngay: ${ctx.get('current_price', 'N/A')} USD/tấn (cập nhật {ctx.get('last_date','N/A')})\n"
                f"- Xu hướng 7 ngày: {ctx.get('trend_7d_pct', 0):+.1f}% | 30 ngày: {ctx.get('trend_30d_pct', 0):+.1f}%\n"
                f"- Dầu thô Brent: ${ctx.get('latest_brent', 'N/A')} USD/thùng\n"
                f"- Cước tàu biển: ${ctx.get('latest_freight', 'N/A')} USD/FEU\n\n"
                f"## Giả định kịch bản {scenario_label_vi}\n"
                f"- Dầu Brent thay đổi: **{brent:+.1f}%** → {'tăng chi phí feedstock Naphtha, đẩy giá nhựa tăng' if brent > 0 else 'giảm chi phí feedstock, tạo áp lực giảm giá'}\n"
                f"- Cước tàu biển thay đổi: **{freight:+.1f}%** → {'tăng chi phí logistics nhập khẩu' if freight > 0 else 'giảm chi phí logistics, cải thiện biên lợi nhuận nhập khẩu'}\n"
                f"- Tâm lý thị trường: **{sentiment:+.2f}** → {'tích cực, nhu cầu tăng' if sentiment > 0 else 'tiêu cực, nhu cầu yếu' if sentiment < 0 else 'trung lập'}\n"
                f"{'- Thời tiết/gián đoạn: **+' + str(weather) + '%** → nguy cơ gián đoạn cảng biển, thắt chặt nguồn cung' if weather > 0 else ''}\n\n"
                f"## Dự báo giá từ Stavian AI\n"
                f"{fc_details}\n"
                f"## Sự kiện thị trường gần đây\n"
                f"{db_events_str}\n"
                f"## Yêu cầu cấu trúc bài viết\n"
                f"### 1. Tác Động Trực Tiếp Của Kịch Bản {scenario_label_vi}\n"
                f"Phân tích cơ chế truyền dẫn: Brent {brent:+.0f}% → Naphtha → ethylene/propylene → giá {c_code}. "
                f"Cước tàu {freight:+.0f}% → chi phí CIF → chênh lệch giá nội địa vs nhập khẩu. "
                f"Định lượng tác động giá (USD/tấn) trong kịch bản này.\n"
                f"### 2. Xác Suất Và Điều Kiện Xảy Ra\n"
                f"Liệt kê 3-4 điều kiện thực tế phải xảy ra để kịch bản {'tăng giá' if scenario_type == 'bull' else 'giảm giá' if scenario_type == 'bear' else 'cơ sở'} này thành hiện thực. "
                f"Đánh giá xác suất ngắn hạn (1-4 tuần) dựa trên dữ liệu hiện tại.\n"
                f"### 3. Tác Động Từ Sự Kiện Định Tính\n"
                f"Liên hệ các sự kiện thị trường trong DB ở trên với kịch bản {scenario_label_vi}: "
                f"sự kiện nào ủng hộ / phản bác kịch bản này? Ảnh hưởng thực tế đến giao dịch hạt nhựa {c_code}.\n"
                f"### 4. Khuyến Nghị Giao Dịch Kịch Bản {scenario_label_vi}\n"
                f"{'- Nếu kịch bản tăng giá xảy ra: khuyến nghị mua sớm, tích trữ hàng tồn kho, hedge giá' if scenario_type == 'bull' else '- Nếu kịch bản giảm giá xảy ra: khuyến nghị trì hoãn mua, giảm tồn kho, đàm phán giá thấp hơn' if scenario_type == 'bear' else '- Kịch bản cơ sở: duy trì chiến lược mua đều, theo dõi tín hiệu từ Brent và cước tàu'}. "
                f"Mức giá kỳ vọng 30 ngày theo kịch bản này.\n"
                f"- Nguồn: Stavian DB, EIA (Brent), Drewry/SSE (cước tàu), FRED WPU066."
            )
            
            completion = client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            f"You are a senior petrochemical market analyst at Stavian Market Intelligence. "
                            f"You are writing a {scenario_label_en} scenario analysis — be direct about price direction, "
                            f"use specific numbers, and make the bullish or bearish case clearly. "
                            f"Always write complete, structured analyses in Markdown. Never truncate. Write at least 400 words. "
                            f"Include all 4 sections. Be specific about price mechanisms and trade recommendations."
                        )
                    },
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,
            )
            return completion.choices[0].message.content.strip()
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"LLM Reasoning generation failed, using fallback: {e}")

    # 4. Fallback Template (using actual TimesFM forecast prices)
    if lang.lower() == "vi":
        c_name = "PP (Polypropylene)" if c_code == "PP" else "PE (Polyethylene)" if c_code == "PE" else "PVC (Polyvinyl Chloride)"

        # --- Phân tích dữ liệu thực ---
        context_lines = []
        if ctx:
            price_str = f"${ctx['current_price']:,.1f}/tấn"
            context_lines.append(f"Giá {c_name} hiện tại: {price_str} (cập nhật {ctx['last_date']})")

            t7 = ctx['trend_7d_pct']
            t30 = ctx['trend_30d_pct']
            direction_7d = "tăng" if t7 > 0 else "giảm"
            direction_30d = "tăng" if t30 > 0 else "giảm"
            context_lines.append(
                f"Xu hướng lịch sử: {direction_7d} {abs(t7):.1f}% trong 7 ngày qua, "
                f"{direction_30d} {abs(t30):.1f}% trong 30 ngày qua"
            )

            vol = ctx['volatility_pct']
            vol_label = "cao" if vol > 1.5 else ("trung bình" if vol > 0.7 else "thấp")
            context_lines.append(f"Biến động giá: {vol_label} ({vol:.2f}% độ lệch chuẩn hàng ngày)")

            if ctx.get('latest_brent'):
                brent_str = f"${ctx['latest_brent']:.2f}/bbl"
                b7 = ctx.get('brent_7d_pct')
                brent_trend = f" ({'+' if b7 and b7>0 else ''}{b7:.1f}% so với 7 ngày trước)" if b7 is not None else ""
                context_lines.append(f"Dầu thô Brent thực tế: {brent_str}{brent_trend}")

            if ctx.get('latest_freight'):
                f7 = ctx.get('freight_7d_pct')
                freight_trend = f" ({'+' if f7 and f7>0 else ''}{f7:.1f}% so với 7 ngày trước)" if f7 is not None else ""
                context_lines.append(f"Cước vận tải biển thực tế: ${ctx['latest_freight']:,.0f}/FEU{freight_trend}")

        # --- Phân tích yếu tố kịch bản ---
        scenario_lines = []
        if brent > 3:
            scenario_lines.append(f"• Brent tăng +{brent:.0f}%: đẩy chi phí Naphtha (feedstock) tăng tương ứng ~{brent*0.8:.0f}%, gây áp lực tăng giá nhựa đầu ra")
        elif brent < -3:
            scenario_lines.append(f"• Brent giảm {brent:.0f}%: giảm chi phí Naphtha ~{abs(brent)*0.8:.0f}%, hỗ trợ biên lợi nhuận nhà sản xuất")
        if freight > 3:
            scenario_lines.append(f"• Cước biển tăng +{freight:.0f}%: chi phí nhập khẩu hạt nhựa tăng, đẩy giá bán nội địa lên cao")
        elif freight < -3:
            scenario_lines.append(f"• Cước biển giảm {freight:.0f}%: logistics được tối ưu, chi phí đưa hàng về cảng giảm")
        if weather > 3:
            scenario_lines.append(f"• Bão/thời tiết cực đoan (+{weather:.0f}%): nguy cơ đóng cửa cảng, chậm bốc dỡ, tăng phí bảo hiểm hàng hải")
        if sentiment > 0.05:
            scenario_lines.append(f"• Địa chính trị leo thang: tâm lý găm hàng, phí rủi ro tăng, chuỗi cung ứng bị gián đoạn")
        elif sentiment < -0.05:
            scenario_lines.append(f"• Tâm lý ổn định: cung - cầu tái cân bằng, áp lực đầu cơ giảm")

        # --- Kết luận xu hướng ---
        if net_impact > 15:
            outlook = f"xu hướng TĂNG GIÁ MẠNH (~+{net_impact:.0f} điểm tác động tổng hợp)"
        elif net_impact > 3:
            outlook = f"xu hướng tăng nhẹ (~+{net_impact:.0f} điểm tác động)"
        elif net_impact < -15:
            outlook = f"xu hướng GIẢM GIÁ MẠNH (~{net_impact:.0f} điểm tác động tổng hợp)"
        elif net_impact < -3:
            outlook = f"xu hướng giảm nhẹ (~{net_impact:.0f} điểm tác động)"
        else:
            outlook = "xu hướng ổn định đi ngang (tác động tổng hợp gần trung tính)"

        parts = []
        if context_lines:
            parts.append("📊 DỮ LIỆU THỰC TẾ:\n" + "\n".join(context_lines))
        if scenario_lines:
            parts.append("⚡ TÁC ĐỘNG KỊCH BẢN GIẢ ĐỊNH:\n" + "\n".join(scenario_lines))
        
        fc_lines = [
            f"• Dự báo ngày mai: ${forecast_price_1:.1f} USD/tấn",
            f"• Dự báo 7 ngày tới: ${forecast_price_7:.1f} USD/tấn"
        ]
        if forecast_price_15 > 0:
            fc_lines.append(f"• Dự báo 15 ngày tới: ${forecast_price_15:.1f} USD/tấn")
        if forecast_price_30 > 0:
            fc_lines.append(f"• Dự báo 30 ngày tới: ${forecast_price_30:.1f} USD/tấn")
        fc_str = "\n".join(fc_lines)

        parts.append(
            f"🔮 DỰ BÁO XU HƯỚNG MÔ HÌNH AI TIMESFM:\n"
            f"{fc_str}\n\n"
            f"Mô hình AI dự báo {c_name} sẽ có {outlook}."
        )

        return "\n\n".join(parts)

    else:
        c_name = "PP (Polypropylene)" if c_code == "PP" else "PE (Polyethylene)" if c_code == "PE" else "PVC (Polyvinyl Chloride)"

        context_lines = []
        if ctx:
            context_lines.append(f"Current {c_name} price: ${ctx['current_price']:,.1f}/ton (as of {ctx['last_date']})")
            t7, t30 = ctx['trend_7d_pct'], ctx['trend_30d_pct']
            context_lines.append(
                f"Price trend: {'+' if t7>0 else ''}{t7:.1f}% over 7 days, "
                f"{'+' if t30>0 else ''}{t30:.1f}% over 30 days"
            )
            vol = ctx['volatility_pct']
            vol_label = "high" if vol > 1.5 else ("moderate" if vol > 0.7 else "low")
            context_lines.append(f"Volatility: {vol_label} ({vol:.2f}% daily std dev)")
            if ctx.get('latest_brent'):
                b7 = ctx.get('brent_7d_pct')
                brent_trend = f" ({'+' if b7 and b7>0 else ''}{b7:.1f}% vs 7d ago)" if b7 is not None else ""
                context_lines.append(f"Brent crude: ${ctx['latest_brent']:.2f}/bbl{brent_trend}")
            if ctx.get('latest_freight'):
                f7 = ctx.get('freight_7d_pct')
                freight_trend = f" ({'+' if f7 and f7>0 else ''}{f7:.1f}% vs 7d ago)" if f7 is not None else ""
                context_lines.append(f"Freight index: ${ctx['latest_freight']:,.0f}/FEU{freight_trend}")

        scenario_lines = []
        if brent > 3:
            scenario_lines.append(f"• Brent +{brent:.0f}%: upstream Naphtha feedstock costs rise ~{brent*0.8:.0f}%, pressuring resin prices upward")
        elif brent < -3:
            scenario_lines.append(f"• Brent {brent:.0f}%: Naphtha costs ease ~{abs(brent)*0.8:.0f}%, supporting producer margins")
        if freight > 3:
            scenario_lines.append(f"• Freight +{freight:.0f}%: import landed costs rise, domestic pricing likely adjusts upward")
        elif freight < -3:
            scenario_lines.append(f"• Freight {freight:.0f}%: logistics costs optimized, import economics improve")
        if weather > 3:
            scenario_lines.append(f"• Weather risk +{weather:.0f}%: port closures, loading delays, marine insurance surcharges")
        if sentiment > 0.05:
            scenario_lines.append(f"• Geopolitical escalation: hoarding behavior, elevated risk premiums, supply chain disruption")
        elif sentiment < -0.05:
            scenario_lines.append(f"• Stable sentiment: supply-demand rebalancing, speculative pressure easing")

        if net_impact > 15:
            outlook = f"a STRONG UPWARD trend (~+{net_impact:.0f} composite impact points)"
        elif net_impact > 3:
            outlook = f"a mild upward trend (~+{net_impact:.0f} impact points)"
        elif net_impact < -15:
            outlook = f"a STRONG DOWNWARD trend (~{net_impact:.0f} composite impact points)"
        elif net_impact < -3:
            outlook = f"a mild downward trend (~{net_impact:.0f} impact points)"
        else:
            outlook = "a stable sideways trend (near-neutral composite impact)"

        parts = []
        if context_lines:
            parts.append("📊 MARKET DATA:\n" + "\n".join(context_lines))
        if scenario_lines:
            parts.append("⚡ SCENARIO SHOCK IMPACT:\n" + "\n".join(scenario_lines))
        
        fc_lines = [
            f"• Tomorrow's forecast: ${forecast_price_1:.1f} USD/ton",
            f"• 7-day forecast: ${forecast_price_7:.1f} USD/ton"
        ]
        if forecast_price_15 > 0:
            fc_lines.append(f"• 15-day forecast: ${forecast_price_15:.1f} USD/ton")
        if forecast_price_30 > 0:
            fc_lines.append(f"• 30-day forecast: ${forecast_price_30:.1f} USD/ton")
        fc_str = "\n".join(fc_lines)

        parts.append(
            f"🔮 AI TIMESFM MODEL OUTLOOK:\n"
            f"{fc_str}\n\n"
            f"AI model projects {c_name} to show {outlook}."
        )

        return "\n\n".join(parts)

