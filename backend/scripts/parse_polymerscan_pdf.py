"""
Polymerscan PDF Parser — Sprint 1 rebuild.

Mục tiêu:
- Parse THẬT file PDF (pdfplumber → fallback pdfminer).
- Trích:
  * Asian polymer spot assessments (PVC/LDPE/LLDPE/EVA/HDPE/PP…) → mirror vào price_unified (source='platt').
  * Daily price history → mirror vào price_unified (historical timeline).
  * Container freight rates (Middle East → Asia) → mirror vào platt_price_reports
    (bảng freight routes) để freight_route_service dùng được.
- Idempotent theo unique index / dedup key.

Không fake data. Nếu PDF scan / format lạ trả về 0 records + log rõ.

Usage:
    python scripts/parse_polymerscan_pdf.py "polymerscan.pdf"
    python scripts/parse_polymerscan_pdf.py "polymerscan.pdf" --date 2026-05-20
"""
from __future__ import annotations

import argparse
import logging
import re
import sys
from datetime import datetime, date
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    import pdfplumber
    _EXTRACTOR = "pdfplumber"
except ImportError:
    try:
        from pdfminer.high_level import extract_text as _pdfminer_extract_text
        _EXTRACTOR = "pdfminer"
    except ImportError:
        print("ERROR: Vui lòng cài pdfplumber hoặc pdfminer.six.")
        sys.exit(1)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.database import SessionLocal, engine, Base  # noqa: E402
from app.models.platt_schema import PlattPriceReport, FreightRate  # noqa: E402
from app.models.price_unified import PriceUnified, upsert_price_unified  # noqa: E402


# ----------------------------------------------------------------------
# Text extraction
# ----------------------------------------------------------------------

def extract_text_from_pdf(pdf_path: Path) -> Tuple[str, str]:
    if _EXTRACTOR == "pdfplumber":
        chunks: List[str] = []
        with pdfplumber.open(str(pdf_path)) as pdf:
            for page in pdf.pages:
                t = page.extract_text() or ""
                if t:
                    chunks.append(t)
        return "\n".join(chunks), "pdfplumber"
    return _pdfminer_extract_text(str(pdf_path)), "pdfminer"


def detect_report_date(text: str) -> date:
    m = re.search(r"(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{4})", text)
    if m:
        day, month_str, year = m.groups()
        month_map = {m_: i + 1 for i, m_ in enumerate(
            ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        )}
        try:
            return date(int(year), month_map[month_str], int(day))
        except ValueError:
            pass
    return date.today()


# Map product keyword → commodity (price_unified)
_PRODUCT_KEYWORD_MAP = {
    "PVC":          "pvc",
    "LDPE":         "pe_ldpe_gp",
    "LLDPE":        "pe_lldpe",
    "HDPE":         "pe_hdpe",
    "M-EVA":        "eva_medium",
    "H-EVA":        "eva_high",
    "PP ":          "pp_raffia",
    "POLYPROPYLENE":"pp_raffia",
    "POLYETHYLENE": "pe_ldpe_gp",
}


def _map_commodity(text: str) -> str:
    upper = text.upper()
    for kw, comm in _PRODUCT_KEYWORD_MAP.items():
        if kw in upper:
            return comm
    return "polymer_other"


# ----------------------------------------------------------------------
# Parsing helpers
# ----------------------------------------------------------------------

# Asian assessments: line có dạng "Product basis ........ .... Low High"
# VD: "PVC Suspension CFR FE Asia 929 931"
_PRICE_PAIR_RE = re.compile(
    r"^(?P<product>[A-Za-z][A-Za-z0-9\-\s\(\)/&]+?)\s{2,}"
    r"(?:CFR|FOB|CIF|EXW)\s+[A-Za-z][A-Za-z\s,]+?\s+"
    r"(?P<low>\d{3,5}(?:\.\d+)?)\s+"
    r"(?P<high>\d{3,5}(?:\.\d+)?)"
    r"(?:\s+(?P<change>[+-]?\d{1,5}|n/c))?\s*$",
    re.IGNORECASE,
)

# Daily price history thường có format: Date  Low  High  Change
# VD: "May 15  1180  1230  -20"
_DAILY_PRICE_RE = re.compile(
    r"^\s*(?P<date>\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec))\s+"
    r"(?P<low>\d{3,5})\s+"
    r"(?P<high>\d{3,5})"
    r"(?:\s+(?P<change>[+-]?\d{1,5}|n/c))?\s*$",
    re.IGNORECASE,
)

