from app.core.database import SessionLocal
from app.models.sap_schema import InventoryLot, SalesOrder, CustomerBid
from app.models.freight_schema import FreightRoute, FreightRateSnapshot

db = SessionLocal()
try:
    counts = {
        'Lots': db.query(InventoryLot).count(),
        'Routes': db.query(FreightRoute).count(),
        'Snapshots': db.query(FreightRateSnapshot).count(),
        'SalesOrders': db.query(SalesOrder).count(),
        'Bids': db.query(CustomerBid).count(),
    }
    for k, v in counts.items():
        print(f"{k}: {v}")
finally:
    db.close()
