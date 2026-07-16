from sqlalchemy import Column, Integer, String, Float, Date, DateTime, JSON, Boolean
from datetime import datetime
from app.core.database import Base


class PlattPriceReport(Base):
    """
    Database model for S&P Global Platts Polymerscan price reports.
    
    Stores polymer spot price assessments from PDF reports.
    """
    __tablename__ = "platt_price_reports"

    id = Column(Integer, primary_key=True, index=True)
    report_date = Column(Date, nullable=False, index=True)
    product_code = Column(String, nullable=False, index=True)  # e.g., "PP_Raffia", "LDPE", "HDPE"
    grade = Column(String, nullable=True)  # e.g., "Injection", "Film", "Raffia"
    basis = Column(String, nullable=False)  # e.g., "CFR_FE_Asia", "CFR_SE_Asia", "CFR_Vietnam"
    price_low = Column(Float, nullable=True)
    price_high = Column(Float, nullable=True)
    price_point = Column(Float, nullable=True)  # For single-point assessments
    currency = Column(String, nullable=False, default="USD")  # USD, EUR, etc.
    unit = Column(String, nullable=False, default="$/mt")  # $/mt, cts/lb, etc.
    region = Column(String, nullable=True)  # Asia, Europe, Americas, etc.
    source = Column(String, nullable=False, default="S&P Global Platts Polymerscan")
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Additional metadata
    report_volume = Column(String, nullable=True)  # e.g., "49"
    report_issue = Column(String, nullable=True)  # e.g., "20"
    notes = Column(String, nullable=True)
    raw_data = Column(JSON, nullable=True)  # Store original extracted data for debugging


class FreightRate(Base):
    """
    Store freight rates from Polymerscan reports.
    """
    __tablename__ = "platt_freight_rates"

    id = Column(Integer, primary_key=True, index=True)
    report_date = Column(Date, nullable=False, index=True)
    origin = Column(String, nullable=False)  # e.g., "Middle East"
    destination = Column(String, nullable=False)  # e.g., "East China", "SE Asia"
    min_quantity = Column(String, nullable=False)  # e.g., "25-100mt", ">100mt"
    rate_low = Column(Float, nullable=True)
    rate_high = Column(Float, nullable=True)
    currency = Column(String, nullable=False, default="USD")
    unit = Column(String, nullable=False, default="$/mt")
    source = Column(String, nullable=False, default="S&P Global Platts Polymerscan")
    created_at = Column(DateTime, default=datetime.utcnow)
