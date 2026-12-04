from __future__ import annotations

import os
import secrets
from typing import Any
from urllib.parse import urlparse

import httpx


class PaymentConfigurationError(RuntimeError):
    pass


class MockSandboxProvider:
    """No bank connection, no card data, no real money. Safe default for demos."""
    name = "mock_sandbox"

    async def create_payment(self, amount_gel: float, order_id: str, description: str) -> dict[str, Any]:
        return {
            "provider": self.name,
            "payment_id": "sandbox_" + secrets.token_urlsafe(12),
            "status": "SIMULATED_SUCCESS",
            "amount_gel": round(amount_gel, 2),
            "checkout_url": None,
            "message": "ეს არის სატესტო ტრანზაქციის სიმულაცია. რეალური თანხა არ ჩამოჭრილა.",
        }


class TBCCheckoutSandboxProvider:
    """TBC E-Commerce adapter. Disabled unless a bank-issued TEST base URL and test credentials are configured."""
    name = "tbc_checkout_sandbox"

    def __init__(self, base_url: str, api_key: str, client_id: str, client_secret: str, return_url: str):
        parsed = urlparse(base_url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or not host:
            raise PaymentConfigurationError("TBC sandbox URL უნდა იყოს HTTPS")
        host_labels = host.split(".")
        is_test_label = any(label.startswith("test") or label.startswith("sandbox") for label in host_labels[:-2])
        if not host.endswith(".tbcbank.ge") or not is_test_label:
            raise PaymentConfigurationError(
                "უსაფრთხოების მიზნით, TBC E-Commerce ადაპტერი იღებს მხოლოდ ბანკის მიერ დადასტურებულ test/sandbox subdomain-ს tbcbank.ge დომენში. Production/სხვა host აკრძალულია."
            )
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.client_id = client_id
        self.client_secret = client_secret
        return_parsed = urlparse(return_url)
        if return_parsed.scheme != "https" or not return_parsed.hostname or return_parsed.hostname.endswith(".example") or return_parsed.hostname == "example.invalid":
            raise PaymentConfigurationError("TBC_RETURN_URL უნდა იყოს რეალური, რეგისტრირებული HTTPS callback/return მისამართი")
        self.return_url = return_url

    async def create_payment(self, amount_gel: float, order_id: str, description: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=15.0) as client:
            token_response = await client.post(
                f"{self.base_url}/v1/tpay/access-token",
                headers={"apikey": self.api_key},
                data={"client_id": self.client_id, "client_secret": self.client_secret},
            )
            token_response.raise_for_status()
            token_data = token_response.json()
            token = token_data.get("access_token") or token_data.get("accessToken")
            if not token:
                raise PaymentConfigurationError("TBC token response-ში access token ვერ მოიძებნა")
            payment_response = await client.post(
                f"{self.base_url}/v1/tpay/payments",
                headers={"apikey": self.api_key, "Authorization": f"Bearer {token}"},
                json={
                    "amount": {"currency": "GEL", "total": round(amount_gel, 2)},
                    "returnurl": self.return_url,
                    "expirationMinutes": 12,
                    "language": "KA",
                    "merchantPaymentId": order_id[:30],
                    "description": description[:30],
                    "preAuth": False,
                },
            )
            payment_response.raise_for_status()
            data = payment_response.json()
            approval_url = next((link.get("uri") for link in data.get("links", []) if link.get("rel") == "approval_url"), None)
            return {
                "provider": self.name,
                "payment_id": data.get("payId"),
                "status": data.get("status", "CREATED"),
                "amount_gel": round(amount_gel, 2),
                "checkout_url": approval_url,
                "message": "TBC sandbox checkout შეიქმნა; საბოლოო სტატუსი ბანკის Get Payment endpoint-ით უნდა დადასტურდეს.",
            }


def get_payment_provider():
    mode = os.getenv("PAYMENT_PROVIDER", "mock_sandbox").strip().lower()
    if mode == "mock_sandbox":
        return MockSandboxProvider()
    if mode == "tbc_sandbox":
        required = [os.getenv("TBC_ECOM_BASE_URL"), os.getenv("TBC_API_KEY"), os.getenv("TBC_CLIENT_ID"), os.getenv("TBC_CLIENT_SECRET"), os.getenv("TBC_RETURN_URL")]
        if not all(required):
            raise PaymentConfigurationError("TBC sandbox-ისთვის საჭიროა TBC_ECOM_BASE_URL, TBC_API_KEY, TBC_CLIENT_ID, TBC_CLIENT_SECRET და TBC_RETURN_URL")
        return TBCCheckoutSandboxProvider(*required)
    raise PaymentConfigurationError("უცნობი PAYMENT_PROVIDER. დაშვებულია მხოლოდ mock_sandbox ან tbc_sandbox")
