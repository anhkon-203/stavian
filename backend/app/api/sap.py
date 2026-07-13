from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.sap_connector import MockSAPConnector

router = APIRouter()


@router.get("/warehouses")
def list_warehouses(db: Session = Depends(get_db)):
    return MockSAPConnector(db).get_warehouses()


@router.get("/skus")
def list_skus(
    commodity: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return MockSAPConnector(db).get_skus(commodity=commodity)


@router.get("/inventory")
def list_inventory(
    sku_code: Optional[str] = None,
    warehouse_code: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return MockSAPConnector(db).get_inventory(sku_code=sku_code, warehouse_code=warehouse_code)


@router.get("/contracts")
def list_contracts(
    sku_code: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return MockSAPConnector(db).get_purchase_contracts(sku_code=sku_code)


@router.get("/sales-orders")
def list_sales_orders(
    sku_code: Optional[str] = None,
    market_country: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return MockSAPConnector(db).get_sales_orders(sku_code=sku_code, market_country=market_country)


@router.get("/bids")
def list_bids(
    sku_code: Optional[str] = None,
    market_country: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return MockSAPConnector(db).get_customer_bids(sku_code=sku_code, market_country=market_country)


@router.get("/financing-cost")
def list_financing_cost(
    sku_code: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return MockSAPConnector(db).get_financing_cost(sku_code=sku_code)
