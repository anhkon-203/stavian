import json
import logging
from typing import Any, Dict, List, Optional
from datetime import datetime, date
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from openai import OpenAI
import pandas as pd

from app.core.database import get_db
from app.core.config import settings
from app.models.schema import MarketEvent, PriceData
from app.services.forecasting.ml_models import TimesFMForecaster
from app.services.qualitative.sentiment_engine import analyze_sentiment_quantitative
from app.services.qualitative.rss_crawler import DEFAULT_FEEDS
from app.services.sap_connector import MockSAPConnector
from app.services.freight_route_service import sync_today_freight_rates
from app.services.financing_cost_service import auto_calculate_financing_costs

logger = logging.getLogger(__name__)
router = APIRouter()

class ChatRequest(BaseModel):
    message: str = Field(..., description="The message from the user")
    history: List[Dict[str, str]] = Field(default=[], description="Chat history as list of dicts, e.g. [{'role': 'user', 'content': '...'}]")
    commodity: Optional[str] = Field(default=None, description="Current active resin tab, e.g. 'pp', 'pe', 'pvc' or 'overview'")
    activeTab: Optional[str] = Field(default=None, description="Optional active intelligence tab to bias context")
    userId: Optional[str] = Field(default=None, description="Optional lightweight conversation identifier")

class ChatResponse(BaseModel):
    reply: str
    source: str
    sources: list[str] = []
    suggestedQuestions: list[str] = []
    insights: Optional[Dict[str, Any]] = None
    context: Optional[Dict[str, Any]] = None


def _build_insight_payload(commodity: Optional[str], db: Session) -> Dict[str, Any]:
    commodity_filter = commodity.lower() if commodity else None
    today = db.query(PriceData).order_by(PriceData.date.desc()).first()
    insight = {
        "has_fresh_price_data": False,
        "has_sap_data": False,
        "has_freight_data": False,
        "has_financing_data": False,
        "commodity": commodity_filter,
    }

    if today:
        insight["latest_price_date"] = str(today.date)
        insight["price_metrics"] = {
            "pp": _safe_float(today.price_pp),
            "pe": _safe_float(today.price_pe),
            "pvc": _safe_float(getattr(today, "price_pvc", 0.0)),
            "brent": _safe_float(today.price_brent),
            "freight": _safe_float(today.freight_index),
        }
        insight["has_fresh_price_data"] = any(v is not None for v in insight["price_metrics"].values())
        insight["has_freight_data"] = insight["price_metrics"]["freight"] is not None

    try:
        sap = MockSAPConnector(db)
        warehouses = sap.get_warehouses()
        skus = sap.get_skus(commodity=commodity_filter)
        inventory = sap.get_inventory()
        insight["sap_summary"] = {
            "warehouse_count": len(warehouses),
            "sku_count": len(skus),
            "inventory_lot_count": len(inventory),
            "warehouses": [w.get("code") for w in warehouses[:5]],
        }
        insight["has_sap_data"] = bool(inventory)
    except Exception as exc:
        logger.debug("SAP insight summary failed: %s", exc)

    try:
        active_skus = [s for s in skus if commodity_filter is None or s.get("commodity", "").lower() == commodity_filter]
        financing_rows = []
        for sku in active_skus[:10]:
            lots = [lot for lot in inventory if lot.get("sku_code") == sku.get("sku_code")]
            for lot in lots[:3]:
                financing_rows.append({
                    "lot_number": lot.get("lot_number"),
                    "sku_code": lot.get("sku_code"),
                    "warehouse_code": lot.get("warehouse_code"),
                    "quantity_remaining_tons": lot.get("quantity_remaining_tons"),
                })
        insight["inventory_sample"] = financing_rows[:10]
        insight["has_inventory_context"] = bool(financing_rows)
        if financing_rows:
            insight["has_sap_data"] = True
    except Exception as exc:
        logger.debug("Inventory insight summary failed: %s", exc)

    try:
        auto_calculate_financing_costs(db, sku_code=commodity_filter)
        insight["has_financing_data"] = True
    except Exception as exc:
        logger.debug("Auto financing insight calculation failed: %s", exc)

    try:
        recent_events = (
            db.query(MarketEvent)
            .filter(MarketEvent.event_date <= date.today())
            .filter(MarketEvent.commodity.contains(commodity_filter) if commodity_filter else True)
            .order_by(MarketEvent.event_date.desc())
            .limit(8)
            .all()
        )
        insight["recent_events"] = [
            {
                "event_date": str(ev.event_date),
                "region": ev.region,
                "event_type": ev.event_type,
                "direction": ev.direction,
                "severity": ev.severity,
                "summary": ev.summary,
            }
            for ev in recent_events
        ]
    except Exception as exc:
        logger.debug("Event insight summary failed: %s", exc)

    try:
        from app.services.forecasting.ensemble import get_ensemble_forecast
        comms_to_predict = [commodity_filter] if (commodity_filter and commodity_filter != "overview") else ["pp", "pe", "pvc"]
        insight["forecasts"] = []
        
        for comm in comms_to_predict:
            history_rows = db.query(PriceData).order_by(PriceData.date.asc()).all()
            series = [getattr(row, f"price_{comm}") for row in history_rows if getattr(row, f"price_{comm}") is not None]
            if series and len(series) >= 5:
                current = float(series[-1])
                forecast = []
                
                try:
                    fc_data = get_ensemble_forecast(comm, steps=14, db=db)
                    raw_fc = fc_data.get("forecast", [])
                    if raw_fc is not None:
                        if hasattr(raw_fc, "tolist"):
                            forecast = raw_fc.tolist()
                        else:
                            forecast = list(raw_fc)
                except Exception:
                    pass
                
                if not forecast:
                    try:
                        forecaster = TimesFMForecaster(comm)
                        if forecaster.has_timesfm:
                            fc_res = forecaster.predict(pd.Series(series), steps=14)
                            raw_fc = fc_res.get("forecast", [])
                            if raw_fc is not None:
                                if hasattr(raw_fc, "tolist"):
                                    forecast = raw_fc.tolist()
                                else:
                                    forecast = list(raw_fc)
                    except Exception:
                        pass
                
                if forecast and len(forecast) >= 14:
                    change_pct = None
                    if current:
                        change_pct = ((float(forecast[-1]) - current) / current) * 100.0
                    insight["forecasts"].append({
                        "commodity": comm,
                        "current": round(current, 2),
                        "7d": round(float(forecast[6]), 2) if len(forecast) > 6 else None,
                        "14d": round(float(forecast[-1]), 2),
                        "change_pct": round(change_pct, 2) if change_pct is not None else None,
                        "direction": "up" if change_pct and change_pct > 1 else "down" if change_pct and change_pct < -1 else "stable",
                        "source": "TimesFM",
                    })
        
        if len(insight["forecasts"]) == 1:
            insight["forecast"] = insight["forecasts"][0]
            
    except Exception as exc:
        logger.debug("Forecast insight calculation failed: %s", exc)

    return insight


