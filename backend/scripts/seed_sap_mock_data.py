"""
seed_sap_mock_data.py
-----------------------
Seed du lieu mau cho SAP mock connector (dung cho Luong 3, Luong 5).
Idempotent: kiem tra ton tai truoc khi insert, an toan de chay lai nhieu lan.
"""
import os
import sys
from datetime import date

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal, engine, Base
from app.models import sap_schema  # noqa: F401 - ensures tables registered with Base.metadata
from app.models.sap_schema import (
    Warehouse,
    Sku,
    InventoryLot,
    PPContract,
    SalesOrder,
    CustomerBid,
    FinancingCost,
)

WAREHOUSES = [
    {"code": "HCM01", "name": "Kho Ho Chi Minh 01", "country": "Vietnam", "region": "Southeast Asia"},
    {"code": "HPH01", "name": "Kho Hai Phong 01", "country": "Vietnam", "region": "Southeast Asia"},
]

SKUS = [
    {"sku_code": "PP-J340-HOMO", "commodity": "pp", "grade_name": "PP Homopolymer Injection J340", "description": "Injection molding grade"},
    {"sku_code": "PP-K490-COPO", "commodity": "pp", "grade_name": "PP Copolymer Film K490", "description": "Film grade copolymer"},
    {"sku_code": "PE-2426H-LD", "commodity": "pe", "grade_name": "LDPE Film 2426H", "description": "Film grade LDPE"},
    {"sku_code": "PE-5502-HD", "commodity": "pe", "grade_name": "HDPE Blow Molding 5502", "description": "Blow molding grade HDPE"},
    {"sku_code": "PVC-SG5", "commodity": "pvc", "grade_name": "PVC Suspension SG-5", "description": "General purpose suspension PVC"},
    {"sku_code": "PVC-P440", "commodity": "pvc", "grade_name": "PVC Paste Resin P440", "description": "Paste resin grade PVC"},
]

# lot_number, sku_code, warehouse_code, quantity_tons, fob_cost_usd_per_ton, fob_cost_vnd_per_ton, import_date
INVENTORY_LOTS = [
    ("LOT-PPJ340-01", "PP-J340-HOMO", "HCM01", 500.0, 890.0, 22606000.0, date(2026, 5, 10)),
    ("LOT-PPJ340-02", "PP-J340-HOMO", "HPH01", 300.0, 905.0, 22987000.0, date(2026, 6, 15)),
    ("LOT-PPK490-01", "PP-K490-COPO", "HCM01", 400.0, 950.0, 24130000.0, date(2026, 5, 20)),
    ("LOT-PPK490-02", "PP-K490-COPO", "HPH01", 250.0, 965.0, 24511000.0, date(2026, 6, 25)),
    ("LOT-PE2426-01", "PE-2426H-LD", "HCM01", 350.0, 870.0, 22098000.0, date(2026, 5, 5)),
    ("LOT-PE2426-02", "PE-2426H-LD", "HPH01", 200.0, 885.0, 22479000.0, date(2026, 6, 10)),
    ("LOT-PE5502-01", "PE-5502-HD", "HCM01", 450.0, 860.0, 21844000.0, date(2026, 5, 15)),
    ("LOT-PE5502-02", "PE-5502-HD", "HPH01", 300.0, 875.0, 22225000.0, date(2026, 6, 20)),
    ("LOT-PVCSG5-01", "PVC-SG5", "HCM01", 600.0, 780.0, 19812000.0, date(2026, 5, 1)),
    ("LOT-PVCSG5-02", "PVC-SG5", "HPH01", 400.0, 795.0, 20193000.0, date(2026, 6, 5)),
    ("LOT-PVCP440-01", "PVC-P440", "HCM01", 250.0, 820.0, 20828000.0, date(2026, 5, 25)),
    ("LOT-PVCP440-02", "PVC-P440", "HPH01", 150.0, 835.0, 21209000.0, date(2026, 6, 30)),
]

# contract_number, sku_code, supplier_name, contract_price_usd_per_ton, quantity_tons, start_date, end_date
PP_CONTRACTS = [
    ("PPC-2026-001", "PP-J340-HOMO", "PetroVietnam Trading", 875.0, 1000.0, date(2026, 1, 1), date(2026, 12, 31)),
    ("PPC-2026-002", "PP-K490-COPO", "Formosa Plastics", 930.0, 800.0, date(2026, 1, 1), date(2026, 12, 31)),
]

# order_number, sku_code, customer_name, market_country, sale_price_usd_per_ton, quantity_tons, order_date
SALES_ORDERS = [
    ("SO-2026-001", "PP-J340-HOMO", "ABC Plastics Manila", "Philippines", 1010.0, 100.0, date(2026, 5, 20)),
    ("SO-2026-002", "PP-J340-HOMO", "Jakarta Polymer Co", "Indonesia", 995.0, 80.0, date(2026, 6, 1)),
    ("SO-2026-003", "PP-K490-COPO", "Bangkok Film Industries", "Thailand", 1050.0, 60.0, date(2026, 6, 10)),
    ("SO-2026-004", "PE-2426H-LD", "Dhaka Packaging Ltd", "Bangladesh", 960.0, 70.0, date(2026, 5, 28)),
    ("SO-2026-005", "PE-5502-HD", "Guangzhou Molding Co", "China", 940.0, 90.0, date(2026, 6, 15)),
    ("SO-2026-006", "PVC-SG5", "Manila Pipe Corp", "Philippines", 860.0, 120.0, date(2026, 6, 5)),
    ("SO-2026-007", "PVC-P440", "Jakarta Leather Co", "Indonesia", 900.0, 50.0, date(2026, 6, 20)),
]

