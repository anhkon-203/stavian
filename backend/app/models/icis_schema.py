from sqlalchemy import Column, Integer, String, Float, Date, DateTime, Text, Index
from datetime import datetime
from sqlalchemy.orm import Session
from app.core.database import Base


class ICISPriceReport(Base):
    """
    Lưu trữ dữ liệu giá PP từ ICIS reports.
    Mỗi record = 1 grade × 1 basis × 1 ngày.
    """
    __tablename__ = "icis_price_reports"

    id = Column(Integer, primary_key=True, index=True)
    report_date = Column(Date, nullable=False, index=True)
    
    # Product identification
    product_category = Column(String(50), nullable=False)  # 'homopolymer', 'copolymer', 'feedstock'
    product_code = Column(String(50), nullable=False)     # e.g., 'PP BOPP Film', 'PP Injection', 'Propylene'
    grade = Column(String(100), nullable=True)             # e.g., 'General Purpose', 'Random Copolymer (10≤MI≤30)'
    
    # Pricing basis
    basis = Column(String(100), nullable=False)            # e.g., 'CFR SE Asia All Origins', 'CFR China Main Ports'
    origin = Column(String(50), nullable=True)             # e.g., 'ASEAN', 'Non-ASEAN', 'All Origins', None
    
    # Price data
    price_low = Column(Float, nullable=True)
    price_high = Column(Float, nullable=True)
    currency = Column(String(10), nullable=False, default='USD')
    unit = Column(String(20), nullable=False, default='USD/tonne')
    
    # Price in other units (calculated)
    price_low_cts_lb = Column(Float, nullable=True)
    price_high_cts_lb = Column(Float, nullable=True)
    
    # Change from previous week
    change = Column(String(20), nullable=True)             # e.g., '-40', 'n/c', '+200'
    change_four_weeks_ago = Column(String(20), nullable=True)
    
    # Metadata
    source = Column(String(50), nullable=False, default='ICIS')
    source_url = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index('ix_icis_report_basis_date', 'report_date', 'basis'),
        Index('ix_icis_report_product_date', 'report_date', 'product_code'),
    )
    
    def __repr__(self):
        return f"<ICISPriceReport(date={self.report_date}, product={self.product_code}, basis={self.basis})>"


def insert_icis_data(db: Session, records: list[dict]) -> int:
    """
    Insert ICIS price records vào database.
    Returns số records đã insert.
    """
    inserted = 0
    for rec in records:
        # Check for existing record with same date, product, basis
        existing = db.query(ICISPriceReport).filter(
            ICISPriceReport.report_date == rec['report_date'],
            ICISPriceReport.product_code == rec['product_code'],
            ICISPriceReport.basis == rec['basis']
        ).first()
        
        if not existing:
            db.add(ICISPriceReport(**rec))
            inserted += 1
        else:
            # Update existing record
            for key, value in rec.items():
                if key not in ('id', 'created_at') and value is not None:
                    setattr(existing, key, value)
            inserted += 1
    
    db.commit()
    return inserted
