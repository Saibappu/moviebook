from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import UniqueConstraint
from sqlalchemy.orm import relationship


db = SQLAlchemy()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    bookings = relationship("Booking", back_populates="user", lazy=True)


class Movie(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tmdb_id = db.Column(db.Integer, unique=True, nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False)
    poster_url = db.Column(db.String(500), nullable=True)
    backdrop_url = db.Column(db.String(500), nullable=True)
    description = db.Column(db.Text, nullable=False)
    genre = db.Column(db.String(255), nullable=True)
    language = db.Column(db.String(50), nullable=True)
    duration = db.Column(db.Integer, nullable=True)
    rating = db.Column(db.Float, nullable=True)
    release_date = db.Column(db.Date, nullable=True)

    shows = relationship("Show", back_populates="movie", lazy=True, cascade="all, delete-orphan")


class Show(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    movie_id = db.Column(db.Integer, db.ForeignKey("movie.id"), nullable=False, index=True)
    datetime = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    screen = db.Column(db.String(20), nullable=False)
    total_seats = db.Column(db.Integer, nullable=False, default=120)
    price = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    movie = relationship("Movie", back_populates="shows")
    seats = relationship("Seat", back_populates="show", lazy=True, cascade="all, delete-orphan")
    bookings = relationship("Booking", back_populates="show", lazy=True)


class Seat(db.Model):
    __table_args__ = (UniqueConstraint("show_id", "seat_number", name="uq_show_seat_number"),)

    id = db.Column(db.Integer, primary_key=True)
    show_id = db.Column(db.Integer, db.ForeignKey("show.id"), nullable=False, index=True)
    seat_number = db.Column(db.String(10), nullable=False)
    row_label = db.Column(db.String(2), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="available", index=True)
    locked_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True, index=True)
    locked_until = db.Column(db.DateTime(timezone=True), nullable=True)

    show = relationship("Show", back_populates="seats")
    locker = relationship("User", foreign_keys=[locked_by])

    def is_lock_expired(self) -> bool:
        return bool(self.locked_until and self.locked_until <= utcnow())

    def refresh_status(self) -> None:
        if self.status == "locked" and self.is_lock_expired():
            self.status = "available"
            self.locked_by = None
            self.locked_until = None


class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    show_id = db.Column(db.Integer, db.ForeignKey("show.id"), nullable=False, index=True)
    seat_numbers = db.Column(db.JSON, nullable=False)
    total_amount = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    razorpay_order_id = db.Column(db.String(120), nullable=True, index=True)
    razorpay_payment_id = db.Column(db.String(120), nullable=True, index=True)
    payment_status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="bookings")
    show = relationship("Show", back_populates="bookings")
