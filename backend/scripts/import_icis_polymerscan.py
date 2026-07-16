"""
import_icis_polymerscan.py
-------------------------
Parse và import dữ liệu từ ICIS và Polymerscan PDF files.
"""
import sys
import os
import re
from datetime import datetime, date
from pathlib import Path

# Setup paths
SCRIPT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR
DATA_DIR = Path(r"D:\workspace\stavian\data_cuss")

sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

try:
    import pdfplumber
    HAS_PDFPLUMBER = True
except ImportError:
    HAS_PDFPLUMBER = False
    from pdfminer.high_level import extract_text

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models.price_unified import PriceUnified, upsert_price_unified
from app.models import price_unified as pu_module


DB_URL = f"sqlite:///{BACKEND_DIR / 'stavian.db'}"
engine = create_engine(DB_URL)

# Create tables
pu_module.Base.metadata.create_all(bind=engine)

Session = sessionmaker(bind=engine)
db = Session()


def extract_text_from_pdf(pdf_path):
    """Extract text from PDF."""
    if HAS_PDFPLUMBER:
        with pdfplumber.open(str(pdf_path)) as pdf:
            pages = []
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    pages.append(text)
            return "\n".join(pages)
    else:
        return extract_text(str(pdf_path))


def parse_icis_pp(text, report_date):
    """
    Parse ICIS PP report to extract price data.
    """
    records = []
    
    # Look for PP Raffia CFR FE Asia or CFR SE Asia prices
    # Pattern: "PP Raffia" or "Polypropylene" + CFR + price
    lines = text.split("\n")
    
    for i, line in enumerate(lines):
        line = line.strip()
        if not line:
            continue
            
        # Look for PP Raffia lines with prices
        if "PP" in line.upper() and ("RAFFIA" in line.upper() or "FLAT YARN" in line.upper()):
            # Try to extract prices
            # Format: "PP Raffia CFR FE Asia 1190 1230 -20"
            match = re.search(r'PP\s+Raffia.*?CFR\s+[A-Za-z\s]+(\d{3,5})\s+(\d{3,5})', line, re.IGNORECASE)
            if match:
                low = int(match.group(1))
                high = int(match.group(2))
                
                # Determine basis
                if "FE Asia" in line:
                    basis = "CFR FE Asia"
                elif "SE Asia" in line:
                    basis = "CFR SE Asia"
                else:
                    basis = "CFR Asia"
                
                records.append({
                    "assess_date": report_date,
                    "commodity": "pp_raffia",
                    "grade": "homopolymer",
                    "basis": basis,
                    "origin": "All Origins",
                    "price_low": low,
                    "price_high": high,
                    "currency": "USD",
                    "unit": "USD/tonne",
                    "source": "icis",
                    "confidence": 0.85,
                    "is_outlier_flagged": False,
                    "notes": "ICIS PP Asia Pacific report",
                })
                print(f"  ICIS PP Raffia {basis}: ${low}-${high}")
    
    return records


