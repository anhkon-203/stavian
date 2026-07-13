from sqlalchemy import Column, Integer, String, Float, Date, Boolean, ForeignKey, UniqueConstraint
from app.core.database import Base


class FreightRoute(Base):
    __tablename__ = "freight_routes"

    id = Column(Integer, primary_key=True, index=True)
    origin_warehouse_code = Column(String, nullable=False, index=True)  # khớp SAP Warehouse.code
    destination_country = Column(String, nullable=False, index=True)    # khớp SalesOrder.market_country
    multiplier = Column(Float, nullable=False)          # hệ số nhân với BDRY index chung
    is_active = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        UniqueConstraint("origin_warehouse_code", "destination_country", name="uq_freight_route"),
    )


class FreightRateSnapshot(Base):
    __tablename__ = "freight_rate_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    route_id = Column(Integer, ForeignKey("freight_routes.id"), nullable=False, index=True)
    snapshot_date = Column(Date, nullable=False, index=True)
    bdry_index_value = Column(Float, nullable=False)            # giá trị BDRY index tại thời điểm fetch
    computed_rate_usd_per_feu = Column(Float, nullable=False)   # = bdry_index_value * route.multiplier

    __table_args__ = (
        UniqueConstraint("route_id", "snapshot_date", name="uq_freight_snapshot_per_day"),
    )
