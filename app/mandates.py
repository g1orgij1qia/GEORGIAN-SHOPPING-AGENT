from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from typing import Any


def canonical_json(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def hash_payload(payload: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(payload)).hexdigest()


def sign_payload(payload: dict[str, Any], secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), canonical_json(payload), hashlib.sha256).hexdigest()


def verify_signature(payload: dict[str, Any], signature: str, secret: str) -> bool:
    expected = sign_payload(payload, secret)
    return hmac.compare_digest(expected, signature)


def create_checkout_mandate(checkout: dict[str, Any], secret: str) -> dict[str, Any]:
    payload = {
        "type": "ge.shopping.checkout-mandate.demo.v1",
        "checkout_id": checkout["checkout_id"],
        "checkout_hash": checkout["cart_hash"],
        "currency": "GEL",
        "total": checkout["total_gel"],
        "items": checkout["items"],
        "merchant_ids": sorted({item["store_id"] for item in checkout["items"]}),
        "constraints": {
            "max_total_gel": checkout["policy"]["max_cart_total"],
            "allowed_categories": checkout["policy"]["allowed_categories"],
            "max_item_quantity": checkout["policy"]["max_item_quantity"],
            "human_approval_required": True,
            "expires_at": checkout["expires_at"],
        },
        "created_at": int(time.time()),
        "nonce": secrets.token_urlsafe(16),
    }
    return {"payload": payload, "signature": sign_payload(payload, secret)}


def create_payment_mandate(checkout: dict[str, Any], secret: str, provider_name: str = "mock_sandbox") -> dict[str, Any]:
    payload = {
        "type": "ge.shopping.payment-mandate.demo.v1",
        "checkout_hash": checkout["cart_hash"],
        "checkout_id": checkout["checkout_id"],
        "currency": "GEL",
        "amount": checkout["total_gel"],
        "payment_provider": provider_name,
        "single_use": True,
        "human_approved": True,
        "created_at": int(time.time()),
    }
    return {"payload": payload, "signature": sign_payload(payload, secret)}
