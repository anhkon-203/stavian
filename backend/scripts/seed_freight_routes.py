"""
seed_freight_routes.py
-----------------------
Seed dữ liệu mẫu cho Freight routes (cước biển theo tuyến).
Idempotent: kiểm tra tồn tại trước khi insert, an toàn để chạy lại nhiều lần.
"""
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal, engine, Base
from app.models import freight_schema  # noqa: F401 - registers tables with Base.metadata
from app.models.freight_schema import FreightRoute

FREIGHT_ROUTES = [
    {"origin_warehouse_code": "HCM01", "origin_country": "Vietnam", "destination_country": "Philippines", "multiplier": 0.35},
    {"origin_warehouse_code": "HCM01", "origin_country": "Vietnam", "destination_country": "Indonesia", "multiplier": 0.30},
    {"origin_warehouse_code": "HCM01", "origin_country": "Vietnam", "destination_country": "Thailand", "multiplier": 0.25},
    {"origin_warehouse_code": "HCM01", "origin_country": "Vietnam", "destination_country": "Bangladesh", "multiplier": 0.55},
    {"origin_warehouse_code": "HCM01", "origin_country": "Vietnam", "destination_country": "China", "multiplier": 0.20},
    {"origin_warehouse_code": "HPH01", "origin_country": "Vietnam", "destination_country": "Philippines", "multiplier": 0.38},
    {"origin_warehouse_code": "HPH01", "origin_country": "Vietnam", "destination_country": "Indonesia", "multiplier": 0.33},
    {"origin_warehouse_code": "HPH01", "origin_country": "Vietnam", "destination_country": "Thailand", "multiplier": 0.28},
    {"origin_warehouse_code": "HPH01", "origin_country": "Vietnam", "destination_country": "Bangladesh", "multiplier": 0.50},
    {"origin_warehouse_code": "HPH01", "origin_country": "Vietnam", "destination_country": "China", "multiplier": 0.18},
]


def seed_freight_routes():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    inserted = 0
    try:
        for route in FREIGHT_ROUTES:
            exists = (
                db.query(FreightRoute)
                .filter(
                    FreightRoute.origin_warehouse_code == route["origin_warehouse_code"],
                    FreightRoute.destination_country == route["destination_country"],
                )
                .first()
            )
            if exists:
                # Update multiplier if it has changed
                if exists.multiplier != route["multiplier"]:
                    exists.multiplier = route["multiplier"]
                    inserted += 1
                continue

            db.add(FreightRoute(**route))
            inserted += 1

        db.commit()
        print(f"Freight routes seeding completed. Seeded/Updated: {inserted} routes.")
        return inserted
    except Exception as e:
        db.rollback()
        print(f"Failed to seed freight routes: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_freight_routes()
