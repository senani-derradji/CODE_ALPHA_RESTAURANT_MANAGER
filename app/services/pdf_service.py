"""
PDF generation for reservation confirmations.
Uses reportlab (lightweight, no external dependencies).
Falls back to a plain-text placeholder if reportlab is not installed.
"""
from __future__ import annotations

import io
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app import models


class ReservationPDFService:
    @staticmethod
    def generate(
        reservation: "models.Reservation",
        table_number: int,
        guest_name: str,
    ) -> bytes:
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib import colors
            from reportlab.lib.units import cm
            from reportlab.platypus import (
                SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
            )
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.enums import TA_CENTER

            buf = io.BytesIO()
            doc = SimpleDocTemplate(
                buf, pagesize=A4,
                topMargin=2*cm, bottomMargin=2*cm,
                leftMargin=2*cm, rightMargin=2*cm,
            )
            styles = getSampleStyleSheet()
            title_style = ParagraphStyle(
                "Title2", parent=styles["Title"],
                fontSize=22, textColor=colors.HexColor("#1a1a2e"),
                spaceAfter=6,
            )
            sub_style = ParagraphStyle(
                "Sub", parent=styles["Normal"],
                fontSize=11, textColor=colors.grey,
                alignment=TA_CENTER, spaceAfter=20,
            )
            normal = styles["Normal"]

            r = reservation
            date_str = r.reserved_at.strftime("%A, %B %d %Y  |  %H:%M")

            data = [
                ["Field", "Details"],
                ["Reservation ID", f"#{r.id}"],
                ["Guest Name",     guest_name],
                ["Table",          f"#{table_number}"],
                ["Date & Time",    date_str],
                ["Party Size",     f"{r.party_size} guest(s)"],
                ["Status",         r.status.value.upper()],
                ["Notes",          r.notes or "—"],
            ]

            table = Table(data, colWidths=[5*cm, 12*cm])
            table.setStyle(TableStyle([
                ("BACKGROUND",   (0, 0), (-1, 0), colors.HexColor("#1a1a2e")),
                ("TEXTCOLOR",    (0, 0), (-1, 0), colors.white),
                ("FONTNAME",     (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE",     (0, 0), (-1, 0), 12),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f4f4")]),
                ("FONTNAME",     (0, 1), (0, -1), "Helvetica-Bold"),
                ("GRID",         (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("TOPPADDING",   (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING",(0, 0), (-1, -1), 8),
                ("LEFTPADDING",  (0, 0), (-1, -1), 10),
            ]))

            story = [
                Paragraph("🍽️ Restaurant Management", title_style),
                Paragraph("Reservation Confirmation", sub_style),
                Spacer(1, 0.5*cm),
                table,
                Spacer(1, 1*cm),
                Paragraph(
                    f"Generated on {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC",
                    ParagraphStyle("Footer", parent=normal, fontSize=9,
                                   textColor=colors.grey, alignment=TA_CENTER),
                ),
            ]
            doc.build(story)
            return buf.getvalue()

        except ImportError:
            # Fallback: plain text "PDF" (for environments without reportlab)
            lines = [
                "RESERVATION CONFIRMATION",
                "=" * 40,
                f"Reservation ID : #{reservation.id}",
                f"Guest Name     : {guest_name}",
                f"Table          : #{table_number}",
                f"Date & Time    : {reservation.reserved_at.strftime('%Y-%m-%d %H:%M')}",
                f"Party Size     : {reservation.party_size}",
                f"Status         : {reservation.status.value.upper()}",
                f"Notes          : {reservation.notes or '—'}",
                "=" * 40,
                f"Generated: {datetime.utcnow().isoformat()}",
            ]
            return "\n".join(lines).encode()
