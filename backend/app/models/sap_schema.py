"""
sap_schema.py
--------------
Mo hinh du lieu noi bo (SAP + he thong noi bo) dung cho Luong 3 (DDP engine)
va Luong 5 (kien nghi ton kho). Day la mock/stub — khi co API/DB SAP thuc,
chi can them RealSAPConnector (app/services/sap_connector.py) doc tu nguon
thuc, khong sua model nay.
"""
from sqlalchemy import Column, Integer, String, Float, Date, ForeignKey
from app.core.database import Base


class Warehouse(Base):
    __tablename__ = "sap_warehouses"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String, unique=True, nullable=False, index=True)  # "HCM01"
    name = Column(String, nullable=False)                           # "Kho Ho Chi Minh 01"
    country = Column(String, nullable=False)                        # "Vietnam"
    region = Column(String, nullable=False)                         # "Southeast Asia"


class Sku(Base):
    __tablename__ = "sap_skus"

    id = Column(Integer, primary_key=True, index=True)
    sku_code = Column(String, unique=True, nullable=False, index=True)  # "PP-J340-HOMO"
    commodity = Column(String, nullable=False, index=True)              # "pp" | "pe" | "pvc"
    grade_name = Column(String, nullable=False)                         # "PP Homopolymer Injection J340"
    description = Column(String, nullable=True)


class InventoryLot(Base):
    __tablename__ = "sap_inventory_lots"

    id = Column(Integer, primary_key=True, index=True)
    lot_number = Column(String, unique=True, nullable=False, index=True)
    sku_id = Column(Integer, ForeignKey("sap_skus.id"), nullable=False, index=True)
    warehouse_id = Column(Integer, ForeignKey("sap_warehouses.id"), nullable=False, index=True)
    quantity_tons = Column(Float, nullable=False)             # so luong nhap ban dau
    quantity_remaining_tons = Column(Float, nullable=False)   # so luong con lai (giam khi ban)
    fob_cost_usd_per_ton = Column(Float, nullable=False)       # gia von FOB cua lo nay
    fob_cost_vnd_per_ton = Column(Float, nullable=True)        # gia von FOB bang VND
    import_date = Column(Date, nullable=False)
    status = Column(String, nullable=False, default="active")  # "active" | "depleted"


class PPContract(Base):
    __tablename__ = "sap_pp_contracts"

    id = Column(Integer, primary_key=True, index=True)
    contract_number = Column(String, unique=True, nullable=False, index=True)
    sku_id = Column(Integer, ForeignKey("sap_skus.id"), nullable=False, index=True)
    supplier_name = Column(String, nullable=False)
    contract_price_usd_per_ton = Column(Float, nullable=False)
    quantity_tons = Column(Float, nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    status = Column(String, nullable=False, default="active")  # "active" | "expired" | "cancelled"


class SalesOrder(Base):
    __tablename__ = "sap_sales_orders"

    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String, unique=True, nullable=False, index=True)
    sku_id = Column(Integer, ForeignKey("sap_skus.id"), nullable=False, index=True)
    customer_name = Column(String, nullable=False)
    market_country = Column(String, nullable=False, index=True)  # thi truong dich, VD "Philippines"
    sale_price_usd_per_ton = Column(Float, nullable=False)
    quantity_tons = Column(Float, nullable=False)
    order_date = Column(Date, nullable=False)
    status = Column(String, nullable=False, default="confirmed")  # "confirmed" | "delivered" | "cancelled"


class CustomerBid(Base):
    __tablename__ = "sap_customer_bids"

    id = Column(Integer, primary_key=True, index=True)
    sku_id = Column(Integer, ForeignKey("sap_skus.id"), nullable=False, index=True)
    customer_name = Column(String, nullable=False)
    market_country = Column(String, nullable=False, index=True)
    bid_price_usd_per_ton = Column(Float, nullable=False)
    bid_date = Column(Date, nullable=False)
    valid_until = Column(Date, nullable=False)
    status = Column(String, nullable=False, default="open")  # "open" | "won" | "lost" | "expired"


class FinancingCost(Base):
    """Placeholder — cach tinh chi phi tai chinh se duoc business xac nhan sau.
    Field co san de Luong 3 (DDP) cam vao cong thuc khi logic duoc dinh nghia."""
    __tablename__ = "sap_financing_costs"

    id = Column(Integer, primary_key=True, index=True)
    inventory_lot_id = Column(Integer, ForeignKey("sap_inventory_lots.id"), nullable=False, index=True)
    financing_rate_pct = Column(Float, nullable=True)         # % lai vay/nam, de trong cho business
    financing_days = Column(Integer, nullable=True)            # so ngay tai tro von, de trong cho business
    computed_cost_usd_per_ton = Column(Float, nullable=True)  # ket qua tinh (neu co), de trong
    notes = Column(String, nullable=True)
