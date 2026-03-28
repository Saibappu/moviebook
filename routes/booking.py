from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import requests
from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import select

from models import Booking, Seat, Show, db, utcnow
from utils.pdf_generator import build_booking_context
from utils.razorpay_client import (
    create_razorpay_order,
    verify_payment_signature,
    verify_webhook_signature,
)
from utils.tmdb import ensure_movie_catalog


booking_bp = Blueprint("booking", __name__)


def seat_sort_key(seat_label: str) -> tuple[str, int]:
    return seat_label[0], int(seat_label[1:])


def release_expired_locks(show: Show) -> None:
    changed = False
    for seat in show.seats:
        previous_status = seat.status
        seat.refresh_status()
        changed = changed or previous_status != seat.status
    if changed:
        db.session.commit()


def serialize_seats(show: Show) -> list[dict]:
    release_expired_locks(show)
    payload = []
    for seat in sorted(show.seats, key=lambda item: seat_sort_key(item.seat_number)):
        payload.append(
            {
                "seat_number": seat.seat_number,
                "row_label": seat.row_label,
                "status": seat.status,
                "locked_by_current_user": seat.locked_by == getattr(current_user, "id", None),
                "locked_until": seat.locked_until.isoformat() if seat.locked_until else None,
            }
        )
    return payload


@booking_bp.route("/seats/<int:show_id>")
@login_required
def seats(show_id: int):
    ensure_movie_catalog(minimum_movies=10)
    show = Show.query.get_or_404(show_id)
    release_expired_locks(show)
    if request.args.get("format") == "json":
        return jsonify({"seats": serialize_seats(show)})
    return render_template(
        "booking/seats.html",
        show=show,
        seat_data=serialize_seats(show),
        lock_minutes=current_app.config["SEAT_LOCK_MINUTES"],
        razorpay_key=current_app.config["RAZORPAY_KEY_ID"],
        payments_enabled=bool(current_app.config["RAZORPAY_KEY_ID"] and current_app.config["RAZORPAY_KEY_SECRET"]),
    )


@booking_bp.route("/lock-seats", methods=["POST"])
@login_required
def lock_seats():
    payload = request.get_json(silent=True) or {}
    show_id = payload.get("show_id")
    selected_seats = sorted(set(payload.get("seats", [])))

    if not show_id or not selected_seats:
        return jsonify({"error": "Show and seat selection are required."}), 400

    if not current_app.config["RAZORPAY_KEY_ID"] or not current_app.config["RAZORPAY_KEY_SECRET"]:
        return jsonify({"error": "Razorpay keys are not configured yet."}), 503

    show = Show.query.get_or_404(show_id)
    release_expired_locks(show)

    stmt = select(Seat).where(
        Seat.show_id == show.id,
        Seat.seat_number.in_(selected_seats),
    ).with_for_update()
    seats = db.session.execute(stmt).scalars().all()

    if len(seats) != len(selected_seats):
        return jsonify({"error": "One or more seats are invalid."}), 400

    unavailable = [
        seat.seat_number
        for seat in seats
        if seat.status == "booked" or (seat.status == "locked" and seat.locked_by != current_user.id)
    ]
    if unavailable:
        db.session.rollback()
        return jsonify({"error": f"Seats unavailable: {', '.join(unavailable)}"}), 409

    lock_until = utcnow() + timedelta(minutes=current_app.config["SEAT_LOCK_MINUTES"])
    total_amount = Decimal(str(show.price)) * len(seats)

    for seat in seats:
        seat.status = "locked"
        seat.locked_by = current_user.id
        seat.locked_until = lock_until

    try:
        order = create_razorpay_order(
            amount_paise=int(total_amount * 100),
            receipt=f"show{show.id}-user{current_user.id}-{int(utcnow().timestamp())}",
        )
    except requests.RequestException:
        db.session.rollback()
        return jsonify({"error": "Unable to create payment order right now."}), 502

    booking = Booking(
        user_id=current_user.id,
        show_id=show.id,
        seat_numbers=selected_seats,
        total_amount=total_amount,
        razorpay_order_id=order["id"],
        payment_status="pending",
    )
    db.session.add(booking)
    db.session.commit()

    return jsonify(
        {
            "booking_id": booking.id,
            "order_id": order["id"],
            "amount": order["amount"],
            "currency": order["currency"],
            "key_id": current_app.config["RAZORPAY_KEY_ID"],
            "lock_until": lock_until.isoformat(),
        }
    )


@booking_bp.route("/confirm", methods=["POST"])
@login_required
def confirm():
    payload = request.get_json(silent=True) or {}
    booking_id = payload.get("booking_id")
    order_id = payload.get("razorpay_order_id")
    payment_id = payload.get("razorpay_payment_id")
    signature = payload.get("razorpay_signature")

    if not all([booking_id, order_id, payment_id, signature]):
        return jsonify({"error": "Payment confirmation payload is incomplete."}), 400

    booking = Booking.query.filter_by(id=booking_id, user_id=current_user.id).first_or_404()
    if booking.razorpay_order_id != order_id:
        return jsonify({"error": "Order mismatch."}), 400

    show = Show.query.get_or_404(booking.show_id)
    release_expired_locks(show)

    if not verify_payment_signature(order_id=order_id, payment_id=payment_id, signature=signature):
        booking.payment_status = "failed"
        db.session.commit()
        return jsonify({"error": "Payment signature verification failed."}), 400

    seats = Seat.query.filter(
        Seat.show_id == show.id,
        Seat.seat_number.in_(booking.seat_numbers),
    ).all()
    for seat in seats:
        if seat.status == "booked":
            return jsonify({"error": f"Seat {seat.seat_number} is already booked."}), 409
        if seat.locked_by != current_user.id:
            return jsonify({"error": "Seat lock expired. Please try again."}), 409

    for seat in seats:
        seat.status = "booked"
        seat.locked_by = None
        seat.locked_until = None

    booking.razorpay_payment_id = payment_id
    booking.payment_status = "paid"
    db.session.commit()

    return jsonify({"redirect_url": url_for("booking.confirmation", booking_id=booking.id)})


@booking_bp.route("/webhook/razorpay", methods=["POST"])
def razorpay_webhook():
    signature = request.headers.get("X-Razorpay-Signature", "")
    payload = request.get_data(as_text=True)

    if not verify_webhook_signature(payload=payload, signature=signature):
        return jsonify({"status": "invalid"}), 400

    event = request.get_json(silent=True) or {}
    if event.get("event") == "payment.captured":
        entity = event.get("payload", {}).get("payment", {}).get("entity", {})
        order_id = entity.get("order_id")
        payment_id = entity.get("id")
        booking = Booking.query.filter_by(razorpay_order_id=order_id).first()
        if booking and booking.payment_status != "paid":
            booking.payment_status = "paid"
            booking.razorpay_payment_id = payment_id
            seats = Seat.query.filter(
                Seat.show_id == booking.show_id,
                Seat.seat_number.in_(booking.seat_numbers),
            ).all()
            for seat in seats:
                seat.status = "booked"
                seat.locked_by = None
                seat.locked_until = None
            db.session.commit()

    return jsonify({"status": "ok"})


@booking_bp.route("/confirmation/<int:booking_id>")
@login_required
def confirmation(booking_id: int):
    booking = Booking.query.filter_by(id=booking_id, user_id=current_user.id).first_or_404()
    if booking.payment_status != "paid":
        flash("Payment is not confirmed yet.", "info")
        return redirect(url_for("movies.detail", movie_id=booking.show.movie_id))

    context = build_booking_context(booking)
    return render_template("booking/confirmation.html", booking=booking, ticket=context)
