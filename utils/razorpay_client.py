from __future__ import annotations

import hashlib
import hmac

import requests
from flask import current_app


def create_razorpay_order(amount_paise: int, receipt: str) -> dict:
    response = requests.post(
        f"{current_app.config['RAZORPAY_API_BASE']}/orders",
        auth=(current_app.config["RAZORPAY_KEY_ID"], current_app.config["RAZORPAY_KEY_SECRET"]),
        json={"amount": amount_paise, "currency": "INR", "receipt": receipt, "payment_capture": 1},
        timeout=20,
    )
    response.raise_for_status()
    return response.json()


def verify_payment_signature(order_id: str, payment_id: str, signature: str) -> bool:
    payload = f"{order_id}|{payment_id}".encode("utf-8")
    digest = hmac.new(
        current_app.config["RAZORPAY_KEY_SECRET"].encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(digest, signature)


def verify_webhook_signature(payload: str, signature: str) -> bool:
    digest = hmac.new(
        current_app.config["RAZORPAY_KEY_SECRET"].encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(digest, signature)