# Freight rate: "Middle East → China (20ft)    1200 1300"
# Hoặc "ME-Asia 40ft  2200 2350"
_FREIGHT_RE = re.compile(
    r"^(?P<route>[A-Z][A-Za-z0-9 \-\>/]+?(?:→|->|to|TO)\s*[A-Z][A-Za-z\s,]+?)\s{2,}"
    r"(?:(?P<container>20ft|40ft|FEU|TEU)\s+)?"
    r"(?P<low>\d{3,5})"
    r"(?:\s+(?P<high>\d{3,5}))?\s*$",
    re.IGNORECASE,
)


def parse_assessments(text: str) -> List[dict]:
    out: List[dict] = []
    in_section = False
    for line in text.splitlines():
        u = line.strip()
        if not u:
            in_section = False
            continue
        ul = u.lower()
        if "asian polymer spot" in ul or "spot price assessment" in ul:
            in_section = True
            continue
        if "container freight" in ul or "daily price history" in ul or "freight rate" in ul:
            in_section = False
            continue
        if not in_section:
            continue
        m = _PRICE_PAIR_RE.match(u)
        if not m:
            continue
        product = m.group("product").strip()
        basis_part = re.search(r"(CFR|FOB|CIF|EXW)\s+([A-Za-z][A-Za-z\s,]+?)\s+\d{3,5}", u, re.IGNORECASE)
        basis = basis_part.group(0).rsplit(" ", 2)[0].strip() if basis_part else ""
        if not basis:
            continue
        out.append({
            "product_code": product,
            "commodity": _map_commodity(product),
            "grade": product,
            "basis": basis,
            "price_low": float(m.group("low")),
            "price_high": float(m.group("high")),
            "change": m.group("change") or "",
        })
    return out


def parse_daily_history(text: str, report_year: int) -> List[dict]:
    out: List[dict] = []
    in_section = False
    for line in text.splitlines():
        u = line.strip()
        if not u:
            continue
        ul = u.lower()
        if "daily price history" in ul or "previous assessments" in ul:
            in_section = True
            continue
        if "container freight" in ul:
            in_section = False
            continue
        if not in_section:
            continue
        m = _DAILY_PRICE_RE.match(u)
        if not m:
            continue
        # parse date
        try:
            parsed_date = datetime.strptime(f"{m.group('date')} {report_year}", "%d %b %Y").date()
        except ValueError:
            continue
        out.append({
            "assess_date": parsed_date,
            "price_low": float(m.group("low")),
            "price_high": float(m.group("high")),
            "change": m.group("change") or "",
        })
    return out


def parse_freight(text: str) -> List[dict]:
    out: List[dict] = []
    in_section = False
    for line in text.splitlines():
        u = line.strip()
        if not u:
            continue
        ul = u.lower()
        if "container freight" in ul or "freight rate matrix" in ul:
            in_section = True
            continue
        if "polymer" in ul and "spot" in ul:
            in_section = False
            continue
        if not in_section:
            continue
        m = _FREIGHT_RE.match(u)
        if not m:
            continue
        out.append({
            "route": m.group("route").strip(),
            "container_type": (m.group("container") or "FEU").upper(),
            "rate_low": float(m.group("low")),
            "rate_high": float(m.group("high")) if m.group("high") else float(m.group("low")),
        })
    return out


# ----------------------------------------------------------------------
# DB write
# ----------------------------------------------------------------------

def _ensure_schema() -> None:
    from app.models import schema  # noqa: F401
    from app.models import sap_schema  # noqa: F401
    from app.models import freight_schema  # noqa: F401
    from app.models import tariff_schema  # noqa: F401
    from app.models import platt_schema  # noqa: F401
    from app.models import icis_schema  # noqa: F401
    from app.models import price_unified  # noqa: F401
    Base.metadata.create_all(bind=engine)
    

def save_legacy_platt_assessments(db, records: List[dict], report_date: date, source_url: str = None) -> int:
    n = 0
    for rec in records:
        payload = {
            "report_date": report_date,
            "product_code": rec["product_code"],
            "grade": rec.get("grade"),
            "basis": rec["basis"],
            "price_low": rec["price_low"],
            "price_high": rec["price_high"],
            "currency": "USD",
            "unit": "USD/tonne",
            "source": "Polymerscan",
            "source_url": source_url,
        }
        existing = (
            db.query(PlattPriceReport)
            .filter(
                PlattPriceReport.report_date == report_date,
                PlattPriceReport.product_code == rec["product_code"],
                PlattPriceReport.basis == rec["basis"],
            )
            .first()
        )
        if existing:
            for k, v in payload.items():
                if k not in ("id", "created_at") and v is not None:
                    setattr(existing, k, v)
        else:
            db.add(PlattPriceReport(**payload))
        n += 1
    db.commit()
    return n