def parse_polymerscan(text, report_date):
    """
    Parse Polymerscan report to extract price data.
    """
    records = []
    
    # Look for Asian Polymer Spot Price Assessments section
    lines = text.split("\n")
    in_asia_section = False
    in_americas_section = False
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        # Detect section headers
        if "Asian Polymer Spot Price" in line or "Asian Polymer" in line:
            in_asia_section = True
            in_americas_section = False
            continue
        elif "Americas Polymer Spot" in line or "Americas Polymer" in line:
            in_asia_section = False
            in_americas_section = True
            continue
        elif "European" in line or "Africa" in line:
            in_asia_section = False
            in_americas_section = False
            continue
            
        if not (in_asia_section or in_americas_section):
            continue
            
        # Look for PP Raffia in CFR FE Asia column
        if "PP" in line.upper() and ("RAFFIA" in line.upper() or "HOMO" in line.upper()):
            # Extract prices - format varies
            # Look for CFR FE Asia prices (column after product name)
            # Example: "PP Raffia 1219-1221 1289-1291 1250"
            match = re.search(r'PP\s+Raffia.*?(\d{3,5})[^\d]*(\d{3,5})', line, re.IGNORECASE)
            if match:
                low = int(match.group(1))
                high = int(match.group(2))
                
                if in_asia_section:
                    basis = "CFR FE Asia"
                else:
                    basis = "CFR Americas"
                    
                records.append({
                    "assess_date": report_date,
                    "commodity": "pp_raffia",
                    "grade": "homopolymer",
                    "basis": basis,
                    "origin": "All Origins",
                    "price_low": low,
                    "price_high": high,
                    "currency": "USD",
                    "unit": "USD/tonne",
                    "source": "platt",
                    "confidence": 0.85,
                    "is_outlier_flagged": False,
                    "notes": "Platts Polymerscan spot assessment",
                })
                print(f"  Platts PP Raffia {basis}: ${low}-${high}")
                
        # Also parse other polymers
        for polymer, commodity in [
            ("PVC", "pvc"),
            ("LDPE", "pe_ldpe_gp"),
            ("LLDPE", "pe_lldpe"),
            ("HDPE", "pe_hdpe"),
        ]:
            if polymer in line.upper():
                # Try to extract prices
                match = re.search(rf'{polymer}.*?(\d{{3,5}})[^\d]*(\d{{3,5}})', line, re.IGNORECASE)
                if match:
                    low = int(match.group(1))
                    high = int(match.group(2))
                    
                    if in_asia_section:
                        basis = "CFR FE Asia"
                    else:
                        basis = "CFR Americas"
                        
                    records.append({
                        "assess_date": report_date,
                        "commodity": commodity,
                        "grade": "general",
                        "basis": basis,
                        "origin": "All Origins",
                        "price_low": low,
                        "price_high": high,
                        "currency": "USD",
                        "unit": "USD/tonne",
                        "source": "platt",
                        "confidence": 0.85,
                        "is_outlier_flagged": False,
                        "notes": f"Platts Polymerscan {polymer} spot assessment",
                    })
                    print(f"  Platts {polymer} {basis}: ${low}-${high}")
    
    return records


def save_records(records, db):
    """Save records to price_unified table."""
    saved = 0
    for rec in records:
        try:
            upsert_price_unified(db, rec)
            saved += 1
        except Exception as e:
            print(f"  Error saving record: {e}")
    db.commit()
    return saved


def main():
    # ICIS PDF
    icis_pdf = DATA_DIR / "issue-f-polyp-20260529-pdf 1.pdf"
    icis_date = date(2026, 5, 29)
    
    print("=" * 60)
    print("Parsing ICIS PDF...")
    print(f"File: {icis_pdf}")
    print(f"Date: {icis_date}")
    print("=" * 60)
    
    if icis_pdf.exists():
        text = extract_text_from_pdf(icis_pdf)
        icis_records = parse_icis_pp(text, icis_date)
        print(f"\nFound {len(icis_records)} ICIS records")
        
        if icis_records:
            saved = save_records(icis_records, db)
            print(f"Saved {saved} ICIS records to price_unified")
    else:
        print(f"File not found: {icis_pdf}")
    
    print("\n" + "=" * 60)
    print("Parsing Polymerscan PDF...")
    polymerscan_pdf = DATA_DIR / "Polymerscan (1) 1.pdf"
    polymerscan_date = date(2026, 5, 20)
    print(f"File: {polymerscan_pdf}")
    print(f"Date: {polymerscan_date}")
    print("=" * 60)
    
    if polymerscan_pdf.exists():
        text = extract_text_from_pdf(polymerscan_pdf)
        polymerscan_records = parse_polymerscan(text, polymerscan_date)
        print(f"\nFound {len(polymerscan_records)} Polymerscan records")
        
        if polymerscan_records:
            saved = save_records(polymerscan_records, db)
            print(f"Saved {saved} Polymerscan records to price_unified")
    else:
        print(f"File not found: {polymerscan_pdf}")
    
    # Summary
    total = db.query(PriceUnified).count()
    print(f"\n{'=' * 60}")
    print(f"Total records in price_unified: {total}")
    print("=" * 60)
    
    db.close()


if __name__ == "__main__":
    main()
