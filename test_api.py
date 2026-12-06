from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "settings", replace(main.settings, database_path=tmp_path / "test.sqlite3"))
    monkeypatch.setenv("PAYMENT_PROVIDER", "mock_sandbox")
    with TestClient(main.app) as test_client:
        bootstrap = test_client.get("/api/bootstrap")
        assert bootstrap.status_code == 200
        test_client.csrf_token = bootstrap.json()["csrf_token"]
        yield test_client


def post(client, path, data):
    return client.post(path, json=data, headers={"X-CSRF-Token": client.csrf_token})


def test_mutation_requires_csrf(client):
    response = client.post("/api/chat", json={"message": "გამარჯობა"})
    assert response.status_code == 403


def test_checkout_blocks_when_policy_budget_is_too_low(client):
    result = client.put("/api/policy", json={
        "max_cart_total": 5, "max_item_quantity": 5, "max_unit_price": 50,
        "allowed_categories": ["produce", "grains", "dairy"],
        "require_human_approval": True, "auto_purchase": False,
    }, headers={"X-CSRF-Token": client.csrf_token})
    assert result.status_code == 200
    response = post(client, "/api/checkout/preview", {
        "items": [{"canonical_id": "oats", "quantity": 1}]
    })
    assert response.status_code == 422
    assert "პოლიტიკის" in response.text


def test_payment_cannot_run_without_approval(client):
    preview = post(client, "/api/checkout/preview", {
        "items": [{"canonical_id": "oats", "quantity": 1}, {"canonical_id": "milk", "quantity": 1}]
    })
    assert preview.status_code == 200
    checkout_id = preview.json()["checkout_id"]
    payment = post(client, "/api/checkout/pay", {"checkout_id": checkout_id, "approval_token": "not-a-valid-token-that-is-long-enough"})
    assert payment.status_code == 409


def test_approved_checkout_can_only_be_paid_once(client):
    preview = post(client, "/api/checkout/preview", {
        "items": [{"canonical_id": "rice", "quantity": 1}, {"canonical_id": "chicken", "quantity": 1}]
    })
    assert preview.status_code == 200
    checkout_id = preview.json()["checkout_id"]
    approved = post(client, "/api/checkout/approve", {"checkout_id": checkout_id, "confirmed": True})
    assert approved.status_code == 200
    token = approved.json()["approval_token"]
    paid = post(client, "/api/checkout/pay", {"checkout_id": checkout_id, "approval_token": token})
    assert paid.status_code == 200
    assert paid.json()["status"] == "payment_simulated"
    second_attempt = post(client, "/api/checkout/pay", {"checkout_id": checkout_id, "approval_token": token})
    assert second_attempt.status_code == 409
    orders = client.get("/api/orders").json()
    assert len(orders) == 1
    assert orders[0]["status"] == "payment_simulated"


def test_user_can_open_post_purchase_refund_request(client):
    preview = post(client, "/api/checkout/preview", {"items": [{"canonical_id": "bread", "quantity": 1}]})
    approved = post(client, "/api/checkout/approve", {"checkout_id": preview.json()["checkout_id"], "confirmed": True})
    paid = post(client, "/api/checkout/pay", {"checkout_id": preview.json()["checkout_id"], "approval_token": approved.json()["approval_token"]})
    response = post(client, f"/api/orders/{paid.json()['order_id']}/issues", {
        "issue_type": "refund_request", "note": "პროდუქტი არ ჩამბარდა"
    })
    assert response.status_code == 200
    assert response.json()["status"] == "OPEN_REQUEST_ONLY"


def test_agent_tool_registry_has_only_bounded_shopping_tools():
    from app.agent import TOOL_SCHEMAS
    names = {tool["name"] for tool in TOOL_SCHEMAS}
    assert names == {
        "search_products", "plan_meals", "compare_baskets",
        "find_nearby_stores", "search_nearby_products", "update_draft_cart",
    }
    assert not any("pay" in name or "checkout" in name or "refund" in name or "wallet" in name for name in names)


