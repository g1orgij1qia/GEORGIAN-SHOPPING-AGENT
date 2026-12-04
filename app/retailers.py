from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, ValidationError, field_validator

ROOT_DIR = Path(__file__).resolve().parent.parent
RETAILER_REGISTRY_PATH = ROOT_DIR / "data" / "retailers.json"


class PartnerOffer(BaseModel):
    """Normalized offer contract for approved retailer integrations."""

    retailer_id: str = Field(min_length=2, max_length=80)
    branch_id: str = Field(min_length=1, max_length=120)
    external_product_id: str | None = Field(default=None, max_length=120)
    barcode: str | None = Field(default=None, min_length=8, max_length=14)
    product_name: str = Field(min_length=1, max_length=240)
    brand: str | None = Field(default=None, max_length=120)
    pack_size: str | None = Field(default=None, max_length=80)
    unit_price_gel: float = Field(ge=0, le=100000)
    stock_status: str = Field(pattern=r"^(in_stock|low_stock|out_of_stock|unknown)$")
    updated_at: datetime
    source_kind: str = Field(pattern=r"^(official_api|partner_feed|approved_web|manual_upload|demo)$")
    source_reference: str = Field(min_length=1, max_length=500)

    @field_validator("updated_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("updated_at must include a timezone")
        return value

    @property
    def freshness(self) -> str:
        age_hours = (datetime.now(timezone.utc) - self.updated_at.astimezone(timezone.utc)).total_seconds() / 3600
        if age_hours <= 24:
            return "fresh"
        if age_hours <= 72:
            return "aging"
        return "stale"


def load_retailer_registry(path: Path = RETAILER_REGISTRY_PATH) -> dict[str, Any]:
    """Load the seed directory. Entries are discovery leads, not proof of live integration."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Retailer registry could not be loaded: {path}") from exc
    if not isinstance(raw, dict) or not isinstance(raw.get("retailers"), list):
        raise RuntimeError("Retailer registry format is invalid")
    return raw


def list_retailers(
    search: str | None = None,
    city: str | None = None,
    category: str | None = None,
    path: Path = RETAILER_REGISTRY_PATH,
) -> list[dict[str, Any]]:
    records = load_retailer_registry(path)["retailers"]
    q = (search or "").strip().casefold()
    city_q = (city or "").strip().casefold()
    category_q = (category or "").strip().casefold()
    result = []
    for item in records:
        searchable = " ".join([item.get("name", ""), *item.get("aliases", [])]).casefold()
        if q and q not in searchable:
            continue
        cities = [str(x).casefold() for x in item.get("known_cities", [])]
        if city_q and city_q not in cities:
            continue
        categories = [str(x).casefold() for x in item.get("categories", [])]
        if category_q and category_q not in categories:
            continue
        result.append(item)
    return result


def retailer_overview(path: Path = RETAILER_REGISTRY_PATH) -> dict[str, Any]:
    registry = load_retailer_registry(path)
    records = registry["retailers"]
    return {
        "directory_as_of": registry.get("directory_as_of"),
        "directory_scope": registry.get("scope_note"),
        "retailer_leads": len(records),
        "live_integrations": sum(1 for r in records if r.get("integration_status") == "connected"),
        "public_contacts": sum(1 for r in records if r.get("public_contact")),
        "api_documentation_known": sum(1 for r in records if r.get("api_documentation_url")),
        "branches_imported": sum(1 for r in records if r.get("branches_status") == "imported"),
        "important_notice": "ეს არის საწყისი აღმოჩენის რეესტრი და არა საქართველოს ყველა მაღაზიის სრული ან ცოცხალი სია. live ინტეგრაცია მხოლოდ შესაბამისი წვდომის მიღების შემდეგ ჩაითვლება ჩართულად.",
    }


def validate_partner_feed(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate partner-supplied rows without trusting descriptions or executable content."""
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, str]] = []
    for index, row in enumerate(rows):
        try:
            offer = PartnerOffer.model_validate(row)
            accepted.append({**offer.model_dump(mode="json"), "freshness": offer.freshness})
        except ValidationError as exc:
            rejected.append({"row": str(index), "reason": "; ".join(e["msg"] for e in exc.errors())[:500]})
    return {"accepted": accepted, "rejected": rejected, "accepted_count": len(accepted), "rejected_count": len(rejected)}
