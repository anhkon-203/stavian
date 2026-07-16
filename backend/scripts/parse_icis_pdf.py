"""
ICIS PDF Parser — Sprint 1 rebuild.

Mục tiêu:
- Parse THẬT file PDF (dùng pdfplumber) thay vì dữ liệu hardcoded.
- Trích các dòng kiểu:
      PP Flat Yarn (Raffia)  CFR FE Asia  1190  1230  -20
- Ghi CẢ HAI:
  - `icis_price_reports` (legacy, backward-compat với code cũ).
  - `price_unified` (multi-source) với source='icis'.
- KHÔNG xóa các record đã nhập (idempotent theo dedup index).

Lưu ý về fallback:
- Một số report ICIS chỉ phát hành scan, không có layer text. Trong trường hợp đó
  script trả về 0 records (KHÔNG tự fake data), và log rõ lý do.

Usage:
    python scripts/parse_icis_pdf.py "path/to/icis_report.pdf"
    python scripts/parse_icis_pdf.py "path/to/icis_report.pdf" --date 2026-05-29
    python scripts/parse_icis_pdf.py "path/to/icis_report.pdf" --skip-unified
"""
from __future__ import annotations

import argparse
import logging
import re
import sys
from datetime import datetime, date
from pathlib import Path
from typing import List, Tuple

# pdfplumber đã được dùng trong app.services.doc_parser — ưu tiên. Fallback pdfminer.
try:
    import pdfplumber
    _EXTRACTOR = "pdfplumber"
except ImportError:
    try:
        from pdfminer.high_level import extract_text as _pdfminer_extract_text
        _EXTRACTOR = "pdfminer"
    except ImportError:
        print("ERROR: Vui lòng cài pdfplumber hoặc pdfminer.six. pip install pdfplumber")
        sys.exit(1)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.database import SessionLocal, engine, Base  # noqa: E402
from app.models.icis_schema import ICISPriceReport  # noqa: E402
from app.models.price_unified import PriceUnified, upsert_price_unified  # noqa: E402


# ----------------------------------------------------------------------
# Text extraction
# ----------------------------------------------------------------------

def extract_text_from_pdf(pdf_path: Path) -> Tuple[str, str]:
    """Trả về (text, extractor_used)."""
    if _EXTRACTOR == "pdfplumber":
        all_text: List[str] = []
        with pdfplumber.open(str(pdf_path)) as pdf:
            for page in pdf.pages:
                txt = page.extract_text() or ""
                if txt:
                    all_text.append(txt)
        return "\n".join(all_text), "pdfplumber"
    # pdfminer fallback
    txt = _pdfminer_extract_text(str(pdf_path))
    return txt, "pdfminer"


def detect_report_date(text: str) -> date:
    """
    Dò ngày phát hành từ text. Pattern phổ biến của ICIS: "29 May 2026".
    Trả về date.today() nếu không tìm thấy.
    """
    match = re.search(r"(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{4})", text)
    if match:
        day, month_str, year = match.groups()
        month_map = {
            "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
            "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
        }
        try:
            return date(int(year), month_map[month_str], int(day))
        except ValueError:
            pass
    return date.today()


def verify_icis_report(text: str) -> bool:
    """Kiểm tra text có phải ICIS Polypropylene không — best-effort keyword check."""
    upper = text[:5000].upper()
    return ("POLYPROPYLENE" in upper or " PP " in upper) and "ICIS" in upper


# ----------------------------------------------------------------------
# Heuristic line parsing
# ----------------------------------------------------------------------

# Map product_code ngắn gọn từ dòng PDF — dùng làm "commodity" trong price_unified.
_PRODUCT_KEYWORD_MAP = {
    "BOPP":          ("pp_raffia",        "homopolymer", "BOPP Film"),
    "IPP":           ("pp_raffia",        "homopolymer", "IPP Film"),
    "INJECTION":     ("pp_raffia",        "homopolymer", "Injection"),
    "FLAT YARN":     ("pp_raffia",        "homopolymer", "Flat Yarn (Raffia)"),
    "RAFFIA":        ("pp_raffia",        "homopolymer", "Flat Yarn (Raffia)"),
    "BLOCK CO-POLY": ("pp_block_copoly",  "copolymer",   "Block Co-Polymer"),
    "RANDOM CO-POLY":("pp_random_copoly", "copolymer",   "Random Co-Polymer"),
    "PROPYLENE":     ("feedstock_propylene", None,        "Propylene"),
}

# Regex thử match các dòng kiểu ICIS price table:
#   PP Flat Yarn (Raffia)   CFR China Main Ports   1180 1240  -20
#   PP BOPP Film   CFR SE Asia All Origins   1240 1365 -40
_LINE_RE = re.compile(
    r"""
    ^\s*
    (?P<product>[A-Za-z][A-Za-z0-9 \-\(\)/&]+?)            # product name
    \s{2,}
    (?P<basis>CFR|FOB)\s+[A-Za-z]+(?:\s+[A-Za-z]+)?        # basis prefix
    \s+
    (?P<rest>.+?)$
    """,
    re.VERBOSE,
)

