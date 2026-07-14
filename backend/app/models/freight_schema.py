from sqlalchemy import Column, Integer, String, Float, Date, Boolean, ForeignKey, UniqueConstraint
from app.core.database import Base


class FreightRoute(Base):
    __tablename__ = "freight_routes"

    id = Column(Integer, primary_key=True, index=True)
    origin_warehouse_code = Column(String, nullable=False, index=True)
    origin_country = Column(String, nullable=False, index=True)
    destination_country = Column(String, nullable=False, index=True)
    origin_port_code = Column(String, nullable=True)
    destination_port_code = Column(String, nullable=True)
    provider = Column(String, nullable=False, default="bdry_proxy")
    multiplier = Column(Float, nullable=False)
    manual_rate_override_usd_per_feu = Column(Float, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        UniqueConstraint("origin_warehouse_code", "destination_country", name="uq_freight_route"),
    )


class FreightRateSnapshot(Base):
    __tablename__ = "freight_rate_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    route_id = Column(Integer, ForeignKey("freight_routes.id"), nullable=False, index=True)
    snapshot_date = Column(Date, nullable=False, index=True)
    provider = Column(String, nullable=False, default="bdry_proxy")
    raw_provider_rate = Column(Float, nullable=True)
    bdry_index_value = Column(Float, nullable=True)
    rate_origin = Column(String, nullable=True)
    rate_destination = Column(String, nullable=True)
    rate_currency = Column(String, nullable=True)
    rate_container_type = Column(String, nullable=True)
    validity_start = Column(Date, nullable=True)
    validity_end = Column(Date, nullable=True)
    computed_rate_usd_per_feu = Column(Float, nullable=False)

    __table_args__ = (
        UniqueConstraint("route_id", "snapshot_date", name="uq_freight_snapshot_per_day"),
    )
