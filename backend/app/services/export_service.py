"""
ExportService — OOP service for generating Excel and PDF reports from price data.
Provides byte-stream outputs suitable for FastAPI streaming responses.
"""
from __future__ import annotations

import io
import logging
from datetime import date, timedelta
from typing import Literal

logger = logging.getLogger(__name__)


class ExportService:
    """
    Generates downloadable reports (Excel .xlsx and PDF) for price data.
    Designed to be instantiated per-request with a SQLAlchemy session.
    """

    COMMODITY_LABELS = {
        "pp": "PP (Polypropylene)",
        "pe": "PE (Polyethylene)",
        "pvc": "PVC (Polyvinyl Chloride)",
    }

    def __init__(self, db):
        self.db = db

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate_excel(self, commodity: str = "all", days: int = 90) -> bytes:
        """
        Generate an .xlsx workbook with price history.
        Returns raw bytes suitable for StreamingResponse.
        """
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            from openpyxl.utils import get_column_letter
        except ImportError:
            raise RuntimeError("openpyxl is required for Excel export. Run: pip install openpyxl")

        rows = self._fetch_rows(commodity, days)

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Price Data"

        # ---- Styles ----
        header_font = Font(bold=True, color="FFFFFF", size=11)
        header_fill = PatternFill("solid", fgColor="3B5998")
        thin_border = Border(
            left=Side(style="thin"), right=Side(style="thin"),
            top=Side(style="thin"), bottom=Side(style="thin")
        )
        center = Alignment(horizontal="center", vertical="center")

        # ---- Title row ----
        ws.merge_cells("A1:I1")
        title_cell = ws["A1"]
        title_cell.value = f"Stavian Price Intelligence — {self._commodity_label(commodity)} — {days} ngày gần nhất"
        title_cell.font = Font(bold=True, size=14, color="1F2937")
        title_cell.alignment = center
        ws.row_dimensions[1].height = 28

        # ---- Sub-header (generated date) ----
        ws.merge_cells("A2:I2")
        ws["A2"].value = f"Generated: {date.today().strftime('%d/%m/%Y')} | Source: plasticportal.eu, EIA, Drewry"
        ws["A2"].font = Font(italic=True, size=9, color="6B7280")
        ws["A2"].alignment = center

        # ---- Column headers ----
        headers = [
            "Ngày", "PP (USD/tấn)", "PE (USD/tấn)", "PVC (USD/tấn)",
            "Brent (USD/bbl)", "Naphtha (USD/tấn)", "Freight (USD/FEU)",
            "USD/VND", "USD/CNY"
        ]
        col_widths = [14, 15, 15, 15, 15, 16, 16, 12, 12]

        for col_idx, (header, width) in enumerate(zip(headers, col_widths), start=1):
            cell = ws.cell(row=3, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = center
            cell.border = thin_border
            ws.column_dimensions[get_column_letter(col_idx)].width = width
        ws.row_dimensions[3].height = 22

        # ---- Data rows ----
        alt_fill = PatternFill("solid", fgColor="F8FAFF")
        for row_idx, row in enumerate(rows, start=4):
            values = [
                row.date.strftime("%Y-%m-%d") if row.date else "",
                self._fmt(row.price_pp),
                self._fmt(row.price_pe),
                self._fmt(row.price_pvc),
                self._fmt(row.price_brent),
                self._fmt(row.price_naphtha),
                self._fmt(row.freight_index, 0),
                self._fmt(row.usd_vnd, 0),
                self._fmt(row.usd_cny, 4),
            ]
            fill = alt_fill if row_idx % 2 == 0 else None
            for col_idx, val in enumerate(values, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=val)
                cell.border = thin_border
                cell.alignment = Alignment(horizontal="center")
                if fill:
                    cell.fill = fill

        # ---- Freeze header rows ----
        ws.freeze_panes = "A4"

        # ---- Save to bytes ----
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        logger.info(f"[ExportService] Generated Excel: {len(rows)} rows, commodity={commodity}")
        return buf.getvalue()

    def generate_pdf(self, commodity: str = "all", days: int = 90) -> bytes:
        """
        Generate a PDF price report.
        Returns raw bytes suitable for StreamingResponse.
        """
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.units import cm
            from reportlab.lib import colors
            from reportlab.platypus import (
                SimpleDocTemplate, Table, TableStyle, Paragraph,
                Spacer, HRFlowable
            )
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.enums import TA_CENTER, TA_LEFT
        except ImportError:
            raise RuntimeError("reportlab is required for PDF export. Run: pip install reportlab")

        rows = self._fetch_rows(commodity, days)
        buf = io.BytesIO()

        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=2 * cm, rightMargin=2 * cm,
            topMargin=2 * cm, bottomMargin=2 * cm,
        )

        styles = getSampleStyleSheet()
        brand_blue = colors.HexColor("#3B5998")
        light_blue = colors.HexColor("#EBF0FF")

        title_style = ParagraphStyle(
            "Title", parent=styles["Title"],
            fontSize=18, textColor=brand_blue, spaceAfter=4
        )
        subtitle_style = ParagraphStyle(
            "Subtitle", parent=styles["Normal"],
            fontSize=10, textColor=colors.HexColor("#6B7280"), spaceAfter=12
        )
        section_style = ParagraphStyle(
            "Section", parent=styles["Heading2"],
            fontSize=12, textColor=brand_blue, spaceBefore=14, spaceAfter=6
        )
        normal_style = ParagraphStyle(
            "Body", parent=styles["Normal"],
            fontSize=9, leading=14
        )

        story = []

        # ---- Header ----
        story.append(Paragraph("Stavian Market Intelligence", title_style))
        story.append(Paragraph(
            f"Báo cáo giá hạt nhựa — {self._commodity_label(commodity)} — {days} ngày gần nhất",
            subtitle_style
        ))
        story.append(Paragraph(
            f"Ngày tạo: {date.today().strftime('%d/%m/%Y')} | Nguồn: Stavian Database, EIA, Drewry",
            ParagraphStyle("meta", parent=styles["Normal"], fontSize=8, textColor=colors.grey)
        ))
        story.append(HRFlowable(width="100%", thickness=1.5, color=brand_blue, spaceAfter=14))

        # ---- Summary stats ----
        if rows:
            latest = rows[-1]
            first = rows[0]
            story.append(Paragraph("Tóm tắt thị trường", section_style))

            def pct_change(a, b):
                if a and b and b != 0:
                    return f"{(a - b) / b * 100:+.1f}%"
                return "N/A"

            summary_data = [
                ["Chỉ số", "Giá mới nhất", f"Thay đổi ({days}d)", "Đơn vị"],
                ["PP Resin", self._fmt(latest.price_pp), pct_change(latest.price_pp, first.price_pp), "USD/tấn"],
                ["PE Resin", self._fmt(latest.price_pe), pct_change(latest.price_pe, first.price_pe), "USD/tấn"],
                ["PVC Resin", self._fmt(latest.price_pvc), pct_change(latest.price_pvc, first.price_pvc), "USD/tấn"],
                ["Brent Crude", self._fmt(latest.price_brent), pct_change(latest.price_brent, first.price_brent), "USD/bbl"],
                ["Freight Index", self._fmt(latest.freight_index, 0), pct_change(latest.freight_index, first.freight_index), "USD/FEU"],
                ["USD/VND", self._fmt(latest.usd_vnd, 0), pct_change(latest.usd_vnd, first.usd_vnd), "VND"],
            ]

            t = Table(summary_data, colWidths=[4.5 * cm, 3.5 * cm, 3.5 * cm, 3.5 * cm])
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), brand_blue),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_blue]),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWHEIGHT", (0, 0), (-1, -1), 18),
            ]))
            story.append(t)
            story.append(Spacer(1, 14))

        # ---- Data table (last 30 rows) ----
        story.append(Paragraph("Dữ liệu lịch sử (30 ngày gần nhất)", section_style))
        display_rows = rows[-30:] if len(rows) > 30 else rows
        table_data = [["Ngày", "PP", "PE", "PVC", "Brent", "Freight"]]
        for r in reversed(display_rows):
            table_data.append([
                r.date.strftime("%d/%m/%Y") if r.date else "",
                self._fmt(r.price_pp), self._fmt(r.price_pe), self._fmt(r.price_pvc),
                self._fmt(r.price_brent), self._fmt(r.freight_index, 0),
            ])

        col_w = [3.5 * cm, 2.5 * cm, 2.5 * cm, 2.5 * cm, 2.5 * cm, 3 * cm]
        dt = Table(table_data, colWidths=col_w)
        dt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), brand_blue),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_blue]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("ROWHEIGHT", (0, 0), (-1, -1), 16),
        ]))
        story.append(dt)

        # ---- Footer disclaimer ----
        story.append(Spacer(1, 20))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.grey))
        story.append(Paragraph(
            "Tài liệu này được tạo tự động bởi Stavian Price Intelligence. "
            "Dữ liệu tham khảo từ: EIA (Brent), Drewry/Shanghai Shipping Exchange (Freight), "
            "plasticportal.eu (PP/PE/PVC). Không phải khuyến nghị đầu tư.",
            ParagraphStyle("disclaimer", parent=styles["Normal"],
                           fontSize=7, textColor=colors.grey, spaceBefore=6)
        ))

        doc.build(story)
        buf.seek(0)
        logger.info(f"[ExportService] Generated PDF: {len(rows)} rows, commodity={commodity}")
        return buf.getvalue()

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _fetch_rows(self, commodity: str, days: int):
        """Fetch PriceData rows for the given period."""
        from app.repositories.price_repository import PriceRepository
        repo = PriceRepository(self.db)
        return repo.get_historical_range(days)

    @staticmethod
    def _fmt(val, decimals: int = 2) -> str:
        if val is None:
            return "—"
        try:
            return f"{float(val):,.{decimals}f}"
        except (TypeError, ValueError):
            return "—"

    @staticmethod
    def _commodity_label(commodity: str) -> str:
        labels = {
            "pp": "PP (Polypropylene)",
            "pe": "PE (Polyethylene)",
            "pvc": "PVC (Polyvinyl Chloride)",
            "all": "Tất cả mặt hàng",
        }
        return labels.get(commodity.lower(), commodity.upper())
