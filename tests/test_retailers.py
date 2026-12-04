from datetime import datetime, timedelta, timezone

import pytest

from app.retailers import PartnerOffer, list_retailers, retailer_overview, validate_partner_feed


def sample_offer(**updates):
    payload = {
        "retailer_id": "spar_georgia",
        "branch_id": "spar-branch-001",
        "external_product_id": "sku-1",
        "barcode": "4800123456789",
        "product_name": "რძე 1 ლ",
        "brand": "Example",
        "pack_size": "1 ლ",
        "unit_price_gel": 4.5,
        "stock_status": "in_stock",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "source_kind": "official_api",
        "source_reference": "merchant-api:catalog:123",
    }
    payload.update(updates)
    return payload


def test_retailer_registry_is_discovery_registry_not_live_coverage():
    overview = retailer_overview()
    assert overview["retailer_leads"] >= 10
    assert overview["live_integrations"] == 0
    assert overview["branches_imported"] == 0
    assert "სრული ან ცოცხალი სია" in overview["important_notice"]


def test_retailer_search_finds_spar_by_georgian_alias():
    rows = list_retailers(search="სპარი")
    assert rows
    assert rows[0]["id"] == "spar_georgia"


def test_partner_offer_requires_timezone_aware_timestamp():
    with pytest.raises(ValueError):
        PartnerOffer.model_validate(sample_offer(updated_at="2026-12-03T10:00:00"))


def test_partner_offer_flags_old_offers_as_stale():
    offer = PartnerOffer.model_validate(sample_offer(updated_at=(datetime.now(timezone.utc) - timedelta(days=5)).isoformat()))
    assert offer.freshness == "stale"


def test_partner_feed_validation_accepts_valid_and_rejects_invalid_rows():
    result = validate_partner_feed([
        sample_offer(),
        {"retailer_id": "spar_georgia", "product_name": "რძე", "unit_price_gel": -3},
    ])
    assert result["accepted_count"] == 1
    assert result["rejected_count"] == 1
    assert result["accepted"][0]["freshness"] in {"fresh", "aging"}


def test_unknown_city_is_not_misrepresented_as_known_city():
    rows = list_retailers(search="Nikora", city="ბათუმი")
    assert rows == []
