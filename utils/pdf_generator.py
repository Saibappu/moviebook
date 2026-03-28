from __future__ import annotations

from io import BytesIO

from flask import render_template


class PdfGenerationUnavailable(RuntimeError):
    """Raised when WeasyPrint or its native libraries are unavailable."""


def build_booking_context(booking):
    return {
        "booking": booking,
        "movie": booking.show.movie,
        "show": booking.show,
        "user": booking.user,
        "seat_text": " ".join(booking.seat_numbers),
    }


def render_ticket_pdf(context) -> BytesIO:
    try:
        from weasyprint import HTML
    except (ImportError, OSError) as exc:
        raise PdfGenerationUnavailable(
            "PDF generation is unavailable because WeasyPrint system libraries are not installed."
        ) from exc

    html = render_template("ticket/ticket_template.html", **context)
    pdf_buffer = BytesIO()
    pdf_buffer.write(HTML(string=html).write_pdf())
    pdf_buffer.seek(0)
    return pdf_buffer
