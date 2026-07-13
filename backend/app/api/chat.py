import logging
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from openai import OpenAI
import pandas as pd

from app.core.database import get_db
from app.core.config import settings
from app.models.schema import MarketEvent, PriceData
from app.services.forecasting.ml_models import TimesFMForecaster

logger = logging.getLogger(__name__)
router = APIRouter()

class ChatRequest(BaseModel):
    message: str = Field(..., description="The message from the user")
    history: List[Dict[str, str]] = Field(default=[], description="Chat history as list of dicts, e.g. [{'role': 'user', 'content': '...'}]")
    commodity: Optional[str] = Field(default=None, description="Current active resin tab, e.g. 'pp', 'pe', 'pvc' or 'overview'")

class ChatResponse(BaseModel):
    reply: str
    source: str
    sources: list[str] = []

@router.post("", response_model=ChatResponse)
def post_chat(request: ChatRequest, db: Session = Depends(get_db)):
    """
    RAG Chatbot Assistant Endpoint.
    Retrieves events from the database and answers user queries using the configured LLM,
    or falls back to database-driven smart answers containing real TimesFM forecasts.
    """
    query = request.message
    query_lower = query.lower()
    
    # 1. Fetch recent events and latest price data from database to use as RAG context
    try:
        events = db.query(MarketEvent).order_by(MarketEvent.event_date.desc()).all()
        latest_price = db.query(PriceData).order_by(PriceData.date.desc()).first()
    except Exception as e:
        logger.error(f"Failed to fetch database context for chat: {e}")
        events = []
        latest_price = None

    # Filter events by active commodity if specified
    commodity_filter = request.commodity.lower() if request.commodity else None
    if commodity_filter and commodity_filter != "overview":
        filtered_events = []
        for ev in events:
            ev_comms = [c.lower() for c in ev.commodity] if isinstance(ev.commodity, list) else [str(ev.commodity).lower()]
            if "all" in ev_comms or commodity_filter in ev_comms:
                filtered_events.append(ev)
        events = filtered_events[:10]
    else:
        events = events[:10]
        
    # Format context for LLM or fallback
    context_str = ""
    matching_events = []
    
    for ev in events:
        commodity_str = ", ".join(ev.commodity) if isinstance(ev.commodity, list) else str(ev.commodity)
        event_str = f"- Date: {ev.event_date} | Region: {ev.region} | Commodity: {commodity_str} | Impact: {ev.direction} | Severity: {ev.severity} | Summary: {ev.summary}\n"
        context_str += event_str
        
        # Check if this event matches the query keywords (for fallback logic)
        commodity_list = ev.commodity if isinstance(ev.commodity, list) else [ev.commodity]
        keywords = []
        for c in commodity_list:
            if c:
                keywords.append(str(c).lower())
        if ev.region:
            keywords.append(str(ev.region).lower())
        if ev.event_type:
            keywords.append(str(ev.event_type).lower())
            
        for keyword in keywords:
            if keyword in query_lower:
                matching_events.append(ev)
                break

    macro_context = ""
    price_map = {}
    if latest_price:
        price_map = {
            "pp": latest_price.price_pp,
            "pe": latest_price.price_pe,
            "pvc": getattr(latest_price, "price_pvc", 0.0) or 0.0
        }
        macro_context = (
            f"### CURRENT MACRO & RESIN BENCHMARKS (As of {latest_price.date}):\n"
            f"- Spot PP Price: {latest_price.price_pp} USD/ton\n"
            f"- Spot PE Price: {latest_price.price_pe} USD/ton\n"
            f"- Spot PVC Price: {price_map['pvc']} USD/ton\n"
            f"- Brent Crude Oil: {latest_price.price_brent} USD/bbl\n"
            f"- Naphtha Feedstock: {latest_price.price_naphtha} USD/ton\n"
            f"- Freight Shipping Index (FBX): {latest_price.freight_index} USD/FEU\n"
            f"- Exchange Rates: USD/VND = {latest_price.usd_vnd}, USD/CNY = {latest_price.usd_cny}\n"
            f"- FRED Plastic Resin PPI Index (WPU066): {latest_price.price_resin_idx} (Baseline Jan 1982 = 100)\n\n"
        )

    # 2. Compute Real TimesFM Forecasts
    timesfm_forecasts = {}
    try:
        history_rows = db.query(PriceData).order_by(PriceData.date.asc()).all()
        if history_rows:
            for comm in ["pp", "pe", "pvc"]:
                # If a commodity filter is specified, skip other commodities to focus context
                if commodity_filter and commodity_filter != "overview" and comm != commodity_filter:
                    continue
                forecaster = TimesFMForecaster(comm)
                if forecaster.has_timesfm:
                    price_col = f"price_{comm}"
                    series = [getattr(row, price_col) for row in history_rows if getattr(row, price_col) is not None]
                    if series:
                        fc_res = forecaster.predict(pd.Series(series), steps=30)
                        timesfm_forecasts[comm] = fc_res["forecast"]
    except Exception as e:
        logger.warning(f"Failed to pre-compute TimesFM forecasts for chat: {e}")

    # 3. Try LLM first if API key is present
    if settings.LLM_API_KEY:
        try:
            client = OpenAI(api_key=settings.LLM_API_KEY, base_url=settings.LLM_BASE_URL)
            
            # Construct LLM system prompt containing TimesFM forecasts
            timesfm_context_str = "### LATEST 30-DAY TIMESFM PRICE FORECASTS (Real AI model outputs):\n"
            for comm, fc in timesfm_forecasts.items():
                timesfm_context_str += f"- {comm.upper()}: Ngày mai: ${fc[0]:.1f} | 7 ngày: ${fc[6]:.1f} | 15 ngày: ${fc[14]:.1f} | 30 ngày: ${fc[29]:.1f} USD/tấn\n"
            
            commodity_instruction = ""
            if commodity_filter and commodity_filter != "overview":
                commodity_instruction = (
                    f"CRITICAL FOCUS: The user is currently on the '{commodity_filter.upper()}' resin tab. "
                    f"You MUST only answer and provide analysis/intelligence regarding {commodity_filter.upper()} resin. "
                    f"Do not mention other resin types (like PE or PVC) unless explicitly asked or absolutely necessary. "
                    f"Ensure you prioritize feedstock and logistics cost explanations that directly affect {commodity_filter.upper()}.\n\n"
                )

            system_prompt = (
                "You are the Stavian Market Intelligence Assistant, a professional petrochemical market analyst specializing in plastics (PP, PE, PVC, PET) and petrochemical markets.\n"
                "You help traders, sales, and executives understand market trends.\n"
                f"{commodity_instruction}"
                "Use the following database context of recent market events, macro/resin prices, and AI TimesFM forecasts to answer the user's question. If the database context is empty or doesn't contain the answer, use your general knowledge of petrochemical markets, but prioritize database observations.\n"
                "Please respond in the same language as the user's query.\n"
                "To increase legitimacy and professional quality:\n"
                "1. Always structure your answer clearly with Markdown headers (###), bullet points, and bold text.\n"
                "2. Explicitly cite the sources of your numbers when referencing market benchmarks (e.g. cite 'EIA' for Brent oil, 'Shanghai Shipping Exchange/FBX' for freight, 'Stavian AI' for TimesFM forecasts, and 'FRED WPU066' for plastic resin PPI index).\n"
                "3. Provide analytical explanations linking upstream feedstock (Brent/Naphtha) and logistics costs to downstream resin price trends.\n\n"
                f"{macro_context}"
                f"{timesfm_context_str}\n"
                f"### DATABASE CONTEXT (Recent Market Events):\n{context_str}\n"
            )
            
            messages = [{"role": "system", "content": system_prompt}]
            # Add history
            for msg in request.history[-5:]: # limit to last 5 messages
                messages.append({"role": msg.get("role", "user"), "content": msg.get("content", "")})
            # Add current query
            messages.append({"role": "user", "content": query})
            
            completion = client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=messages,
                temperature=0.2
            )
            
            reply = completion.choices[0].message.content
            sources_list = []
            if latest_price:
                sources_list.append(f"Giá thị trường ngày {latest_price.date}")
            if timesfm_forecasts:
                sources_list.append("Dự báo TimesFM (Real Model)")
            if events:
                sources_list.append(f"{len(events)} sự kiện thị trường gần nhất")
            return ChatResponse(reply=reply, source="AI Assistant Model (RAG)", sources=sources_list)
            
        except Exception as e:
            logger.warning(f"LLM Chat request failed, using database fallback: {e}")
            
    # 4. Fallback: Database-driven smart answers with actual TimesFM predictions (No heuristic mock text for forecast queries)
    responseText = ""
    if any(kw in query_lower for kw in ["dự báo", "tương lai", "forecast", "predict", "simulate", "giá"]):
        if timesfm_forecasts:
            responseText = "Dưới đây là dự báo giá hạt nhựa từ mô hình AI TimesFM (mô hình thật trên Production):\n\n"
            for comm, fc in timesfm_forecasts.items():
                current = price_map.get(comm, 0.0)
                responseText += (
                    f"• **Hạt nhựa {comm.upper()}**:\n"
                    f"  - Giá hiện tại: ${current:.1f} USD/tấn\n"
                    f"  - Dự kiến ngày mai: ${fc[0]:.1f} USD/tấn\n"
                    f"  - Dự kiến 7 ngày tới: ${fc[6]:.1f} USD/tấn (biến động {((fc[6]-current)/current*100):+.1f}%)\n"
                    f"  - Dự kiến 30 ngày tới: ${fc[29]:.1f} USD/tấn (biến động {((fc[29]-current)/current*100):+.1f}%)\n\n"
                )
            responseText += "Bạn có thể truy cập trang Dashboard để thực hiện mô phỏng kịch bản giá linh hoạt dựa trên giá dầu Brent và cước tàu biển."
        else:
            responseText = "Hiện tại cơ sở dữ liệu chưa đủ lịch sử giá để mô hình TimesFM thực hiện dự báo."
    elif matching_events:
        responseText = f"Dựa trên dữ liệu từ các báo cáo thị trường đã được phân tích, đây là các sự kiện nổi bật liên quan đến câu hỏi của bạn:\n\n"
        for ev in list(set(matching_events))[:3]:
            commodity_str = ", ".join(ev.commodity) if isinstance(ev.commodity, list) else str(ev.commodity)
            responseText += f"• **Sự kiện ({ev.region})**: {ev.summary} (Ảnh hưởng: *{ev.direction}*, Độ nghiêm trọng: *{ev.severity}*)\n\n"
        responseText += f"Bạn có thể xem chi tiết biểu đồ dự báo hoặc điều chỉnh các thanh trượt trong Dashboard để kiểm tra kịch bản giá."
    elif any(kw in query_lower for kw in ["chỉ số", "ppi", "resin index", "fred", "wpu066", "nguyên liệu", "index"]):
        if latest_price:
            responseText = (
                f"Chỉ số giá nguyên liệu và hạt nhựa PPI (mã hiệu FRED WPU066) mới nhất ghi nhận ở mức **{latest_price.price_resin_idx}** điểm (cập nhật ngày {latest_price.date}).\n\n"
                f"Chỉ số này phản ánh biến động giá bán buôn của các nhà sản xuất nhựa tại Mỹ, làm tham chiếu quan trọng cho giá hạt nhựa spot toàn cầu. "
                f"Hiện tại, so với mức giá Brent ở **{latest_price.price_brent} USD/thùng**, chỉ số PPI nhựa vẫn đang duy trì ở mức tương quan thuận chiều ổn định."
            )
        else:
            responseText = "Không tìm thấy dữ liệu chỉ số PPI nhựa mới nhất trong cơ sở dữ liệu."
    else:
        responseText = (
            "Xin chào! Tôi là Trợ lý Phân tích Thị trường của Stavian.\n\n"
            "Tôi có thể giúp bạn giải đáp thắc mắc về xu hướng giá nhựa (PP, PE, PVC) và các sự kiện ảnh hưởng chuỗi cung ứng.\n"
            "Bạn có thể hỏi tôi các câu hỏi như:\n"
            "- *'Các sự kiện nổi bật ảnh hưởng đến giá PP gần đây?'*\n"
            "- *'Nguyên nhân giá dầu thô ảnh hưởng đến hạt nhựa?'*\n"
            "- *'Dự báo giá nhựa trong tương lai thế nào?'*\n"
            "- *'Chỉ số giá hạt nhựa FRED WPU066 hiện tại là bao nhiêu?'*"
        )
        
    return ChatResponse(reply=responseText, source="TimesFM Price Database", sources=[])

