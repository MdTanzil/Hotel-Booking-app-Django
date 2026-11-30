"""PDF invoices for room bookings, built with reportlab.

The invoice is a real .pdf download from My Bookings and from the
guest booking detail page — the guest sees their own booking only.
"""

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

GOLD = colors.HexColor("#8d703b")
LIGHT = colors.HexColor("#f3e9d7")


def _discount_label(booking):
    """How the booking's discount is described on the invoice."""
    if not booking.discount_rate:
        return ""
    promo = booking.promo_code
    if promo and booking.discount_rate == promo.discount_rate:
        return f"Promo code {promo.code} ({promo.discount_percent}% off)"
    return "Member rate (10% off)"


def invoice_pdf(booking, site=None):
    """Render the invoice for a room booking as PDF bytes."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"Invoice {booking.reference}",
    )
    styles = getSampleStyleSheet()
    heading = styles["Heading1"]
    heading.textColor = GOLD
    normal = styles["Normal"]
    small = styles["Normal"]
    small.fontSize = 9
    small.leading = 12

    hotel_name = site.hotel_name if site and site.hotel_name else "Deluxe"
    hotel_lines = [hotel_name]
    if site:
        if site.address:
            hotel_lines.append(site.address)
        contact = " · ".join(p for p in (site.phone, site.email) if p)
        if contact:
            hotel_lines.append(contact)

    story = [
        Paragraph("INVOICE", heading),
        Spacer(1, 4 * mm),
        Paragraph("<br/>".join(hotel_lines), normal),
        Spacer(1, 6 * mm),
        Paragraph(f"<b>Invoice no:</b> {booking.reference}", normal),
        Paragraph(f"<b>Issued:</b> {booking.created_at.date()}", normal),
        Paragraph(f"<b>Billed to:</b> {booking.guest_name}", normal),
        Paragraph(f"<b>Email:</b> {booking.contact_email}", normal),
        Spacer(1, 6 * mm),
    ]

    nights = booking.nights
    gross = booking.room.room_price * nights
    rows = [
        [
            Paragraph("<b>Description</b>", normal),
            Paragraph("<b>Amount</b>", normal),
        ],
        [
            Paragraph(
                f"{booking.room.room_name} — {nights} night"
                f"{'s' if nights != 1 else ''} "
                f"({booking.start_date} to {booking.end_date})",
                normal,
            ),
            Paragraph(f"${gross:.2f}", normal),
        ],
    ]
    label = _discount_label(booking)
    if label:
        rows.append(
            [
                Paragraph(label, normal),
                Paragraph(f"-${(gross - booking.stay_total_amount()):.2f}", normal),
            ]
        )
    rows.append(
        [
            Paragraph("<b>Total</b>", normal),
            Paragraph(f"<b>${booking.stay_total_amount():.2f}</b>", normal),
        ]
    )
    table = Table(rows, colWidths=[120 * mm, 40 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
                ("LINEBELOW", (0, 0), (-1, 0), 1, GOLD),
                ("LINEABOVE", (0, -1), (-1, -1), 1, GOLD),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 6 * mm))
    story.append(
        Paragraph(
            f"Payment: {booking.get_payment_status_display()} "
            f"({booking.get_payment_method_display()})",
            normal,
        )
    )
    story.append(Spacer(1, 8 * mm))
    story.append(Paragraph("Thank you for staying with us.", small))
    doc.build(story)
    return buffer.getvalue()
