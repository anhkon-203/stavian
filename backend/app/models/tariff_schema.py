from sqlalchemy import Column, Integer, String, Float, Boolean, UniqueConstraint
from app.core.database import Base


class Tariff(Base):
    __tablename__ = "tariffs"

    id = Column(Integer, primary_key=True, index=True)
    commodity = Column(String, nullable=False, index=True)              # "pp" | "pe" | "pvc"
    destination_country = Column(String, nullable=False, index=True)    # "Philippines", "Indonesia", ...
    tariff_pct = Column(Float, nullable=False, default=0.0)             # Ví dụ: 0.05 đại diện cho 5%
    is_active = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        UniqueConstraint("commodity", "destination_country", name="uq_tariff_per_country"),
    )
