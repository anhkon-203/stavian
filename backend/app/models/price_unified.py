"""
price_unified.py
----------------
Bảng multi-source mới (additive, không phá price_data cũ).

Mục tiêu: mỗi record = (date, commodity, grade, basis, source) → price.
Một commodity có thể có nhiều baseline khác nhau:
  - "CFR FE Asia" từ internal Book2
  - "CFR SE Asia" từ ICIS
  - "CFR China Main Ports" từ ICIS
  - "FOB China" từ Platts/Polymerscan

Đồng thời cung cấp view v_price_unified_pp_raffia cho forecast downstream,
và bảng alert_log cho real-time threshold watcher.
"""
from sqlalchemy import Column, Integer, String, Float, Date, DateTime, Index, Boolean, Text
from sqlalchemy.orm import Session
from datetime import datetime
from app.core.database import Base


class PriceUnified(Base):
    """Bảng multi-source cho giá commodity. Lưu theo (date, commodity, grade, basis, source)."""
    __tablename__ = "price_unified"

    id = Column(Integer, primary_key=True, index=True)

    # Thời gian
    assess_date = Column(Date, nullable=False, index=True)

    # Phân loại sản phẩm
    commodity = Column(String(20), nullable=False, index=True)        # 'pp_raffia', 'pp_injection', 'pe', 'pvc'
    grade = Column(String(80), nullable=True)                           # 'homopolymer', 'bopp_film', 'ipp_film'...

    # Điều kiện giá
    basis = Column(String(80), nullable=False, index=True)             # 'CFR FE Asia', 'CFR China Main Ports', 'FOB China', 'FOB Middle East'...
    origin = Column(String(40), nullable=True)                          # 'All Origins', 'ASEAN', 'China'...

    # Giá trị
    price_low = Column(Float, nullable=True)
    price_high = Column(Float, nullable=True)
    price_mid = Column(Float, nullable=True)                            # (low + high) / 2 nếu cả hai
    currency = Column(String(10), nullable=False, default="USD")
    unit = Column(String(20), nullable=False, default="USD/tonne")

    # Nguồn (provenance)
    source = Column(String(20), nullable=False, index=True)             # 'internal' | 'icis' | 'platt' | 'rss' | 'manual'
    source_doc_id = Column(Integer, nullable=True)                      # FK tới documents / icis_price_reports / platt_price_reports
    source_url = Column(Text, nullable=True)

    # Độ tin cậy do người ingest set
    confidence = Column(Float, nullable=False, default=1.0)             # 0..1

    # Cờ chất lượng
    is_outlier_flagged = Column(Boolean, nullable=False, default=False)
    notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        # Idempotent ingest: cùng (date, commodity, basis, source, grade, origin) = 1 row duy nhất
        Index(
            "ux_price_unified_dedup",
            "assess_date", "commodity", "basis", "source", "grade", "origin",
            unique=True,
        ),
        # Truy vấn hot path cho forecast / DDP / hot-market
        Index("ix_price_unified_query", "commodity", "basis", "assess_date"),
    )

    def __repr__(self):
        return (
            f"<PriceUnified(date={self.assess_date}, commodity={self.commodity}, "
            f"basis={self.basis}, source={self.source}, mid={self.price_mid})>"
        )


class AlertLog(Base):
    """Log real-time alerts do alert_service ghi. UI poll /api/alerts sẽ truy vấn bảng này."""
    __tablename__ = "alert_log"

    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    alert_type = Column(String(40), nullable=False, index=True)
    # 'price_change_pct' | 'freight_change_pct' | 'inventory_over_stock' |
    # 'inventory_under_stock' | 'event_severity' | 'spread_change'

    severity = Column(String(10), nullable=False)         # 'info' | 'warning' | 'critical'

    target_commodity = Column(String(20), nullable=True)  # 'pp_raffia' ...
    target_country = Column(String(40), nullable=True)    # 'China' ...
    target_basis = Column(String(80), nullable=True)

    current_value = Column(Float, nullable=True)
    threshold_value = Column(Float, nullable=True)
    delta_pct = Column(Float, nullable=True)

    message = Column(Text, nullable=False)
    acknowledged = Column(Boolean, nullable=False, default=False, index=True)
    acknowledged_at = Column(DateTime, nullable=True)

    __table_args__ = (
        Index("ix_alert_log_open", "acknowledged", "created_at"),
    )

    def __repr__(self):
        return f"<AlertLog(id={self.id}, type={self.alert_type}, severity={self.severity}, ack={self.acknowledged})>"


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def upsert_price_unified(db: Session, record: dict) -> PriceUnified:
    """
    Idempotent insert/update theo (assess_date, commodity, basis, source, grade, origin).
    Trả về row đã được persist.

    Ví dụ:
        upsert_price_unified(db, {
            "assess_date": date(2026, 5, 29),
            "commodity": "pp_raffia",
            "grade": "homopolymer",
            "basis": "CFR FE Asia",
            "origin": "All Origins",
            "price_low": 1190, "price_high": 1240,
            "source": "icis",
            "source_doc_id": 12,
            "confidence": 0.85,
        })
    """
    row = (
        db.query(PriceUnified)
        .filter(
            PriceUnified.assess_date == record["assess_date"],
            PriceUnified.commodity == record["commodity"],
            PriceUnified.basis == record["basis"],
            PriceUnified.source == record["source"],
            PriceUnified.grade == record.get("grade"),
            PriceUnified.origin == record.get("origin"),
        )
        .first()
    )
    if row is None:
        row = PriceUnified(**record)
        db.add(row)
    else:
        for key, value in record.items():
            if value is not None and key != "id":
                setattr(row, key, value)
    # Tính price_mid nếu có đủ low/high
    if row.price_low is not None and row.price_high is not None:
        row.price_mid = round((row.price_low + row.price_high) / 2.0, 2)
    db.flush()
    return row


def get_recent_by_commodity_basis(
    db: Session,
    commodity: str,
    basis: str,
    limit: int = 90,
    source: str = None,
) -> list[PriceUnified]:
    """Lấy N dòng gần nhất cho commodity/basis (optional source filter)."""
    q = (
        db.query(PriceUnified)
        .filter(
            PriceUnified.commodity == commodity,
            PriceUnified.basis == basis,
        )
        .order_by(PriceUnified.assess_date.desc())
    )
    if source:
        q = q.filter(PriceUnified.source == source)
    return q.limit(limit).all()