def test_pay_rejects_price_change_after_user_approval(client, monkeypatch):
    preview = post(client, "/api/checkout/preview", {
        "items": [{"canonical_id": "oats", "quantity": 1}, {"canonical_id": "milk", "quantity": 1}]
    })
    assert preview.status_code == 200
    approved = post(client, "/api/checkout/approve", {
        "checkout_id": preview.json()["checkout_id"], "confirmed": True
    })
    assert approved.status_code == 200

    original_optimizer = main.optimize_basket
    def changed_price(items, preferred_store=None):
        basket = original_optimizer(items, preferred_store)
        basket["items"][0]["unit_price_gel"] += 0.01
        basket["items"][0]["line_total_gel"] += 0.01
        basket["subtotal_gel"] += 0.01
        basket["total_gel"] += 0.01
        return basket
    monkeypatch.setattr(main, "optimize_basket", changed_price)

    response = post(client, "/api/checkout/pay", {
        "checkout_id": preview.json()["checkout_id"],
        "approval_token": approved.json()["approval_token"],
    })
    assert response.status_code == 409
    assert "ფასი" in response.text


def test_payment_mandate_identifies_mock_provider(client):
    preview = post(client, "/api/checkout/preview", {"items": [{"canonical_id": "bread", "quantity": 1}]})
    approved = post(client, "/api/checkout/approve", {
        "checkout_id": preview.json()["checkout_id"], "confirmed": True
    })
    assert approved.status_code == 200
    assert approved.json()["payment_mandate"]["payment_provider"] == "mock_sandbox"


def test_retailer_directory_endpoint_returns_discovery_registry(client):
    response = client.get("/api/retailers")
    assert response.status_code == 200
    payload = response.json()
    assert payload["overview"]["retailer_leads"] >= 10
    assert payload["overview"]["live_integrations"] == 0
    assert "სრული ან ცოცხალი სია" in payload["overview"]["important_notice"]
    assert any(item["id"] == "spar_georgia" for item in payload["retailers"])


def test_retailer_directory_can_filter_by_name_city_and_category(client):
    response = client.get("/api/retailers", params={"search": "Agrohub", "city": "თბილისი", "category": "grocery"})
    assert response.status_code == 200
    rows = response.json()["retailers"]
    assert len(rows) == 1
    assert rows[0]["id"] == "agrohub"


def test_retailer_directory_overview_endpoint(client):
    response = client.get("/api/retailers/overview")
    assert response.status_code == 200
    assert response.json()["branches_imported"] == 0



def put(client, path, data):
    return client.put(path, json=data, headers={"X-CSRF-Token": client.csrf_token})


def test_user_can_edit_and_cancel_persistent_draft_cart(client):
    saved = put(client, "/api/cart", {"items": [
        {"canonical_id": "milk", "quantity": 2},
        {"canonical_id": "bread", "quantity": 1},
    ]})
    assert saved.status_code == 200
    assert len(saved.json()["items"]) == 2
    assert client.get("/api/cart").json()["items"][0]["canonical_id"] == "milk"

    changed = put(client, "/api/cart", {"items": [{"canonical_id": "milk", "quantity": 3}]})
    assert changed.status_code == 200
    assert changed.json()["items"] == [{"canonical_id": "milk", "quantity": 3}]

    cleared = client.delete("/api/cart", headers={"X-CSRF-Token": client.csrf_token})
    assert cleared.status_code == 200
    assert client.get("/api/cart").json()["items"] == []


def test_cart_change_invalidates_pending_checkout(client):
    preview = post(client, "/api/checkout/preview", {"items": [{"canonical_id": "bread", "quantity": 1}]})
    assert preview.status_code == 200
    update = put(client, "/api/cart", {"items": [{"canonical_id": "milk", "quantity": 1}]})
    assert update.status_code == 200
    approved = post(client, "/api/checkout/approve", {"checkout_id": preview.json()["checkout_id"], "confirmed": True})
    assert approved.status_code == 409


def test_mock_wallet_topup_and_checkout_debit(client):
    initial = client.get("/api/wallet").json()
    assert initial["balance_gel"] == 100.0
    topup = post(client, "/api/wallet/topup", {"amount_gel": 25.50, "confirmed": True})
    assert topup.status_code == 200
    assert topup.json()["wallet"]["balance_gel"] == 125.50

    preview = post(client, "/api/checkout/preview", {"items": [{"canonical_id": "bread", "quantity": 1}]})
    approved = post(client, "/api/checkout/approve", {"checkout_id": preview.json()["checkout_id"], "confirmed": True})
    paid = post(client, "/api/checkout/pay", {"checkout_id": preview.json()["checkout_id"], "approval_token": approved.json()["approval_token"]})
    assert paid.status_code == 200
    expected = round(125.50 - preview.json()["total_gel"], 2)
    assert paid.json()["wallet"]["balance_gel"] == expected


