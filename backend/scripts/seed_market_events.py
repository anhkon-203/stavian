import os
import sys
import json
from datetime import datetime

# Add the backend directory to python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.models.schema import MarketEvent

def seed_market_events():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    json_path = os.path.join(script_dir, "..", "data", "market_events_seed.json")
    
    if not os.path.exists(json_path):
        print(f"Error: Seed file not found at {json_path}")
        return

    with open(json_path, "r", encoding="utf-8") as f:
        events = json.load(f)

    db = SessionLocal()
    try:
        inserted = 0
        skipped = 0
        
        for ev in events:
            # Check if event already exists to maintain idempotency
            # We match by event_date, event_type, and summary
            exists = db.query(MarketEvent).filter(
                MarketEvent.event_date == datetime.strptime(ev["event_date"], "%Y-%m-%d").date(),
                MarketEvent.event_type == ev["event_type"],
                MarketEvent.summary == ev["summary"]
            ).first()
            
            if exists:
                skipped += 1
                continue
                
            db_event = MarketEvent(
                event_date=datetime.strptime(ev["event_date"], "%Y-%m-%d").date(),
                commodity=ev["commodity"],
                region=ev["region"],
                event_type=ev["event_type"],
                direction=ev["direction"],
                severity=float(ev["severity"]),
                confidence=float(ev["confidence"]),
                source=ev["source"],
                summary=ev["summary"],
                time_impact=ev["time_impact"]
            )
            db.add(db_event)
            inserted += 1
            
        db.commit()
        print(f"Seeding completed: {inserted} events inserted, {skipped} events skipped.")
    except Exception as e:
        db.rollback()
        print(f"Failed to seed market events: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    seed_market_events()
