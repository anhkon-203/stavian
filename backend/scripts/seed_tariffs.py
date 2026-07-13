"""
seed_tariffs.py
----------------
Seed dữ liệu thuế suất nhập khẩu giả lập cho các nước.
Idempotent: kiểm tra sự tồn tại trước khi insert, cập nhật nếu có thay đổi.
"""
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal, engine, Base
from app.models import tariff_schema  # noqa: F401
from app.models.tariff_schema import Tariff

TARIFFS = [
    {"destination_country": "Philippines", "commodity": "pp", "tariff_pct": 0.05},
    {"destination_country": "Philippines", "commodity": "pe", "tariff_pct": 0.05},
    {"destination_country": "Philippines", "commodity": "pvc", "tariff_pct": 0.07},
    {"destination_country": "Indonesia", "commodity": "pp", "tariff_pct": 0.05},
    {"destination_country": "Indonesia", "commodity": "pe", "tariff_pct": 0.05},
    {"destination_country": "Indonesia", "commodity": "pvc", "tariff_pct": 0.05},
    {"destination_country": "Thailand", "commodity": "pp", "tariff_pct": 0.00},
    {"destination_country": "Thailand", "commodity": "pe", "tariff_pct": 0.00},
    {"destination_country": "Thailand", "commodity": "pvc", "tariff_pct": 0.00},
    {"destination_country": "Bangladesh", "commodity": "pp", "tariff_pct": 0.10},
    {"destination_country": "Bangladesh", "commodity": "pe", "tariff_pct": 0.10},
    {"destination_country": "Bangladesh", "commodity": "pvc", "tariff_pct": 0.12},
    {"destination_country": "China", "commodity": "pp", "tariff_pct": 0.065},
    {"destination_country": "China", "commodity": "pe", "tariff_pct": 0.065},
    {"destination_country": "China", "commodity": "pvc", "tariff_pct": 0.065},
]


def seed_tariffs():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    inserted = 0
    try:
        for t in TARIFFS:
            exists = (
                db.query(Tariff)
                .filter(
                    Tariff.commodity == t["commodity"].lower(),
                    Tariff.destination_country == t["destination_country"],
                )
                .first()
            )
            if exists:
                if exists.tariff_pct != t["tariff_pct"]:
                    exists.tariff_pct = t["tariff_pct"]
                    inserted += 1
                continue

            db.add(Tariff(**t))
            inserted += 1

        db.commit()
        print(f"Tariffs seeding completed. Seeded/Updated: {inserted} tariffs.")
        return inserted
    except Exception as e:
        db.rollback()
        print(f"Failed to seed tariffs: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_tariffs()