def test_mock_wallet_rejects_unconfirmed_topup(client):
    response = post(client, "/api/wallet/topup", {"amount_gel": 10})
    assert response.status_code == 422


def test_nearby_store_search_uses_saved_coordinates(client):
    profile = client.get("/api/profile").json()
    profile.update({"latitude": 41.7278, "longitude": 44.7681, "location_source": "browser"})
    saved = put(client, "/api/profile", profile)
    assert saved.status_code == 200
    results = client.get("/api/stores/nearby?radius_km=2").json()
    assert results["results"]
    assert results["results"][0]["distance_km"] == 0.0
    assert results["data_quality"] == "synthetic_demo_location"


def test_nearby_product_search_requires_location(client):
    response = client.get("/api/products/nearby?query=რძე")
    assert response.status_code == 400
    assert "ლოკაცია" in response.text


def test_agent_can_update_only_the_draft_cart():
    from app.agent import _dispatch_tool
    cart = [{"canonical_id": "milk", "quantity": 1}]
    added = _dispatch_tool("update_draft_cart", {"operation": "add", "canonical_id": "bread", "quantity": 2}, {}, cart)
    assert added["items"] == [{"canonical_id": "milk", "quantity": 1}, {"canonical_id": "bread", "quantity": 2}]
    _dispatch_tool("update_draft_cart", {"operation": "remove", "canonical_id": "milk", "quantity": 0}, {}, cart)
    assert cart == [{"canonical_id": "bread", "quantity": 2}]
    _dispatch_tool("update_draft_cart", {"operation": "clear", "canonical_id": "", "quantity": 0}, {}, cart)
    assert cart == []



def test_cart_rejects_category_not_allowed_by_policy(client):
    response = put(client, "/api/policy", {
        "max_cart_total": 120, "max_item_quantity": 10, "max_unit_price": 150,
        "allowed_categories": ["grains"], "require_human_approval": True, "auto_purchase": False,
    })
    assert response.status_code == 200
    cart = put(client, "/api/cart", {"items": [{"canonical_id": "bread", "quantity": 1}]})
    assert cart.status_code == 422
    assert "კატეგორია" in cart.text


def test_cart_and_wallet_survive_server_session_memory_reset(client):
    put(client, "/api/cart", {"items": [{"canonical_id": "milk", "quantity": 2}]})
    post(client, "/api/wallet/topup", {"amount_gel": 17, "confirmed": True})
    cookie_before = client.cookies.get("gsa_sid")
    wallet_before = client.get("/api/wallet").json()["balance_gel"]

    # Simulate app-process restart: in-memory session is gone, browser cookie remains.
    main.SESSIONS.clear()
    bootstrap = client.get("/api/bootstrap").json()
    assert client.cookies.get("gsa_sid") == cookie_before
    assert bootstrap["cart"] == [{"canonical_id": "milk", "quantity": 2}]
    assert bootstrap["wallet"]["balance_gel"] == wallet_before
    assert bootstrap["profile"]["latitude"] is None  # volatile profile resets by design


def test_nearby_product_search_returns_location_scoped_demo_offers(client):
    profile = client.get("/api/profile").json()
    profile.update({"latitude": 41.7278, "longitude": 44.7681, "location_source": "browser"})
    assert put(client, "/api/profile", profile).status_code == 200
    result = client.get("/api/products/nearby?query=რძე&radius_km=5")
    assert result.status_code == 200
    assert result.json()["results"]
    assert result.json()["data_quality"] == "synthetic_demo"


def test_osm_places_adapter_requires_explicit_profile_consent(client, monkeypatch):
    async def fake_osm(*args, **kwargs):
        return [{"name": "Mapped Grocery", "distance_km": 0.4, "data_quality": "openstreetmap_mapped_place", "map_url": "https://www.openstreetmap.org/node/1"}]

    monkeypatch.setattr(main, "settings", replace(main.settings, overpass_url="https://owned.example/api/interpreter"))
    monkeypatch.setattr(main, "find_osm_shops", fake_osm)
    profile = client.get("/api/profile").json()
    profile.update({"latitude": 41.7278, "longitude": 44.7681, "location_source": "browser", "consent_to_query_external_map": False})
    assert put(client, "/api/profile", profile).status_code == 200
    fallback = client.get("/api/stores/nearby?radius_km=5").json()
    assert fallback["data_quality"] == "synthetic_demo_location"

    profile["consent_to_query_external_map"] = True
    assert put(client, "/api/profile", profile).status_code == 200
    live = client.get("/api/stores/nearby?radius_km=5").json()
    assert live["data_quality"] == "openstreetmap_mapped_place"
    assert live["results"][0]["name"] == "Mapped Grocery"


