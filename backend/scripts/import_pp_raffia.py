"""
import_pp_raffia_book2.py
-------------------------
Import dữ liệu giá PP Raffia CFR FE Asia từ Book2.xlsx (khách hàng cung cấp)
vào bảng price_unified.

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
from app.models.price_unified import PriceUnified, upsert_price_unified

# Database connection - use absolute path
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


def import_book2_data():
    """Import Book2.xlsx data into price_unified table."""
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
    
    # Import each record
    imported = 0
    skipped = 0
    
    for _, row in data_df.iterrows():
        assess_date = row['assess_date']
        price_value = row['price']
        
        if assess_date is None or price_value is None:
            skipped += 1
            continue
        
        try:
            record = {
                "assess_date": assess_date,
                "commodity": "pp_raffia",
                "grade": None,
                "basis": "CFR FE Asia",
                "origin": "All Origins",
                "price_low": float(price_value),
                "price_high": float(price_value),
                "price_mid": float(price_value),
                "currency": "USD",
                "unit": "USD/tonne",
                "source": "internal",
                "source_doc_id": None,
                "confidence": 1.0,  # Customer-provided data = high confidence
                "is_outlier_flagged": False,
                "notes": "Imported from Book2.xlsx (customer export)",
            }
            
            upsert_price_unified(db, record)
            imported += 1
            
            if imported % 100 == 0:
                print(f"  Imported {imported} records...")
                
        except Exception as e:
            print(f"  ERROR importing {assess_date}: {e}")
            skipped += 1
    
    db.commit()
    print(f"\nImport complete!")
    print(f"  Imported: {imported} records")
    print(f"  Skipped: {skipped} records")
    
    # Verify import
    total_in_db = db.query(PriceUnified).filter(
        PriceUnified.source == "internal",
        PriceUnified.commodity == "pp_raffia",
        PriceUnified.basis == "CFR FE Asia"
    ).count()
    print(f"  Total in database: {total_in_db} records")
    
    return imported


if __name__ == "__main__":
    print("=" * 60)
    print("Import PP Raffia CFR FE Asia from Book2.xlsx")
    print("=" * 60)
    
    count = import_book2_data()
    
    print("\n" + "=" * 60)
    if count > 0:
        print("SUCCESS: Data imported successfully!")
    else:
        print("WARNING: No data imported. Check file and database.")
    print("=" * 60)