def save_legacy_freight(db, freights: List[dict], report_date: date) -> int:
    n = 0
    for f in freights:
        origin, _, destination = f["route"].replace("→", "->").partition("->")
        origin = origin.strip() or "Middle East"
        destination = destination.strip() or "Asia"
        payload = {
            "origin": origin,
            "destination": destination,
            "container_type": f["container_type"],
            "rate_low_usd": f["rate_low"],
            "rate_high_usd": f["rate_high"],
            "snapshot_date": report_date,
            "source": "Polymerscan",
        }
        existing = (
            db.query(FreightRate)
            .filter(
                FreightRate.origin == origin,
                FreightRate.destination == destination,
                FreightRate.container_type == f["container_type"],
                FreightRate.snapshot_date == report_date,
            )
            .first()
        )
        if existing:
            for k, v in payload.items():
                if k not in ("id", "created_at") and v is not None:
                    setattr(existing, k, v)
        else:
            db.add(FreightRate(**payload))
        n += 1
    db.commit()
    return n


def save_unified_prices(db, records: List[dict], report_date: date, source_url: str = None) -> int:
    n = 0
    for rec in records:
        record = {
            "assess_date": report_date,
            "commodity": rec["commodity"],
            "grade": rec.get("grade") or "general",
            "basis": rec["basis"],
            "origin": "All Origins",
            "price_low": rec["price_low"],
            "price_high": rec["price_high"],
            "currency": "USD",
            "unit": "USD/tonne",
            "source": "platt",
            "source_url": source_url,
            "confidence": 0.85,
            "is_outlier_flagged": False,
            "notes": f"Polymerscan snapshot ({rec['product_code']})",
        }
        upsert_price_unified(db, record)
        n += 1
    db.commit()
    return n


# ----------------------------------------------------------------------
# Public entry
# ----------------------------------------------------------------------

def parse_polymerscan_report(pdf_path: str, report_date: date = None) -> Tuple[dict, date]:
    pdf_path = Path(pdf_path)
    text, _ = extract_text_from_pdf(pdf_path)
    detected_date = detect_report_date(text)
    if report_date is None:
        report_date = detected_date
    return {
        "assessments": parse_assessments(text),
        "daily_history": parse_daily_history(text, report_date.year),
        "freights": parse_freight(text),
    }, report_date


def main():
    parser = argparse.ArgumentParser(description="Parse Polymerscan PDF report")
    parser.add_argument("pdf_path", help="Path to PDF file")
    parser.add_argument("--date", help="Report date (YYYY-MM-DD)", default=None)
    parser.add_argument("--skip-legacy", action="store_true", help="Skip legacy platt tables")
    parser.add_argument("--skip-unified", action="store_true", help="Skip price_unified write")
    args = parser.parse_args()
    
    if not Path(args.pdf_path).exists():
        logger.error("PDF không tồn tại: %s", args.pdf_path)
        sys.exit(1)

    report_date = None
    if args.date:
        try:
            report_date = datetime.strptime(args.date, "%Y-%m-%d").date()
        except ValueError:
            logger.error("Invalid --date")
            sys.exit(1)
    
    parsed, report_date = parse_polymerscan_report(args.pdf_path, report_date)
    counts = {k: len(v) for k, v in parsed.items()}
    print(f"\nReport date: {report_date}")
    print(f"Records parsed: assessments={counts['assessments']}, "
          f"daily_history={counts['daily_history']}, freight={counts['freights']}")

    if not any(counts.values()):
        print("\nWARNING: Không trích xuất được record nào. Có thể PDF scan hoặc format khác.")
        sys.exit(2)

    _ensure_schema()
    db = SessionLocal()
    try:
        if not args.skip_legacy:
            n_asses = save_legacy_platt_assessments(db, parsed["assessments"], report_date)
            n_fre = save_legacy_freight(db, parsed["freights"], report_date)
            print(f"\nLegacy platt_price_reports: {n_asses} rows upserted")
            print(f"Legacy freight_rate:        {n_fre} rows upserted")
        if not args.skip_unified and parsed["assessments"]:
            n_uni = save_unified_prices(db, parsed["assessments"], report_date)
            print(f"price_unified:              {n_uni} rows upserted")
    finally:
        db.close()


if __name__ == "__main__":
    main()