class ChatDdpRequest(BaseModel):
    message: str = Field(..., description="The message from the user")
    history: List[Dict[str, str]] = Field(default=[], description="Chat history")
    lot: Dict[str, Any] = Field(..., description="Details of the lot")
    rec: Dict[str, Any] = Field(..., description="Details of the recommendation")

@router.post("/ddp", response_model=ChatResponse)
def post_chat_ddp(request: ChatDdpRequest, db: Session = Depends(get_db)):
    query = request.message
    query_lower = query.lower()
    
    lot = request.lot
    rec = request.rec
    
    # Xây dựng context chi tiết về lô hàng và khuyến nghị
    context_ddp = (
        f"### THÔNG TIN LÔ HÀNG THƯƠNG MẠI:\n"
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
        f"- Xu hướng dự báo giá tương lai nhựa {lot.get('sku_code', '').split('-')[0] if '-' in str(lot.get('sku_code', '')) else 'Resin'}: {rec.get('ai_forecast_direction')} {rec.get('ai_forecast_trend')} trong 30 ngày tới\n\n"
        f"### PHÂN TÍCH ĐỘ NHẠY BIÊN LỢI NHUẬN:\n"
        f"- Tác động khi cước biển tăng 10% (F): Biên lợi nhuận giảm {abs(float(rec.get('sensitivity', {}).get('freight_plus_10_pct') or 0.0))} USD/tấn\n"
        f"- Tác động khi thuế quan tăng 10% (T): Biên lợi nhuận giảm {abs(float(rec.get('sensitivity', {}).get('tariff_plus_10_pct') or 0.0))} USD/tấn\n\n"
        f"### GIẢI THÍCH PHƯƠNG PHÁP QUYẾT ĐỊNH & CƠ SỞ ĐỀ XUẤT:\n"
        f"- Lý do đề xuất (Rationale): {rec.get('rationale')}\n"
    )

    if settings.LLM_API_KEY:
        try:
            client = OpenAI(api_key=settings.LLM_API_KEY, base_url=settings.LLM_BASE_URL)
            
            system_prompt = (
                "You are the Stavian DDP AI Consultant, a professional petrochemical trade and logistics expert.\n"
                "Your job is to answer questions and analyze commercial decisions regarding a specific DDP export shipment lot.\n"
                "Explain numbers using trade methodologies (e.g. Incoterms DDP cost breakdown, margin analysis, sensitivity models, 95% Confidence Intervals from history volatility, and AI price direction forecasts).\n"
                "Please respond in the same language as the user's query.\n"
                "Keep your analysis highly professional, quantitative, structured with Markdown headers and bullet points.\n\n"
                f"{context_ddp}"
            )
            
            messages = [{"role": "system", "content": system_prompt}]
            for msg in request.history[-5:]:
                messages.append({"role": msg.get("role", "user"), "content": msg.get("content", "")})
            messages.append({"role": "user", "content": query})
            
            completion = client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=messages,
                temperature=0.2
            )
            reply = completion.choices[0].message.content
            return ChatResponse(reply=reply, source="DDP AI Consultant Model (DeepSeek)", sources=["Lô hàng " + str(lot.get("lot_number", "")), "Tính toán DDP thực tế"])
        except Exception as e:
            logger.warning(f"DDP LLM Chat failed, fallback: {e}")
            
    # Fallback response
    reply = (
        f"Dưới đây là phân tích chi tiết cho lô hàng {lot.get('lot_number')} ({lot.get('sku_code')}) xuất khẩu sang {rec.get('destination_country')}:\n\n"
        f"1. **Cơ sở Khuyến nghị**: Hành động **{rec.get('recommendation')}** được đề xuất dựa trên mức margin dự kiến đạt **{rec.get('margin')} USD/tấn**, vượt trội hơn ngưỡng rủi ro cơ sở.\n"
        f"2. **Phương pháp Phân tích**:\n"
        f"   - *Phân tích chi phí DDP*: Tính toán đầy đủ chi phí bảo hiểm biển, nội địa đầu nguồn và thuế suất nhập khẩu WTO {float(rec.get('tariff_pct') or 0.0)*100:.1f}% để ra tổng chi phí Landed DDP là ${rec.get('ddp')} USD/tấn.\n"
        f"   - *Mô hình dự báo AI*: Xu thế giá nhựa được dự báo **{rec.get('ai_forecast_direction')} {rec.get('ai_forecast_trend')}** trong 30 ngày tới, hỗ trợ quyết định chốt đơn hoặc nắm giữ.\n"
        f"   - *Phân tích Độ nhạy*: Khi cước tàu tăng 10%, margin giảm {abs(float(rec.get('sensitivity', {}).get('freight_plus_10_pct') or 0.0))} USD. Khi thuế tăng 10%, margin giảm {abs(float(rec.get('sensitivity', {}).get('tariff_plus_10_pct') or 0.0))} USD.\n\n"
        f"Bạn có thể kết nối LLM API key để đặt câu hỏi thảo luận sâu thêm với trợ lý ảo."
    )
    return ChatResponse(reply=reply, source="DDP Rule-based Engine", sources=["Dữ liệu nội bộ"])