def _safe_float(value: Optional[float]) -> Optional[float]:
    try:
        if value is None:
            return None
        return float(value)
    except Exception:
        return None


def _format_insight_markdown(insight: Dict[str, Any]) -> str:
    lines = ["### INSIGHT BRIEFING"]
    if insight.get("latest_price_date"):
        lines.append(f"- Latest price date: {insight['latest_price_date']}")
    if insight.get("price_metrics"):
        metrics = insight["price_metrics"]
        if metrics.get("brent"):
            lines.append(f"- Brent benchmark: ${metrics['brent']} USD/bbl")
        if metrics.get("freight"):
            lines.append(f"- Freight benchmark: {metrics['freight']} USD/FEU")
        for comm in ["pp", "pe", "pvc"]:
            if metrics.get(comm):
                lines.append(f"- {comm.upper()} spot: ${metrics[comm]} USD/ton")
    if insight.get("sap_summary"):
        sap = insight["sap_summary"]
        lines.append(f"- SAP snapshot: {sap.get('sku_count')} SKUs, {sap.get('inventory_lot_count')} lots, {sap.get('warehouse_count')} warehouses")
        if sap.get("warehouses"):
            lines.append(f"  - Top warehouses: {', '.join(sap['warehouses'])}")
    if insight.get("forecasts"):
        for fc in insight["forecasts"]:
            lines.append(f"- TimesFM {fc['commodity'].upper()} forecast: current=${fc['current']}, 7d=${fc['7d']}, 14d=${fc['14d']} ({fc['direction']})")
    if insight.get("recent_events"):
        lines.append(f"- Recent market events loaded: {len(insight['recent_events'])} items")
    if insight.get("has_financing_data"):
        lines.append("- Financing auto-cost: applied")
    return "\n".join(lines)