# Number pattern: low, high, optional change (n/c, +N, -N)
_NUM_PAIR_RE = re.compile(r"^\s*(\d{3,5})\s+(\d{3,5})(?:\s+(-?\d+|n/c|n\.c\.))?\s*$", re.IGNORECASE)


def _classify(product: str) -> Tuple[str, str | None, str | None]:
    """Map raw product string → (commodity, grade, product_category) cho price_unified/legacy."""
    prod_upper = product.upper()
    for kw, (comm, grade, legacy_code) in _PRODUCT_KEYWORD_MAP.items():
        if kw in prod_upper:
            return comm, grade, legacy_code
    return "pp_raffia", "homopolymer", product.strip()


def _parse_basis(basis_raw: str, rest: str) -> Tuple[str, str]:
    """
    Ghép 'CFR' + rest thành basis string chuẩn.
    rest thường: 'China Main Ports', 'SE Asia All Origins', 'Vietnam All Origins'...
    """
    full = f"{basis_raw} {rest.strip()}".strip()
    # Tách ngay tại cụm đầu tiên xuất hiện số
    m = re.match(r"^(.*?)(\d{3,5}.*)$", full)
    if m:
        basis = m.group(1).strip()
        tail = m.group(2).strip()
    else:
        basis = full
        tail = ""
    return basis, tail


def parse_lines(text: str) -> List[dict]:
    """
    Trích các dòng giá từ PDF text bằng heuristic.
    Trả về list of dict: {product, commodity, grade, basis, origin, price_low, price_high, change}.
    """
    parsed: List[dict] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or len(line) < 8:
            continue
        # Bỏ các dòng heading / không phải bảng giá
        if any(skip in line.upper() for skip in ["PRICE", "CHANGE", "LOW HIGH", "WEEK", "ASIAN", "MONDAY"]):
            continue
        if not (line.startswith("CFR") or line.startswith("FOB") or "CFR " in line or "FOB " in line):
            # Không phải price line
            continue

        # Tách phần prefix sản phẩm và phần "CFR ..."
        # Thường: "Product Name" <spaces> "CFR Country..."
        m = re.match(r"^(?P<product>[A-Z][A-Za-z0-9 \-\(\)/&]+?)\s{2,}(?P<rest>CFR|FOB)\b\s*(?P<tail>.+)$", line)
        if not m:
            continue
        product_raw = m.group("product").strip()
        basis_prefix = m.group("rest").strip()
        tail = m.group("tail").strip()

        # Trong tail chứa "<basis continuation> <low> <high> [change]"
        # Tìm cặp low/high trước
        num_match = re.search(r"(\d{3,5})\s+(\d{3,5})(?:\s+(n/c|n\.c\.|-?\d{1,4}))?\s*$", tail, re.IGNORECASE)
        if not num_match:
            continue
        price_low = int(num_match.group(1))
        price_high = int(num_match.group(2))
        change = num_match.group(3)
        # Basis = tail trước cặp số
        basis_full = tail[: num_match.start()].strip()
        basis_clean = f"{basis_prefix} {basis_full}".strip()
        # Loại các basis không có nghĩa
        if len(basis_clean) < 6:
            continue

        # Origin inference (rất best-effort — dựa trên keyword)
        origin = "All Origins"
        for kw in ["Dutiable", "Non-Dutiable", "Non Dutiable", "Main Ports", "All Origins"]:
            if kw in basis_clean:
                origin = "All Origins" if kw == "All Origins" else kw.replace("Non-", "").replace("Non ", "")
                break

        commodity, grade, legacy_code = _classify(product_raw)
        parsed.append({
            "product_category": "homopolymer" if grade == "homopolymer" else ("copolymer" if grade == "copolymer" else "feedstock"),
            "product_code": legacy_code,
            "grade": grade,
            "commodity": commodity,
            "basis": basis_clean,
            "origin": origin,
            "price_low": price_low,
            "price_high": price_high,
            "change": change or "",
            "product_raw": product_raw,
        })

    return parsed


# ----------------------------------------------------------------------
# DB write
# ----------------------------------------------------------------------

def _ensure_schema() -> None:
    from app.models import schema  # noqa: F401 — đăng ký tables
    from app.models import sap_schema  # noqa: F401
    from app.models import freight_schema  # noqa: F401
    from app.models import tariff_schema  # noqa: F401
    from app.models import platt_schema  # noqa: F401
    from app.models import price_unified  # noqa: F401
    Base.metadata.create_all(bind=engine)


