import os
import json
import logging
from datetime import date
from typing import List, Dict, Any
import pypdf
from openai import OpenAI
from app.core.config import settings

logger = logging.getLogger(__name__)

def extract_text_from_pdf(pdf_path: str) -> str:
    """
    Extracts plain text from a PDF file using pypdf.
    """
    text = ""
    try:
        with open(pdf_path, "rb") as f:
            reader = pypdf.PdfReader(f)
            for page_num, page in enumerate(reader.pages):
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        logger.info(f"Successfully extracted {len(text)} characters from PDF: {pdf_path}")
    except Exception as e:
        logger.error(f"Error extracting text from PDF {pdf_path}: {e}")
        raise e
    return text

def extract_market_events(text: str) -> List[Dict[str, Any]]:
    """
    Parses the text and extracts key market events in JSON format using an OpenAI-compatible client.
    Falls back to mock event extraction if the LLM request fails or LLM_API_KEY is not configured.
    """
    # Helper fallback function
    def get_mock_events(text_content: str) -> List[Dict[str, Any]]:
        text_lower = text_content.lower()
        events = []
        
        # Identify commodities based on keywords
        commodities = []
        if "pp" in text_lower or "polypropylene" in text_lower:
            commodities.append("PP")
        if "pe" in text_lower or "polyethylene" in text_lower:
            commodities.append("PE")
        if "naphtha" in text_lower:
            commodities.append("naphtha")
        if "brent" in text_lower or "crude" in text_lower:
            commodities.append("crude_oil")
        if "ethylene" in text_lower:
            commodities.append("ethylene")
            
        if not commodities:
            commodities = ["PP"]
            
        # Identify regions based on keywords
        region = "Global"
        if "northeast asia" in text_lower:
            region = "Northeast Asia"
        elif "southeast asia" in text_lower:
            region = "Southeast Asia"
        elif "vietnam" in text_lower:
            region = "Vietnam"
        elif "asia" in text_lower:
            region = "Asia"
        elif "europe" in text_lower:
            region = "Europe"
        elif "usa" in text_lower or "us" in text_lower:
            region = "USA"
            
        today_str = date.today().isoformat()
        
        # Construct 2-3 realistic events based on keywords
        if "shutdown" in text_lower or "maintenance" in text_lower or "outage" in text_lower:
            events.append({
                "event_date": today_str,
                "commodity": commodities,
                "region": region,
                "event_type": "production_shutdown",
                "direction": "bullish_price",
                "severity": 0.8,
                "confidence": 0.9,
                "source": "Document Parser Fallback",
                "summary": "Plant maintenance or shutdown detected in document.",
                "time_impact": "1-4 weeks"
            })
            
        if "increase" in text_lower or "rise" in text_lower or "soar" in text_lower:
            events.append({
                "event_date": today_str,
                "commodity": commodities,
                "region": region,
                "event_type": "price_increase",
                "direction": "bullish_price",
                "severity": 0.6,
                "confidence": 0.85,
                "source": "Document Parser Fallback",
                "summary": "Reported price increases or rising costs detected in document.",
                "time_impact": "immediate"
            })
            
        if "decrease" in text_lower or "drop" in text_lower or "decline" in text_lower or "cut" in text_lower:
            events.append({
                "event_date": today_str,
                "commodity": commodities,
                "region": region,
                "event_type": "price_decrease",
                "direction": "bearish_price",
                "severity": 0.7,
                "confidence": 0.8,
                "source": "Document Parser Fallback",
                "summary": "Price cuts, decline, or output cuts detected in document.",
                "time_impact": "1-4 weeks"
            })
            
        # Guarantee at least 2 events
        if len(events) < 2:
            events.append({
                "event_date": today_str,
                "commodity": commodities,
                "region": region,
                "event_type": "market_trend_report",
                "direction": "neutral",
                "severity": 0.4,
                "confidence": 0.7,
                "source": "Document Parser Fallback",
                "summary": "General market trends summary from document.",
                "time_impact": "immediate"
            })
            if len(events) < 2:
                events.append({
                    "event_date": today_str,
                    "commodity": [c for c in ["PP", "PE"] if c not in commodities] or ["PE"],
                    "region": "Global",
                    "event_type": "supply_demand_adjustment",
                    "direction": "neutral",
                    "severity": 0.5,
                    "confidence": 0.75,
                    "source": "Document Parser Fallback",
                    "summary": "Supply and demand adjustment report.",
                    "time_impact": "immediate"
                })
        return events

    # Check if API key is configured
    if not settings.LLM_API_KEY:
        logger.warning("LLM_API_KEY is not configured or is empty. Falling back to mock event extraction.")
        return get_mock_events(text)
        
    try:
        client = OpenAI(api_key=settings.LLM_API_KEY, base_url=settings.LLM_BASE_URL)
        
        prompt = (
            "You are a Document Intelligence Assistant for a commodity price forecasting system.\n"
            "Your task is to parse the following text from a PDF report and extract key market events.\n\n"
            "Return a JSON array of events. Each event in the array MUST strictly follow this JSON schema:\n"
            "{\n"
            "  \"event_date\": \"YYYY-MM-DD\" (the date of the event, or date mentioned in the document, formatted as YYYY-MM-DD. If no date is found, use today's date),\n"
            "  \"commodity\": [\"COMMODITY_1\", \"COMMODITY_2\"] (JSON array of affected commodities, e.g., [\"PP\", \"PE\", \"ethylene\", \"naphtha\", \"crude_oil\"]),\n"
            "  \"region\": \"Region name\" (e.g., \"Northeast Asia\", \"Southeast Asia\", \"Europe\", \"North America\", \"Global\"),\n"
            "  \"event_type\": \"event_type_slug\" (e.g., \"shutdown\", \"maintenance\", \"price_change\", \"demand_surge\", \"supply_glut\", etc.),\n"
            "  \"direction\": \"bullish_price\" or \"bearish_price\" or \"neutral\",\n"
            "  \"severity\": float between 0.0 and 1.0 representing the intensity or impact size,\n"
            "  \"confidence\": float between 0.0 and 1.0 representing the certainty of this extraction,\n"
            "  \"source\": \"source name\" (e.g., \"ICIS\", \"Platts\", \"Document Name\"),\n"
            "  \"summary\": \"Short description/summary of the event\",\n"
            "  \"time_impact\": \"Impact duration\" (e.g., \"immediate\", \"1-4 weeks\", \"1-3 months\", \"long-term\")\n"
            "}\n\n"
            "Document text:\n"
            f"\"\"\"\n{text}\n\"\"\"\n\n"
            "Response (MUST be only a valid JSON array, do not wrap in markdown blocks like ```json ... ```):"
        )
        
        response = client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                {"role": "system", "content": "You are a helpful assistant that extracts information from text and always outputs a valid JSON array and nothing else."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1
        )
        
        content = response.choices[0].message.content.strip()
        # Remove potential markdown formatting if LLM didn't follow the instructions
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()
        
        events = json.loads(content)
        if isinstance(events, list):
            # Validate/sanitize basic fields
            for event in events:
                if "commodity" in event and not isinstance(event["commodity"], list):
                    event["commodity"] = [event["commodity"]]
                if "severity" in event:
                    try:
                        event["severity"] = float(event["severity"])
                    except:
                        event["severity"] = 0.5
                if "confidence" in event:
                    try:
                        event["confidence"] = float(event["confidence"])
                    except:
                        event["confidence"] = 0.8
            return events
        else:
            logger.error("LLM did not return a JSON array of events")
            raise ValueError("LLM response is not a list")
            
    except Exception as e:
        logger.error(f"Error extracting market events with LLM: {e}. Falling back to mock event extraction.")
        return get_mock_events(text)
