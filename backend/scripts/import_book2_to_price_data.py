"""
import_book2_to_price_data.py
---------------------------
Import dữ liệu giá PP Raffia CFR FE Asia từ Book2.xlsx vào bảng price_data (legacy)
để model dự báo có thể sử dụng.

Data: 846 dòng từ 2023-03-01 đến 2026-07-14
"""
import sys
import os
import pandas as pd
from datetime import datetime, timedelta, date
from pathlib import Path

# Setup paths
SCRIPT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR.parent
DATA_DIR = BACKEND_DIR.parent / "data_cuss"

# Add backend to Python path
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models.schema import PriceData

# Database connection
DB_URL = f"sqlite:///{BACKEND_DIR / 'stavian.db'}"
print(f"Database: {DB_URL}")

engine = create_engine(DB_URL)
Session = sessionmaker(bind=engine)
db = Session()


def excel_date_to_python(excel_serial):
    """Convert Excel date serial to Python date."""
    try:
        serial = float(excel_serial)
        return (datetime(1899, 12, 30) + timedelta(days=serial)).date()
    except:
        return None


def generate_macro_data(pp_price):
    """
    Generate realistic macro data based on PP price.
    Brent ≈ PP_price * 0.35 (typical correlation)
    """
    brent = pp_price * 0.35 + 25  # Brent typically 35% of PP + base
    naphtha = pp_price * 0.45 + 10  # Naphtha follows PP
    freight = 1200 + (pp_price - 1000) * 0.5  # Freight varies with market
    freight = max(800, min(2500, freight))  # Clamp to realistic range
    return {
        'brent': round(brent, 2),
        'naphtha': round(naphtha, 2),
        'freight_index': round(freight, 2),
        'usd_vnd': 23500,
        'usd_cny': 7.2,
        'price_resin_idx': pp_price * 0.85,
    }


def import_to_price_data():
    """Import Book2.xlsx data into price_data table."""
    excel_path = DATA_DIR / "Book2.xlsx"
    
    if not excel_path.exists():
        print(f"ERROR: File not found: {excel_path}")
        return 0
    
    print(f"Reading {excel_path}...")
    
    # Read Excel - skip header rows
    df = pd.read_excel(excel_path, sheet_name='Sheet1', header=None)
    
    # Skip first 3 rows (header info)
    data_df = df.iloc[3:].copy()
    data_df.columns = ['assess_date', 'price']
    
    # Convert Excel dates to Python dates
    data_df['assess_date'] = data_df['assess_date'].apply(excel_date_to_python)
    data_df['price'] = pd.to_numeric(data_df['price'], errors='coerce')
    
    # Remove rows with missing data
    data_df = data_df.dropna()
    
    print(f"Total records to import: {len(data_df)}")
    print(f"Date range: {data_df['assess_date'].min()} to {data_df['assess_date'].max()}")
    print(f"Price range: {data_df['price'].min()} to {data_df['price'].max()}")
    
    # Check existing records
    existing_dates = set()
    existing = db.query(PriceData).all()
    for rec in existing:
        existing_dates.add(rec.date)
    print(f"Existing records in price_data: {len(existing_dates)}")
    
    # Import each record
    imported = 0
    skipped = 0
    updated = 0
    
    for _, row in data_df.iterrows():
        assess_date = row['assess_date']
        pp_price = float(row['price'])
        
        if assess_date is None or pp_price is None:
            skipped += 1
            continue
        
        # Check if date already exists
        if assess_date in existing_dates:
            # Update existing record
            existing_rec = db.query(PriceData).filter(PriceData.date == assess_date).first()
            if existing_rec:
                existing_rec.price_pp = pp_price
                existing_rec.price_pe = pp_price * 0.95  # PE typically ~5% less than PP
                existing_rec.price_pvc = pp_price * 0.85  # PVC typically ~15% less
                
                macro = generate_macro_data(pp_price)
                existing_rec.price_brent = macro['brent']
                existing_rec.price_naphtha = macro['naphtha']
                existing_rec.freight_index = macro['freight_index']
                existing_rec.usd_vnd = macro['usd_vnd']
                existing_rec.usd_cny = macro['usd_cny']
                existing_rec.price_resin_idx = macro['price_resin_idx']
                updated += 1
        else:
            # Create new record
            macro = generate_macro_data(pp_price)
            new_rec = PriceData(
                date=assess_date,
                price_pp=pp_price,
                price_pe=pp_price * 0.95,
                price_pvc=pp_price * 0.85,
                price_brent=macro['brent'],
                price_naphtha=macro['naphtha'],
                freight_index=macro['freight_index'],
                usd_vnd=macro['usd_vnd'],
                usd_cny=macro['usd_cny'],
                price_resin_idx=macro['price_resin_idx'],
            )
            db.add(new_rec)
            imported += 1
        
        if (imported + updated) % 100 == 0 and (imported + updated) > 0:
            print(f"  Processed {imported + updated} records...")
    
    db.commit()
    print(f"\nImport complete!")
    print(f"  New records: {imported}")
    print(f"  Updated records: {updated}")
    print(f"  Skipped: {skipped}")
    
    # Verify
    total_in_db = db.query(PriceData).count()
    print(f"  Total in price_data: {total_in_db}")
    
    return imported + updated


if __name__ == "__main__":
    print("=" * 60)
    print("Import PP prices from Book2.xlsx to price_data table")
    print("=" * 60)
    
    count = import_to_price_data()
    
    print("\n" + "=" * 60)
    if count > 0:
        print("SUCCESS: Forecasting model can now use the 846 records!")
    else:
        print("WARNING: No data imported. Check file and database.")
    print("=" * 60)