def save_to_legacy_icis(db, records: List[dict], report_date: date, source_url: str = None) -> int:
    """Insert/update ICISPriceReport theo dedup (report_date, product_code, basis)."""
    inserted_or_updated = 0
    for rec in records:
        existing = (
            db.query(ICISPriceReport)
            .filter(
                ICISPriceReport.report_date == report_date,
                ICISPriceReport.product_code == rec["product_code"],
                ICISPriceReport.basis == rec["basis"],
            )
            .first()
        )
        payload = {
            "report_date": report_date,
            "product_category": rec["product_category"],
            "product_code": rec["product_code"],
            "grade": rec.get("grade"),
            "basis": rec["basis"],
            "origin": rec.get("origin"),
            "price_low": rec["price_low"],
            "price_high": rec["price_high"],
            "price_low_cts_lb": round(rec["price_low"] / 22.0462, 2) if rec["price_low"] else None,
            "price_high_cts_lb": round(rec["price_high"] / 22.0462, 2) if rec["price_high"] else None,
            "currency": "USD",
            "unit": "USD/tonne",
            "change": rec.get("change", ""),
            "source": "ICIS",
            "source_url": source_url,
        }
        if existing:
            for k, v in payload.items():
                if k not in ("id", "created_at") and v is not None:
                    setattr(existing, k, v)
        else:
            db.add(ICISPriceReport(**payload))
        inserted_or_updated += 1
    db.commit()
    return inserted_or_updated


def save_to_price_unified(db, records: List[dict], report_date: date,
                          source_doc_id: int = None, source_url: str = None) -> int:
    """Mirror ICIS → price_unified (source='icis') theo dedup index."""
    out = 0
    for rec in records:
        if rec["price_low"] is None or rec["price_high"] is None:
            continue
        record = {
            "assess_date": report_date,
            "commodity": rec["commodity"],
            "grade": rec.get("grade") or "homopolymer",
            "basis": rec["basis"],
            "origin": rec.get("origin") or "All Origins",
            "price_low": rec["price_low"],
            "price_high": rec["price_high"],
            "currency": "USD",
            "unit": "USD/tonne",
            "source": "icis",
            "source_doc_id": source_doc_id,
            "source_url": source_url,
            "confidence": 0.85,
            "is_outlier_flagged": False,
            "notes": f"ICIS PDF parse ({rec['product_raw']})",
        }
        upsert_price_unified(db, record)
        out += 1
    db.commit()
    return out


# ----------------------------------------------------------------------
# Public entry
# ----------------------------------------------------------------------

def parse_icis_report(pdf_path: str, report_date: date = None) -> Tuple[List[dict], date, dict]:
    """
    Parse ICIS PDF và trả về (records, detected_date, meta).
    meta = {extractor, verified, raw_text_len}.
    """
    pdf_path = Path(pdf_path)
    text, extractor = extract_text_from_pdf(pdf_path)
    verified = verify_icis_report(text)
    detected_date = detect_report_date(text)
    if report_date is None:
        report_date = detected_date
    records = parse_lines(text)
    return records, report_date, {"extractor": extractor, "verified": verified, "raw_text_len": len(text)}


def main():
    parser = argparse.ArgumentParser(description="Parse ICIS PP PDF report")
    parser.add_argument("pdf_path", help="Path to ICIS PDF file")
    parser.add_argument("--date", help="Report date (YYYY-MM-DD)", default=None)
    parser.add_argument("--skip-legacy", action="store_true", help="Skip legacy ICISPriceReport table")
    parser.add_argument("--skip-unified", action="store_true", help="Skip price_unified table")
    args = parser.parse_args()

    if not Path(args.pdf_path).exists():
        logger.error("PDF không tồn tại: %s", args.pdf_path)
        sys.exit(1)

    report_date = None
    if args.date:
        try:
            report_date = datetime.strptime(args.date, "%Y-%m-%d").date()
        except ValueError:
            logger.error("Invalid --date: %s", args.date)
            sys.exit(1)

    records, report_date, meta = parse_icis_report(args.pdf_path, report_date)
    print(f"\nExtractor: {meta['extractor']}")
    print(f"Report date: {report_date}")
    print(f"Verified ICIS report: {meta['verified']} (text length: {meta['raw_text_len']})")
    print(f"Records parsed: {len(records)}")
    if not records:
        print("\nWARNING: Không trích xuất được bảng giá nào. Có thể PDF là scan hoặc format khác.")
        print("Hãy dùng OCR hoặc kiểm tra pattern parse.")
        sys.exit(2)

    # Print sample
    print("\n=== SAMPLE RECORDS ===")
    for r in records[:5]:
        print(f"  {r['product_code']} | {r['basis']} | {r['price_low']}-{r['price_high']} | change={r['change']}")

    if args.skip_legacy and args.skip_unified:
        return

    _ensure_schema()
    db = SessionLocal()
    try:
        if not args.skip_legacy:
            n_legacy = save_to_legacy_icis(db, records, report_date)
            print(f"\nLegacy icis_price_reports: {n_legacy} rows upserted")
        if not args.skip_unified:
            n_unified = save_to_price_unified(db, records, report_date)
            print(f"price_unified:            {n_unified} rows upserted")
    finally:
        db.close()


if __name__ == "__main__":
    main()