def _build_suggestions(commodity: Optional[str], insight: Dict[str, Any]) -> List[str]:
    commodity_label = (commodity or "resin").upper()
    suggestions = [
        f"Tóm tắt dự báo giá {commodity_label} trong 7 và 14 ngày tới",
        f"Tác động của Brent và cước biển hiện tại đến {commodity_label}",
        f"Kho nào đang có tồn {commodity_label} tốt nhất để xuất sang Philippines?",
        "Liệt kê 3 sự kiện thị trường gần đây nhất có thể ảnh hưởng đến xu hướng giá",
    ]
    if insight.get("has_sap_data"):
        suggestions.append("Chi phí tài chính đang áp dụng cho lô hàng tồn kho hiện tại là bao nhiêu?")
    if insight.get("forecast"):
        suggestions.append("So sánh dự báo TimesFM và giá spot hiện tại, rủi ro lệch là bao nhiêu?")
    if insight.get("has_freight_data"):
        suggestions.append("Đánh giá ảnh hưởng cước biển hiện tại đến biên lợi nhuận DDP")
    return suggestions[:6]


def _append_context(message: str, insight: Dict[str, Any]) -> str:
    if not insight:
        return message
    return (
        f"{message}\n\n"
        "Use the following operational context as ground truth for the answer. "
        "If a user asks about recommendations, prioritize this factual context over generic assumptions.\n\n"
        f"{_format_insight_markdown(insight)}"
    )


def _normalize_event_payload(ev: MarketEvent) -> Dict[str, Any]:
    commodity_value = ev.commodity
    if isinstance(commodity_value, list):
        commodity_value = ", ".join([str(c) for c in commodity_value])
    return {
        "id": ev.id,
        "date": str(ev.event_date),
        "commodity": commodity_value or "",
        "region": ev.region,
        "eventType": ev.event_type,
        "impact": ev.direction,
        "severity": ev.severity,
        "severityScore": ev.severity,
        "summary": ev.summary,
        "source": ev.source,
    }


def _events_search(message: str, db: Session, limit: int = 8) -> List[Dict[str, Any]]:
    query = db.query(MarketEvent).filter(MarketEvent.event_date <= date.today())
    try:
        if message:
            like = f"%{message}%"
            query = query.filter(
                (MarketEvent.summary.ilike(like))
                | (MarketEvent.source.ilike(like))
                | (MarketEvent.region.ilike(like))
            )
        return [_normalize_event_payload(ev) for ev in query.order_by(MarketEvent.event_date.desc()).limit(limit).all()]
    except Exception as exc:
        logger.warning("Chat events search failed: %s", exc)
        return []


def _build_llm_system_prompt(
    query: str,
    history: List[Dict[str, str]],
    commodity: Optional[str],
    insight: Dict[str, Any],
    events: List[Dict[str, Any]],
) -> str:
    commodity_filter = commodity.lower() if commodity else None
    commodity_instruction = ""
    if commodity_filter and commodity_filter != "overview":
        commodity_instruction = (
            f"CRITICAL FOCUS: The user is currently on the '{commodity_filter.upper()}' resin tab. "
            f"You MUST only answer and provide analysis/intelligence regarding {commodity_filter.upper()} resin. "
            f"Do not mention other resin types (like PE or PVC) unless explicitly asked or absolutely necessary. "
            f"Ensure you prioritize feedstock and logistics cost explanations that directly affect {commodity_filter.upper()}.\n\n"
        )

    events_context = "\n".join(
        [
            f"- {ev.get('event_date')} | {ev.get('region')} | {ev.get('eventType')} | {ev.get('impact')} | {ev.get('severity')} | {ev.get('summary')}"
            for ev in events[:8]
        ]
    )

    macro_context = ""
    if insight.get("latest_price_date") and insight.get("price_metrics"):
        price_metrics = insight["price_metrics"]
        macro_context = (
            "### CURRENT MACRO & RESIN BENCHMARKS:\n"
            f"- Spot PP Price: {price_metrics.get('pp')} USD/ton\n"
            f"- Spot PE Price: {price_metrics.get('pe')} USD/ton\n"
            f"- Spot PVC Price: {price_metrics.get('pvc')} USD/ton\n"
            f"- Brent Crude Oil: {price_metrics.get('brent')} USD/bbl\n"
            f"- Freight Shipping Index (FBX proxy): {price_metrics.get('freight')} USD/FEU\n"
            f"- Exchange Rates: USD/VND = {_safe_float(getattr(__import__('app.models.schema', fromlist=['PriceData']).PriceData.query.order_by(__import__('app.models.schema', fromlist=['PriceData']).PriceData.date.desc()).first(), 'usd_vnd') if False else None)} \n"
        )

    return (
        "You are the Stavian Market Intelligence Assistant, a professional petrochemical market analyst specializing in plastics (PP, PE, PVC, PET) and petrochemical markets.\n"
        "You help traders, sales, and executives understand market trends.\n"
        f"{commodity_instruction}"
        "Use the provided operational context to answer the user's question. If the context is empty or doesn't contain the answer, use your general knowledge of petrochemical markets, but prioritize the provided data.\n"
        "Please respond in the same language as the user's query.\n"
        "To increase legitimacy and professional quality:\n"
        "1. Always structure your answer clearly with Markdown headers (###), bullet points, and bold text.\n"
        "2. Explicitly cite the sources of your numbers when referencing market benchmarks.\n"
        "3. Provide analytical explanations linking upstream feedstock (Brent/Naphtha) and logistics costs to downstream resin price trends.\n\n"
        f"{macro_context}\n"
        f"### OPERATIONAL INSIGHTS\n{_format_insight_markdown(insight)}\n\n"
        f"### MARKET EVENTS\n{events_context}\n"
        f"USER QUESTION: {query}\n"
    )


