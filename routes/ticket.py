from flask import Blueprint, abort, flash, make_response, redirect, url_for
from flask_login import current_user, login_required

from models import Booking
from utils.pdf_generator import (
    PdfGenerationUnavailable,
    build_booking_context,
    render_ticket_pdf,
)


ticket_bp = Blueprint("ticket", __name__)


@ticket_bp.route("/ticket/<int:booking_id>/pdf")
@login_required
def ticket_pdf(booking_id: int):
    booking = Booking.query.get_or_404(booking_id)
    if booking.user_id != current_user.id or booking.payment_status != "paid":
        abort(403)

    context = build_booking_context(booking)
    try:
        pdf_bytes = render_ticket_pdf(context)
    except PdfGenerationUnavailable:
        flash(
            "PDF download is unavailable on this machine until WeasyPrint system libraries are installed.",
            "error",
        )
        return redirect(url_for("booking.confirmation", booking_id=booking.id))

    response = make_response(pdf_bytes.getvalue())
    response.headers["Content-Type"] = "application/pdf"
    response.headers["Content-Disposition"] = f'attachment; filename="ticket-{booking.id}.pdf"'
    return response
