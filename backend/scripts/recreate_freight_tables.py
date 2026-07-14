import os
import sys

# Load env variables
try:
    with open(".env", "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                os.environ[key.strip()] = val.strip()
except Exception:
    pass

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal, engine, Base
from app.models.freight_schema import FreightRoute, FreightRateSnapshot
from scripts.seed_freight_routes import seed_freight_routes
from app.services.freight_route_service import sync_today_freight_rates

def migrate():
    db = SessionLocal()
    try:
        print("Dropping freight tables...")
        # Drop dependent table first
        FreightRateSnapshot.__table__.drop(bind=engine, checkfirst=True)
        FreightRoute.__table__.drop(bind=engine, checkfirst=True)
        
        print("Creating freight tables...")
        # Recreate them
        FreightRoute.__table__.create(bind=engine)
        FreightRateSnapshot.__table__.create(bind=engine)
        
        print("Seeding freight routes...")
        seed_freight_routes()
        
        print("Syncing today's freight rates...")
        from app.models.schema import PriceData
        latest_data = db.query(PriceData).order_by(PriceData.date.desc()).first()
        freight_index = float(latest_data.freight_index) if (latest_data and latest_data.freight_index) else 1500.0
        print(f"Latest freight index: {freight_index}")
        
        res = sync_today_freight_rates(db, bdry_index_value=freight_index)
        print("Sync result:", res)
        print("Migration and seeding completed successfully!")
    except Exception as e:
        print(f"Migration failed: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    migrate()