def _run_llm(messages: List[Dict[str, str]]) -> Optional[str]:
    if not settings.LLM_API_KEY:
        return None
    try:
        client = OpenAI(api_key=settings.LLM_API_KEY, base_url=settings.LLM_BASE_URL)
        completion = client.chat.completions.create(model=settings.LLM_MODEL, messages=messages, temperature=0.2)
        return completion.choices[0].message.content
    except Exception as exc:
        logger.warning("LLM chat failed: %s", exc)
        return None


def _fallback_response(query: str, commodity: Optional[str], insight: Dict[str, Any], events: List[Dict[str, Any]]) -> str:
    query_lower = query.lower()
    commodity_label = (commodity or "resin").upper()
    if any(kw in query_lower for kw in ["dự báo", "tương lai", "forecast", "predict", "giá"]):
        if insight.get("forecasts"):
            res_lines = ["Dưới đây là dự báo giá hạt nhựa từ Stavian AI trên nền dữ liệu thực:\n"]
            for fc in insight["forecasts"]:
                res_lines.append(
                    f"- **{fc['commodity'].upper()}**: Hiện tại=${fc['current']} USD/tấn, 7d=${fc['7d'] or 'N/A'} USD/tấn, 14d=${fc['14d']} USD/tấn (Xu hướng: {fc['direction']})"
                )
            res_lines.append("\nBạn có thể vào Dashboard để mô phỏng kịch bản Brent, freight và logistics.")
            return "\n".join(res_lines)
        return "Hiện tại chưa đủ dữ liệu để chạy dự báo cho câu hỏi này."

    if events and any(kw in query_lower for kw in ["sự kiện", "tin tức", "news", "event"]):
        responseText = f"Các sự kiện gần đây liên quan đến {commodity_label}:\n\n"
        for ev in events[:5]:
            responseText += f"- **{ev.get('event_date')} | {ev.get('region')}**: {ev.get('summary')}\n"
        return responseText

    if insight.get("sap_summary"):
        sap = insight["sap_summary"]
        return (
            f"Tóm tắt dữ liệu SAP hiện có cho {commodity_label}:\n\n"
            f"- Tổng SKU: {sap.get('sku_count')}\n"
            f"- Tổng tồn kho lot: {sap.get('inventory_lot_count')}\n"
            f"- Kho chính: {', '.join(sap.get('warehouses', [])[:5])}\n"
        )

    return (
        f"Xin chào! Tôi là Trợ lý Tình báo Thị trường Stavian AI.\n\n"
        f"Hiện đang theo dõi chủ đang mở: {commodity_label}.\n"
        "Bạn có thể hỏi tôi về:\n"
        "- Dự báo giá và so sánh kịch bản\n"
        "- Cước biển, Brent, nguyên liệu đầu vào\n"
        "- Tồn kho, khuyến nghị DDP và rủi ro tài chính\n"
        "- Sự kiện thị trường gần đây"
    )