def test_health_reports_ai_configuration_without_exposing_credentials(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["ai_enabled"] is False
    assert "api_key" not in payload


def test_ai_authentication_error_is_actionable(client, monkeypatch):
    class AuthenticationError(Exception):
        pass

    async def fail_chat(*args, **kwargs):
        raise AuthenticationError("secret provider response must not be leaked")

    monkeypatch.setattr(main, "agent_chat", fail_chat)
    response = post(client, "/api/chat", {"message": "მინდა ქართული სუფრა 6 სტუმრისთვის"})
    assert response.status_code == 200
    assert response.json()["mode"] == "local_fallback_after_agent_error"
    assert "OPENAI_API_KEY" in response.json()["answer"]
    assert "secret provider response" not in response.text


def test_ai_rate_limit_error_explains_usage_limits(client, monkeypatch):
    class RateLimitError(Exception):
        status_code = 429

    async def fail_chat(*args, **kwargs):
        raise RateLimitError("provider payload not exposed")

    monkeypatch.setattr(main, "agent_chat", fail_chat)
    response = post(client, "/api/chat", {"message": "მინდა ქართული სუფრა 6 სტუმრისთვის"})
    assert response.status_code == 200
    assert "კვოტა" in response.json()["answer"]


def test_model_configuration_is_returned_in_bootstrap_when_api_key_is_set(client, monkeypatch):
    monkeypatch.setattr(main, "settings", replace(main.settings, openai_api_key="sk-test-placeholder", openai_model="gpt-6.2-sol"))
    response = client.get("/api/bootstrap")
    assert response.status_code == 200
    assert response.json()["llm_enabled"] is True
    assert response.json()["llm_model"] == "gpt-6.2-sol"


def test_ai_model_not_found_error_names_configured_model(client, monkeypatch):
    class NotFoundError(Exception):
        status_code = 404

    async def fail_chat(*args, **kwargs):
        raise NotFoundError("provider payload not exposed")

    monkeypatch.setattr(main, "agent_chat", fail_chat)
    response = post(client, "/api/chat", {"message": "მინდა ქართული სუფრა 6 სტუმრისთვის"})
    assert response.status_code == 200
    assert "OPENAI_MODEL" in response.json()["answer"]


def test_chat_returns_local_supra_plan_when_openai_authentication_fails(client, monkeypatch):
    from dataclasses import replace
    import app.agent as agent

    class AuthenticationError(Exception):
        status_code = 401
        request_id = "req_http_fallback_401"

    class FakeResponses:
        async def create(self, **kwargs):
            raise AuthenticationError("do not expose this text")

    class FakeClient:
        def __init__(self, **kwargs):
            self.responses = FakeResponses()

    monkeypatch.setattr(agent, "AsyncOpenAI", FakeClient)
    monkeypatch.setattr(agent, "settings", replace(agent.settings, openai_api_key="sk-invalid", openai_model="gpt-6.2-sol"))
    response = post(client, "/api/chat", {
        "message": "მინდა ქართული სუფრა 6 სტუმრისთვის. შემირჩიე კერძები და პროდუქტები ბიუჯეტის გათვალისწინებით"
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["mode"] == "local_fallback_after_api_error"
    assert "6 სტუმრისთვის" in payload["answer"]
    assert payload["artifacts"][0]["data"]["guest_count"] == 6
    assert payload["artifacts"][0]["data"]["basket"]["total_gel"] <= 120
    assert "do not expose" not in response.text


def test_unexpected_agent_exception_uses_local_supra_fallback_not_generic_502(client, monkeypatch):
    async def fail_chat(*args, **kwargs):
        raise RuntimeError("unexpected orchestrator failure")

    monkeypatch.setattr(main, "agent_chat", fail_chat)
    response = post(client, "/api/chat", {
        "message": "მინდა ქართული სუფრა 6 სტუმრისთვის, 120 ლარის ბიუჯეტით"
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["mode"] == "local_fallback_after_agent_error"
    assert "6 სტუმრისთვის" in payload["answer"]
    assert "ლოკალური დამგეგმავით" in payload["answer"]



def test_partial_checkout_removes_only_purchased_cart_lines(client):
    saved = put(client, "/api/cart", {"items": [
        {"canonical_id": "milk", "quantity": 2},
        {"canonical_id": "bread", "quantity": 1},
        {"canonical_id": "banana", "quantity": 1},
    ]})
    assert saved.status_code == 200

    # Simulate selecting only bread and banana in the cart UI.
    preview = post(client, "/api/checkout/preview", {"items": [
        {"canonical_id": "bread", "quantity": 1},
        {"canonical_id": "banana", "quantity": 1},
    ]})
    assert preview.status_code == 200
    approved = post(client, "/api/checkout/approve", {
        "checkout_id": preview.json()["checkout_id"], "confirmed": True,
    })
    assert approved.status_code == 200
    paid = post(client, "/api/checkout/pay", {
        "checkout_id": preview.json()["checkout_id"],
        "approval_token": approved.json()["approval_token"],
    })
    assert paid.status_code == 200
    assert paid.json()["status"] == "payment_simulated"
    assert [item["canonical_id"] for item in paid.json()["cart_items"]] == ["milk"]
    assert [item["canonical_id"] for item in client.get("/api/cart").json()["items"]] == ["milk"]

    preview = post(client, "/api/checkout/preview", {"items": [
        {"canonical_id": "bread", "quantity": 1},
        {"canonical_id": "banana", "quantity": 1},
    ]})
    assert preview.status_code == 200
    approved = post(client, "/api/checkout/approve", {
        "checkout_id": preview.json()["checkout_id"], "confirmed": True,
    })
    assert approved.status_code == 200
    paid = post(client, "/api/checkout/pay", {
        "checkout_id": preview.json()["checkout_id"],
        "approval_token": approved.json()["approval_token"],
    })
    assert paid.status_code == 200
    assert paid.json()["status"] == "payment_simulated"
    assert [item["canonical_id"] for item in paid.json()["cart_items"]] == ["milk"]
    assert [item["canonical_id"] for item in client.get("/api/cart").json()["items"]] == ["milk"]


def test_selected_cart_quote_reoptimizes_only_selected_lines(client):
    saved = put(client, "/api/cart", {"items": [
        {"canonical_id": "milk", "quantity": 1},
        {"canonical_id": "bread", "quantity": 2},
        {"canonical_id": "chicken", "quantity": 1},
    ]})
    assert saved.status_code == 200
    quote = post(client, "/api/cart/quote", {"items": [
        {"canonical_id": "bread", "quantity": 2},
    ]})
    assert quote.status_code == 200
    basket = quote.json()["basket"]
    assert [item["canonical_id"] for item in basket["items"]] == ["bread"]
    assert basket["total_gel"] == basket["subtotal_gel"] + basket["delivery_fee_gel"]
    # Quoting a selection is read-only; the unselected products stay in the draft cart.
    assert {item["canonical_id"] for item in client.get("/api/cart").json()["items"]} == {"milk", "bread", "chicken"}


def test_demo_catalog_exposes_store_offers_but_marks_them_synthetic(client):
    response = client.get("/api/demo/catalog")
    assert response.status_code == 200
    payload = response.json()
    assert payload["data_quality"] == "synthetic_demo"
    assert len(payload["products"]) >= 20
    assert len(payload["stores"]) >= 4
    assert all(len(product["offers"]) >= 2 for product in payload["products"])


def test_insufficient_wallet_blocks_payment_without_losing_cart_and_can_retry(client):
    policy = client.get("/api/policy").json()
    policy.update({"max_cart_total": 300, "max_item_quantity": 10, "max_unit_price": 150})
    assert put(client, "/api/policy", policy).status_code == 200
    saved = put(client, "/api/cart", {"items": [
        {"canonical_id": "chicken", "quantity": 7},
        {"canonical_id": "bread", "quantity": 1},
    ]})
    assert saved.status_code == 200
    preview = post(client, "/api/checkout/preview", {"items": [{"canonical_id": "chicken", "quantity": 7}]})
    assert preview.status_code == 200
    approved = post(client, "/api/checkout/approve", {"checkout_id": preview.json()["checkout_id"], "confirmed": True})
    assert approved.status_code == 200

    failed = post(client, "/api/checkout/pay", {
        "checkout_id": preview.json()["checkout_id"], "approval_token": approved.json()["approval_token"],
    })
    assert failed.status_code == 402
    assert {item["canonical_id"] for item in client.get("/api/cart").json()["items"]} == {"chicken", "bread"}
    assert client.get("/api/wallet").json()["balance_gel"] == 100.0

    topped = post(client, "/api/wallet/topup", {"amount_gel": 100, "confirmed": True})
    assert topped.status_code == 200
    retried = post(client, "/api/checkout/pay", {
        "checkout_id": preview.json()["checkout_id"], "approval_token": approved.json()["approval_token"],
    })
    assert retried.status_code == 200
    remaining = client.get("/api/cart").json()["items"]
    assert [item["canonical_id"] for item in remaining] == ["bread"]


def test_cart_line_can_prefer_a_store_and_quote_preserves_that_choice(client):
    saved = put(client, "/api/cart", {"items": [
        {"canonical_id": "milk", "quantity": 2, "store_id": "carrefour_demo"},
        {"canonical_id": "bread", "quantity": 1},
    ]})
    assert saved.status_code == 200
    milk_line = next(item for item in saved.json()["basket"]["items"] if item["canonical_id"] == "milk")
    assert milk_line["store_id"] == "carrefour_demo"

    quote = post(client, "/api/cart/quote", {"items": [
        {"canonical_id": "milk", "quantity": 2, "store_id": "carrefour_demo"},
    ]})
    assert quote.status_code == 200
    chosen = quote.json()["basket"]["items"]
    assert len(chosen) == 1
    assert chosen[0]["store_id"] == "carrefour_demo"
    # Read-only quote must not modify the other unselected line.
    assert {x["canonical_id"] for x in client.get("/api/cart").json()["items"]} == {"milk", "bread"}


def test_cart_rejects_store_that_does_not_offer_product(client):
    saved = put(client, "/api/cart", {"items": [
        {"canonical_id": "milk", "quantity": 1, "store_id": "carrefour_demo"},
    ]})
    assert saved.status_code == 200
    rejected = put(client, "/api/cart", {"items": [
        {"canonical_id": "milk", "quantity": 1, "store_id": "unknown_store"},
    ]})
    assert rejected.status_code == 422
    current = client.get("/api/cart").json()["items"]
    assert current == [{"canonical_id": "milk", "quantity": 1, "store_id": "carrefour_demo"}]


def test_supra_demo_full_flow_includes_selected_checkout_failure_recovery_and_status(client, monkeypatch):
    # Force the deterministic local planner so this test never depends on live LLM credentials.
    async def unavailable_agent(*args, **kwargs):
        raise RuntimeError("demo forced fallback")

    monkeypatch.setattr(main, "agent_chat", unavailable_agent)
    planned = post(client, "/api/chat", {
        "message": "მინდა ქართული სუფრა 6 სტუმრისთვის, ბიუჯეტი 120 ლარი"
    })
    assert planned.status_code == 200
    plan = planned.json()["artifacts"][0]["data"]
    assert plan["guest_count"] == 6
    assert len(plan["shopping_list"]) >= 12

    # Keep one unselected item in the cart to demonstrate partial checkout.
    selected_items = plan["shopping_list"]
    cart_items = selected_items + [{"canonical_id": "oats", "quantity": 1}]
    cart = put(client, "/api/cart", {"items": cart_items})
    assert cart.status_code == 200

    quote = post(client, "/api/cart/quote", {"items": selected_items})
    assert quote.status_code == 200
    assert quote.json()["basket"]["total_gel"] == pytest.approx(114.10)

    preview = post(client, "/api/checkout/preview", {"items": selected_items})
    assert preview.status_code == 200
    assert preview.json()["total_gel"] == pytest.approx(114.10)
    approval = post(client, "/api/checkout/approve", {
        "checkout_id": preview.json()["checkout_id"], "confirmed": True,
    })
    assert approval.status_code == 200

    payment_payload = {
        "checkout_id": preview.json()["checkout_id"],
        "approval_token": approval.json()["approval_token"],
    }
    blocked = post(client, "/api/checkout/pay", payment_payload)
    assert blocked.status_code == 402
    assert len(client.get("/api/cart").json()["items"]) == len(cart_items)

    topup = post(client, "/api/wallet/topup", {"amount_gel": 25, "confirmed": True})
    assert topup.status_code == 200
    paid = post(client, "/api/checkout/pay", payment_payload)
    assert paid.status_code == 200
    assert paid.json()["status"] == "payment_simulated"
    assert [row["canonical_id"] for row in paid.json()["cart_items"]] == ["oats"]