# sku_code, customer_name, market_country, bid_price_usd_per_ton, bid_date, valid_until
CUSTOMER_BIDS = [
    ("PP-J340-HOMO", "Cebu Plastics Inc", "Philippines", 1020.0, date(2026, 7, 1), date(2026, 7, 31)),
    ("PP-K490-COPO", "Surabaya Film Co", "Indonesia", 1040.0, date(2026, 7, 3), date(2026, 7, 31)),
    ("PE-2426H-LD", "Chittagong Packaging", "Bangladesh", 970.0, date(2026, 7, 5), date(2026, 8, 5)),
    ("PE-5502-HD", "Shanghai Auto Parts", "China", 950.0, date(2026, 7, 2), date(2026, 8, 1)),
    ("PVC-SG5", "Hanoi Pipe Export", "Philippines", 870.0, date(2026, 7, 8), date(2026, 8, 8)),
    ("PVC-P440", "Bangkok Leather Supply", "Thailand", 910.0, date(2026, 7, 6), date(2026, 8, 6)),
]


def seed_warehouses(db):
    inserted = 0
    for w in WAREHOUSES:
        if db.query(Warehouse).filter(Warehouse.code == w["code"]).first():
            continue
        db.add(Warehouse(**w))
        inserted += 1
    db.commit()
    return inserted


def seed_skus(db):
    inserted = 0
    for s in SKUS:
        if db.query(Sku).filter(Sku.sku_code == s["sku_code"]).first():
            continue
        db.add(Sku(**s))
        inserted += 1
    db.commit()
    return inserted


def _sku_map(db):
    return {s.sku_code: s.id for s in db.query(Sku).all()}


def _warehouse_map(db):
    return {w.code: w.id for w in db.query(Warehouse).all()}


def seed_inventory_lots(db):
    skus = _sku_map(db)
    warehouses = _warehouse_map(db)
    inserted = 0
    for lot_number, sku_code, wh_code, qty, fob_usd, fob_vnd, import_date in INVENTORY_LOTS:
        if db.query(InventoryLot).filter(InventoryLot.lot_number == lot_number).first():
            continue
        db.add(InventoryLot(
            lot_number=lot_number,
            sku_id=skus[sku_code],
            warehouse_id=warehouses[wh_code],
            quantity_tons=qty,
            quantity_remaining_tons=qty,
            fob_cost_usd_per_ton=fob_usd,
            fob_cost_vnd_per_ton=fob_vnd,
            import_date=import_date,
            status="active",
        ))
        inserted += 1
    db.commit()
    return inserted


def seed_pp_contracts(db):
    skus = _sku_map(db)
    inserted = 0
    for contract_number, sku_code, supplier, price, qty, start, end in PP_CONTRACTS:
        if db.query(PPContract).filter(PPContract.contract_number == contract_number).first():
            continue
        db.add(PPContract(
            contract_number=contract_number,
            sku_id=skus[sku_code],
            supplier_name=supplier,
            contract_price_usd_per_ton=price,
            quantity_tons=qty,
            start_date=start,
            end_date=end,
            status="active",
        ))
        inserted += 1
    db.commit()
    return inserted


def seed_sales_orders(db):
    skus = _sku_map(db)
    inserted = 0
    for order_number, sku_code, customer, market, price, qty, order_date in SALES_ORDERS:
        if db.query(SalesOrder).filter(SalesOrder.order_number == order_number).first():
            continue
        db.add(SalesOrder(
            order_number=order_number,
            sku_id=skus[sku_code],
            customer_name=customer,
            market_country=market,
            sale_price_usd_per_ton=price,
            quantity_tons=qty,
            order_date=order_date,
            status="confirmed",
        ))
        inserted += 1
    db.commit()
    return inserted


def seed_customer_bids(db):
    skus = _sku_map(db)
    inserted = 0
    for sku_code, customer, market, price, bid_date, valid_until in CUSTOMER_BIDS:
        # Khong co bid_number rieng trong schema, nen dung composite key
        # (sku_id, customer_name, bid_date) lam proxy idempotency cho seed data co dinh.
        exists = db.query(CustomerBid).filter(
            CustomerBid.sku_id == skus[sku_code],
            CustomerBid.customer_name == customer,
            CustomerBid.bid_date == bid_date,
        ).first()
        if exists:
            continue
        db.add(CustomerBid(
            sku_id=skus[sku_code],
            customer_name=customer,
            market_country=market,
            bid_price_usd_per_ton=price,
            bid_date=bid_date,
            valid_until=valid_until,
            status="open",
        ))
        inserted += 1
    db.commit()
    return inserted


def seed_financing_costs(db):
    # Gia dinh 1:1 giua InventoryLot va FinancingCost (dung nhu thiet ke o sap_schema.py).
    inserted = 0
    for lot in db.query(InventoryLot).all():
        if db.query(FinancingCost).filter(FinancingCost.inventory_lot_id == lot.id).first():
            continue
        db.add(FinancingCost(
            inventory_lot_id=lot.id,
            financing_rate_pct=None,
            financing_days=None,
            computed_cost_usd_per_ton=None,
            notes="Cho business xac nhan cong thuc tinh chi phi tai chinh",
        ))
        inserted += 1
    db.commit()
    return inserted


def seed_sap_mock_data():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        counts = {
            "warehouses": seed_warehouses(db),
            "skus": seed_skus(db),
            "inventory_lots": seed_inventory_lots(db),
            "pp_contracts": seed_pp_contracts(db),
            "sales_orders": seed_sales_orders(db),
            "customer_bids": seed_customer_bids(db),
            "financing_costs": seed_financing_costs(db),
        }
        print(f"SAP mock seeding completed: {counts}")
        return counts
    except Exception as e:
        db.rollback()
        print(f"Failed to seed SAP mock data: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_sap_mock_data()