@router.post("", response_model=ChatResponse)
def post_chat(request: ChatRequest, db: Session = Depends(get_db)):
    query = request.message.strip()
    if not query:
        raise HTTPException(status_code=400, detail="message is required")

    commodity = request.commodity
    insight = _build_insight_payload(commodity, db)
    events = _events_search(query, db, limit=8)
    system_prompt = _build_llm_system_prompt(query, request.history or [], commodity, insight, events)

    messages = [{"role": "system", "content": system_prompt}]
    for msg in (request.history or [])[-8:]:
        messages.append({"role": msg.get("role", "user"), "content": msg.get("content", "")})
    messages.append({"role": "user", "content": query})

    reply = _run_llm(messages)
    source = "AI Assistant Model (RAG)" if reply else "Rule-based Fallback"
    sources = []
    if insight.get("latest_price_date"):
        sources.append(f"Giá thị trường ngày {insight['latest_price_date']}")
    if insight.get("forecast"):
        sources.append("Dự báo TimesFM")
    if events:
        sources.append(f"{len(events)} sự kiện thị trường gần nhất")
    if reply is None:
        reply = _fallback_response(query, commodity, insight, events)

    return ChatResponse(
        reply=reply,
        source=source,
        sources=sources,
        suggestedQuestions=_build_suggestions(commodity, insight),
        insights=insight,
        context={"events": events[:4], "price_metrics": insight.get("price_metrics")},
    )


@router.get("/context")
def get_chat_context(commodity: Optional[str] = None, db: Session = Depends(get_db)):
    insight = _build_insight_payload(commodity, db)
    return {
        "commodity": commodity,
        "insights": insight,
        "suggestedQuestions": _build_suggestions(commodity, insight),
    }


@router.get("/suggestions")
def get_chat_suggestions(commodity: Optional[str] = None, q: Optional[str] = "", db: Session = Depends(get_db)):
    insight = _build_insight_payload(commodity, db)
    suggestions = _build_suggestions(commodity, insight)
    if q:
        q_lower = q.lower()
        suggestions = [s for s in suggestions if q_lower in s.lower()] or suggestions
    return {"commodity": commodity, "suggestedQuestions": suggestions[:6]}


@router.get("/insights")
def get_chat_insights(commodity: Optional[str] = None, db: Session = Depends(get_db)):
    return _build_insight_payload(commodity, db)


@router.get("/events")
def get_chat_events(commodity: Optional[str] = None, q: Optional[str] = "", db: Session = Depends(get_db)):
    events = _events_search(q, db, limit=20)
    if commodity and commodity.lower() != "overview":
        filtered = []
        for ev in events:
            commodity_value = ev.get("commodity", "")
            if not commodity_value:
                filtered.append(ev)
                continue
            commodity_list = [c.strip().lower() for c in str(commodity_value).split(",")]
            if commodity.lower() in commodity_list or "all" in commodity_list:
                filtered.append(ev)
        events = filtered
    return {"commodity": commodity, "events": events}


class ChatDdpRequest(BaseModel):
    message: str = Field(..., description="The message from the user")
    history: List[Dict[str, str]] = Field(default=[], description="Chat history")
    lot: Dict[str, Any] = Field(..., description="Details of the lot")
    rec: Dict[str, Any] = Field(..., description="Details of the recommendation")
    activeTab: Optional[str] = Field(default=None, description="Optional active intelligence tab to bias context")
    userId: Optional[str] = Field(default=None, description="Optional lightweight conversation identifier")

