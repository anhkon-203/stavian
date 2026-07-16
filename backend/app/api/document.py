import os
import shutil
import logging
from datetime import datetime, date
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.schema import Document, MarketEvent
from app.services.doc_parser import extract_text_from_pdf, extract_market_events

logger = logging.getLogger(__name__)
router = APIRouter()

# Create upload directory inside backend/uploads
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/upload")
async def upload_document(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """
    Receives a file upload, saves it, inserts a record into the documents table,
    parses the PDF, extracts market events, saves the events to the market_events table,
    and updates the document status to 'processed'.
    """
    if not file.filename.endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are supported."
        )

    # 1. Insert record into documents table with status "pending"
    db_doc = Document(filename=file.filename, status="pending")
    db.add(db_doc)
    db.commit()
    db.refresh(db_doc)

    # 2. Save the uploaded file to UPLOAD_DIR
    file_path = os.path.join(UPLOAD_DIR, f"{db_doc.id}_{file.filename}")
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        logger.error(f"Failed to save uploaded file {file.filename}: {e}")
        db_doc.status = "failed"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save the uploaded file: {str(e)}"
        )

    # 3. Parse PDF and extract market events
    try:
        # Extract text from the PDF
        text = extract_text_from_pdf(file_path)
        
        if not text.strip():
            raise ValueError("Extracted text is empty. PDF might be scanned or empty.")

        # Extract market events from the text using LLM (or fallback)
        events_data = extract_market_events(text)
        
        # 4. Save events to market_events table
        saved_events_count = 0
        for ev in events_data:
            # Parse date string to python date object
            event_date_val = date.today()
            if "event_date" in ev and ev["event_date"]:
                try:
                    event_date_val = datetime.strptime(ev["event_date"], "%Y-%m-%d").date()
                except Exception as ex:
                    logger.warning(f"Could not parse event date {ev['event_date']}: {ex}")
            if event_date_val > date.today():
                logger.warning(f"Overriding future event date {event_date_val} to today {date.today()}")
                event_date_val = date.today()
            
            db_event = MarketEvent(
                event_date=event_date_val,
                commodity=ev.get("commodity", ["PP"]),
                region=ev.get("region", "Global"),
                event_type=ev.get("event_type", "market_event"),
                direction=ev.get("direction", "neutral"),
                severity=float(ev.get("severity", 0.5)),
                confidence=float(ev.get("confidence", 0.8)),
                source=ev.get("source", file.filename),
                summary=ev.get("summary", ""),
                time_impact=ev.get("time_impact", "immediate")
            )
            db.add(db_event)
            saved_events_count += 1
            
        # 5. Update document status to 'processed'
        db_doc.status = "processed"
        db.commit()

        # Clear forecast caches
        try:
            from app.api.forecast import clear_predict_cache
            clear_predict_cache()
            from app.services.forecasting.ensemble import _FORECAST_CACHE
            _FORECAST_CACHE.clear()
            logger.info("Forecast caches cleared after document upload and market events extraction.")
        except Exception as e:
            logger.error(f"Failed to clear forecast caches after document upload: {e}")
        
        return {
            "message": "Document uploaded and processed successfully",
            "document_id": db_doc.id,
            "filename": db_doc.filename,
            "status": db_doc.status,
            "events_extracted": saved_events_count
        }

    except Exception as e:
        logger.error(f"Error processing document {db_doc.id}: {e}")
        db_doc.status = "failed"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process the document: {str(e)}"
        )

@router.get("/events")
def get_events(db: Session = Depends(get_db)):
    """
    Retrieves all extracted market events from the database, sorted by event_date desc.
    Uses EventRepository for clean data access.
    """
    try:
        from app.repositories.event_repository import EventRepository
        repo = EventRepository(db)
        events = repo.get_all_sorted()
        return [EventRepository.to_dict(ev) for ev in events]
    except Exception as e:
        logger.error(f"Failed to retrieve market events: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve events: {str(e)}"
        )