@router.post("/ddp", response_model=ChatResponse)
def post_chat_ddp(request: ChatDdpRequest, db: Session = Depends(get_db)):
    query = request.message.strip()
    commodity = request.rec.get("sku_code", "").split("-")[0] if request.rec.get("sku_code") else None
    insight = _build_insight_payload(commodity, db)
    events = _events_search(query, db, limit=6)

    lot = request.lot
    rec = request.rec
    context_ddp = (
        "### THÔNG TIN LÔ HÀNG THƯƠNG MẠI:\n"
        f"- Mã lô hàng: {lot.get('lot_number')}\n"
        f"- Mã sản phẩm (SKU): {lot.get('sku_code')}\n"
        f"- Kho nguồn: {lot.get('origin_warehouse_code')}\n"
        f"- Số lượng tồn kho khả dụng: {lot.get('quantity_remaining_tons')} tấn\n"
        f"- Giá vốn FOB gốc: {lot.get('fob_cost_usd_per_ton')} USD/tấn\n\n"
        f"### THÔNG TIN DỰ BÁO DDP SANG QUỐC GIA: {rec.get('destination_country')}\n"
        f"- Giá bán mục tiêu dự kiến (Target Price): {rec.get('target_price')} USD/tấn (Nguồn tham chiếu: {rec.get('target_price_source')})\n"
        f"- Landed DDP Cost (ước tính): {rec.get('ddp')} USD/tấn\n"
        f"- Chi phí tài chính (Financing Cost): {rec.get('financing_cost')} USD/tấn\n"
        f"- Thuế quan nhập khẩu: {rec.get('tariff_cost_usd_per_ton')} USD/tấn ({float(rec.get('tariff_pct') or 0.0)*100:.1f}%)\n"
        f"- Biên lợi nhuận ròng dự kiến (Est. Margin): {rec.get('margin')} USD/tấn\n"
        f"- Khoảng dao động margin khả thi (95% CI): từ {rec.get('margin_ci', [0, 0])[0]} đến {rec.get('margin_ci', [0, 0])[1]} USD/tấn\n"
        f"- Khuyến nghị hành động (AI Recommendation): {rec.get('recommendation')}\n"
        f"- Xu hướng dự báo giá tương lai nhựa {commodity or 'Resin'}: {rec.get('ai_forecast_direction')} {rec.get('ai_forecast_trend')} trong 30 ngày tới\n\n"
        f"### PHÂN TÍCH ĐỘ NHẠY BIÊN LỢI NHUẬN:\n"
        f"- Tác động khi cước biển tăng 10% (F): Biên lợi nhuận giảm {abs(float(rec.get('sensitivity', {}).get('freight_plus_10_pct') or 0.0))} USD/tấn\n"
        f"- Tác động khi thuế quan tăng 10% (T): Biên lợi nhuận giảm {abs(float(rec.get('sensitivity', {}).get('tariff_plus_10_pct') or 0.0))} USD/tấn\n\n"
        f"### CƠ SỞ ĐỀ XUẤT:\n"
        f"- Lý do đề xuất (Rationale): {rec.get('rationale')}\n"
        f"\n{_format_insight_markdown(insight)}\n"
        f"\n### MARKET EVENTS\n"
        + "\n".join([f"- {ev.get('event_date')} | {ev.get('region')} | {ev.get('eventType')} | {ev.get('impact')} | {ev.get('severity')} | {ev.get('summary')}" for ev in events[:5]])
    )

    messages = [{"role": "system", "content": context_ddp}]
    for msg in (request.history or [])[-8:]:
        messages.append({"role": msg.get("role", "user"), "content": msg.get("content", "")})
    messages.append({"role": "user", "content": query})

    reply = _run_llm(messages)
    source = "DDP AI Consultant Model" if reply else "DDP Rule-based Engine"
    sources = ["Lô hàng " + str(lot.get("lot_number", "")), "Tính toán DDP thực tế"]
    if reply is None:
        reply = (
            f"Dưới đây là phân tích chi tiết cho lô hàng {lot.get('lot_number')} ({lot.get('sku_code')}) xuất khẩu sang {rec.get('destination_country')}:\n\n"
            f"1. **Cơ sở Khuyến nghị**: Hành động **{rec.get('recommendation')}** được đề xuất dựa trên mức margin dự kiến đạt **{rec.get('margin')} USD/tấn**, vượt trội hơn ngưỡng rủi ro cơ sở.\n"
            f"2. **Phương pháp Phân tích**:\n"
            f"   - *Phân tích chi phí DDP*: Tính toán đầy đủ chi phí bảo hiểm biển, nội địa đầu nguồn và thuế suất nhập khẩu WTO {float(rec.get('tariff_pct') or 0.0)*100:.1f}% để ra tổng chi phí Landed DDP là ${rec.get('ddp')} USD/tấn.\n"
            f"   - *Mô hình dự báo AI*: Xu thế giá nhựa được dự báo **{rec.get('ai_forecast_direction')} {rec.get('ai_forecast_trend')}** trong 30 ngày tới, hỗ trợ quyết định chốt đơn hoặc nắm giữ.\n"
            f"   - *Phân tích Độ nhạy*: Khi cước tàu tăng 10%, margin giảm {abs(float(rec.get('sensitivity', {}).get('freight_plus_10_pct') or 0.0))} USD. Khi thuế tăng 10%, margin giảm {abs(float(rec.get('sensitivity', {}).get('tariff_plus_10_pct') or 0.0))} USD.\n\n"
            f"Bạn có thể kết nối LLM API key để đặt câu hỏi thảo luận sâu thêm với trợ lý ảo."
        )

    return ChatResponse(reply=reply, source=source, sources=sources, suggestedQuestions=_build_suggestions(commodity, insight), insights=insight)
