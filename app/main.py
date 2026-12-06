from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import re
import secrets
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import httpx

from . import db
from .agent import chat as agent_chat, local_fallback_response, _friendly_provider_error
from .catalog import PRODUCTS, STORES, optimize_basket, product_by_id, find_nearby_stores, search_nearby_products
from .config import settings, STATIC_DIR
from .mandates import create_checkout_mandate, create_payment_mandate, hash_payload, sign_payload, verify_signature
from .payments import PaymentConfigurationError, get_payment_provider
from .places import find_osm_shops
from .planner import plan_meals
from .policy import DEFAULT_POLICY, evaluate_cart, validate_policy_update
from .retailers import list_retailers, retailer_overview
from .schemas import (
    ApproveRequest, BasketLine, ChatRequest, CheckoutPreviewRequest,
    IssueRequest, PolicyUpdate, Profile, PayRequest, CartUpdateRequest, WalletTopUpRequest, GeocodeRequest,
)


SESSIONS: dict[str, dict[str, Any]] = {}
ACTIVE_CHECKOUTS: dict[str, dict[str, Any]] = {}
GEOCODE_LOCK = asyncio.Lock()
GEOCODE_LAST_REQUEST = 0.0
GEOCODE_CACHE: dict[str, dict[str, Any]] = {}
logger = logging.getLogger("georgian_shopping_agent")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db(settings.database_path)
    yield


app = FastAPI(
    title="Georgian Shopping Agent",
    description="Georgian-language shopping and meal planning agent with policy-gated checkout sandbox.",
    version="0.8.1",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _new_session() -> dict[str, Any]:
    return {
        "csrf": secrets.token_urlsafe(24),
        "profile": Profile().model_dump(),
        "policy": DEFAULT_POLICY.copy(),
        "history": [],
        "checkout_ids": [],
        "consumed_approval_tokens": set(),
    }


def _sid(request: Request) -> str:
    return request.state.sid


def _session(request: Request) -> dict[str, Any]:
    return SESSIONS[_sid(request)]


def _session_hash(request: Request) -> str:
    return hashlib.sha256(_sid(request).encode("utf-8")).hexdigest()


def _cart_core(basket: dict[str, Any]) -> dict[str, Any]:
    lines = [
        {
            "canonical_id": item["canonical_id"],
            "store_id": item["store_id"],
            "quantity": int(item["quantity"]),
            "unit_price_gel": round(float(item["unit_price_gel"]), 2),
            "line_total_gel": round(float(item["line_total_gel"]), 2),
            "category": item["category"],
        }
        for item in basket["items"]
    ]
    lines.sort(key=lambda x: (x["canonical_id"], x["store_id"], x["quantity"]))
    return {
        "items": lines,
        "subtotal_gel": round(float(basket["subtotal_gel"]), 2),
        "delivery_fee_gel": round(float(basket["delivery_fee_gel"]), 2),
        "total_gel": round(float(basket["total_gel"]), 2),
    }


def _make_approval_token(checkout: dict[str, Any]) -> str:
    body = {
        "checkout_id": checkout["checkout_id"],
        "cart_hash": checkout["cart_hash"],
        "expires_at": min(checkout["expires_at"], int(time.time()) + 300),
        "nonce": secrets.token_urlsafe(16),
        "approved": True,
    }
    encoded = base64.urlsafe_b64encode(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).decode().rstrip("=")
    signature = sign_payload(body, settings.app_secret)
    return encoded + "." + signature


def _verify_approval_token(token: str, checkout: dict[str, Any]) -> bool:
    try:
        encoded, signature = token.split(".", 1)
        padded = encoded + "=" * (-len(encoded) % 4)
        body = json.loads(base64.urlsafe_b64decode(padded.encode()).decode())
        return (
            verify_signature(body, signature, settings.app_secret)
            and body.get("checkout_id") == checkout["checkout_id"]
            and body.get("cart_hash") == checkout["cart_hash"]
            and body.get("approved") is True
            and int(body.get("expires_at", 0)) >= int(time.time())
        )
    except Exception:
        return False


@app.middleware("http")
async def session_and_csrf(request: Request, call_next):
    sid = request.cookies.get("gsa_sid")
    # Keep a valid opaque browser session ID across process restarts so SQLite cart/wallet
    # records remain reachable. Volatile profile/policy/history are re-created on restart.
    if not sid or len(sid) > 128 or not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
        sid = secrets.token_urlsafe(32)
        issue_cookie = True
    else:
        issue_cookie = False
    if sid not in SESSIONS:
        SESSIONS[sid] = _new_session()
    request.state.sid = sid
    session = SESSIONS[sid]

    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.url.path.startswith("/api/"):
        origin = request.headers.get("origin")
        if origin and origin not in settings.allowed_origins:
            return JSONResponse({"detail": "Origin არ არის დაშვებული"}, status_code=403)
        supplied = request.headers.get("x-csrf-token", "")
        if not supplied or not secrets.compare_digest(supplied, session["csrf"]):
            return JSONResponse({"detail": "CSRF token არასწორია ან აკლია. განაახლე გვერდი."}, status_code=403)

    response = await call_next(request)
    if issue_cookie:
        response.set_cookie(
            "gsa_sid", sid, httponly=True, secure=settings.session_cookie_secure,
            samesite="strict", max_age=60 * 60 * 8, path="/",
        )
    return response


@app.get("/", include_in_schema=False)
async def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health():
    return {
        "status": "ok", "service": "georgian-shopping-agent", "version": app.version,
        "ai_enabled": bool(settings.openai_api_key), "ai_model": settings.openai_model if settings.openai_api_key else None,
        "payment_mode": settings.payment_provider,
    }


@app.get("/api/bootstrap")
async def bootstrap(request: Request):
    state = _session(request)
    products = [
        {"canonical_id": p["canonical_id"], "name": p["name"], "category": p["category"], "unit": p["unit"]}
        for p in PRODUCTS
    ]
    session_hash = _session_hash(request)
    wallet = db.ensure_wallet(settings.database_path, session_hash)
    cart_items = db.get_cart(settings.database_path, session_hash)
    return {
        "csrf_token": state["csrf"],
        "profile": state["profile"],
        "policy": state["policy"],
        "stores": STORES,
        "products": products,
        "cart": cart_items,
        "cart_basket": optimize_basket(cart_items) if cart_items else {"items": [], "stores": [], "subtotal_gel": 0, "delivery_fee_gel": 0, "total_gel": 0},
        "wallet": wallet,
        "payment_mode": settings.payment_provider,
        "llm_enabled": bool(settings.openai_api_key),
        "llm_model": settings.openai_model if settings.openai_api_key else None,
        "demo_data": True,
        "location_features": {"browser_geolocation": True, "street_geocoding": True, "nearby_demo_points": True, "openstreetmap_places": bool(settings.overpass_url)},
    }


@app.get("/api/profile")
async def get_profile(request: Request):
    return _session(request)["profile"]


@app.put("/api/profile")
async def update_profile(payload: Profile, request: Request):
    state = _session(request)
    profile = payload.model_dump()
    # The MVP keeps profile data in process memory only and does not persist nutrition/health-related preferences to SQLite.
    state["profile"] = profile
    db.audit(settings.database_path, "profile_updated", _session_hash(request), {"consent": profile["consent_to_process_profile"]})
    return {"ok": True, "profile": profile, "privacy": "პროფილი ინახება მხოლოდ მიმდინარე აპლიკაციის მეხსიერებაში და სერვერის გადატვირთვისას იშლება."}


@app.get("/api/policy")
async def get_policy(request: Request):
    return _session(request)["policy"]


@app.put("/api/policy")
async def update_policy(payload: PolicyUpdate, request: Request):
    state = _session(request)
    try:
        policy = validate_policy_update(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    state["policy"] = policy
    db.audit(settings.database_path, "policy_updated", _session_hash(request), {
        "max_cart_total": policy["max_cart_total"],
        "max_item_quantity": policy["max_item_quantity"],
        "allowed_categories": policy["allowed_categories"],
    })
    return {"ok": True, "policy": policy}


@app.post("/api/chat")
async def chat_endpoint(payload: ChatRequest, request: Request):
    state = _session(request)
    if len(payload.message) > settings.max_chat_chars:
        raise HTTPException(status_code=413, detail="შეტყობინება ძალიან გრძელია")
    history = state["history"][-8:]
    session_hash = _session_hash(request)
    cart_items = db.get_cart(settings.database_path, session_hash)

    # Provider/orchestrator failures should not turn a supported planning request into
    # the generic 502 shown by earlier versions. Fall back locally and keep the cause
    # actionable for developers. Database/validation errors below remain real errors.
    try:
        result = await agent_chat(payload.message, state["profile"], state["policy"], history, cart_items)
    except Exception as exc:
        error_name = type(exc).__name__
        provider_status = getattr(exc, "status_code", None)
        request_id = getattr(exc, "request_id", None)
        logger.exception("Agent orchestration failed; using local fallback: type=%s status=%s request_id=%s", error_name, provider_status, request_id)
        reason = _friendly_provider_error(exc, settings.openai_model)
        if request_id:
            reason += f" Support Request ID: {request_id}."
        result = local_fallback_response(
            payload.message, state["profile"], state["policy"], cart_items, reason=reason,
        )

    if isinstance(result.get("cart_items"), list) and result["cart_items"] != cart_items:
        invalid_rows = []
        for row in result["cart_items"]:
            product = product_by_id(str(row.get("canonical_id", "")))
            try:
                quantity = int(row.get("quantity", 0))
            except (TypeError, ValueError):
                quantity = 0
            if not product or quantity < 1 or quantity > state["policy"]["max_item_quantity"] or product["category"] not in state["policy"]["allowed_categories"]:
                invalid_rows.append(row)
        if invalid_rows:
            result["cart_items"] = cart_items
            result["answer"] += "\n\nშენიშვნა: კალათის ცვლილება არ შენახულა, რადგან ერთი ან მეტი პროდუქტი არღვევს შესყიდვის უფლებამოსილების ლიმიტს."
        else:
            db.set_cart(settings.database_path, session_hash, result["cart_items"])
            _invalidate_checkouts(session_hash, "cart_changed_by_agent")

    persisted_cart = db.get_cart(settings.database_path, session_hash)
    result["cart_items"] = persisted_cart
    result["cart_basket"] = optimize_basket(persisted_cart) if persisted_cart else {"items": [], "stores": [], "subtotal_gel": 0, "delivery_fee_gel": 0, "total_gel": 0}
    state["history"].append({"role": "user", "content": payload.message})
    state["history"].append({"role": "assistant", "content": result["answer"][:3000]})
    state["history"] = state["history"][-16:]
    return result


def _invalidate_checkouts(session_hash: str, reason: str) -> None:
    for checkout in ACTIVE_CHECKOUTS.values():
        if checkout.get("session_hash") == session_hash and checkout.get("status") in {"pending_user_approval", "approved_by_user"}:
            checkout["status"] = "invalidated_by_cart_change"
            checkout["invalidation_reason"] = reason


@app.get("/api/cart")
async def get_cart(request: Request):
    items = db.get_cart(settings.database_path, _session_hash(request))
    basket = optimize_basket(items) if items else {"items": [], "stores": [], "subtotal_gel": 0, "delivery_fee_gel": 0, "total_gel": 0}
    return {"items": items, "basket": basket, "item_count": len(items), "editable": True}


@app.put("/api/cart")
async def update_cart(payload: CartUpdateRequest, request: Request):
    state = _session(request)
    state_hash = _session_hash(request)
    clean_items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line in payload.items:
        product = product_by_id(line.canonical_id)
        if product is None:
            raise HTTPException(status_code=422, detail=f"პროდუქტი ვერ მოიძებნა: {line.canonical_id}")
        if line.canonical_id in seen:
            raise HTTPException(status_code=422, detail="კალათაში ერთი პროდუქტი მხოლოდ ერთ ხაზად უნდა იყოს")
        seen.add(line.canonical_id)
        row = {"canonical_id": line.canonical_id, "quantity": line.quantity}
        if line.store_id:
            if line.store_id not in product["offers"]:
                raise HTTPException(status_code=422, detail=f"{product['name']}: არჩეულ მაღაზიაში ეს პროდუქტი შეთავაზებული არ არის")
            row["store_id"] = line.store_id
        clean_items.append(row)
    if clean_items:
        violations = []
        for row in clean_items:
            product = product_by_id(row["canonical_id"])
            if row["quantity"] > state["policy"]["max_item_quantity"]:
                violations.append(f"{product['name']}: რაოდენობა აღემატება დაშვებულ ზღვარს")
            if product["category"] not in state["policy"]["allowed_categories"]:
                violations.append(f"{product['name']}: კატეგორია შესყიდვის პოლიტიკით დაშვებული არ არის")
        if violations:
            raise HTTPException(status_code=422, detail={"message": "კალათის რაოდენობის ზღვარი დარღვეულია", "violations": violations})
    db.set_cart(settings.database_path, state_hash, clean_items)
    _invalidate_checkouts(state_hash, "cart_changed_by_user")
    db.audit(settings.database_path, "draft_cart_updated", state_hash, {"line_count": len(clean_items)})
    basket = optimize_basket(clean_items) if clean_items else {"items": [], "stores": [], "subtotal_gel": 0, "delivery_fee_gel": 0, "total_gel": 0}
    return {"ok": True, "items": clean_items, "basket": basket}


@app.delete("/api/cart")
async def clear_cart(request: Request):
    state_hash = _session_hash(request)
    db.set_cart(settings.database_path, state_hash, [])
    _invalidate_checkouts(state_hash, "cart_cancelled")
    db.audit(settings.database_path, "draft_cart_cancelled", state_hash, {})
    return {"ok": True, "items": [], "message": "სატესტო კალათა გაუქმებულია. არსებული გადახდები/შეკვეთები არ შეცვლილა."}


@app.get("/api/wallet")
async def get_wallet(request: Request):
    return db.get_wallet(settings.database_path, _session_hash(request))


@app.post("/api/wallet/topup")
async def top_up_wallet(payload: WalletTopUpRequest, request: Request):
    state_hash = _session_hash(request)
    amount_cents = int(round(payload.amount_gel * 100))
    if not payload.confirmed:
        raise HTTPException(status_code=400, detail="ბალანსის დამატებისთვის მკაფიო დასტურია საჭირო")
    result = db.add_wallet_credit(settings.database_path, state_hash, amount_cents)
    db.audit(settings.database_path, "demo_wallet_topup", state_hash, {"amount_gel": round(amount_cents / 100, 2)})
    return {"ok": True, "transaction": result, "wallet": db.get_wallet(settings.database_path, state_hash), "notice": "სატესტო კრედიტი დაემატა; რეალური თანხა არ ჩამოჭრილა."}


@app.post("/api/location/geocode")
async def geocode_street(payload: GeocodeRequest, request: Request):
    """One user-triggered address lookup; it is not autocomplete or bulk geocoding."""
    global GEOCODE_LAST_REQUEST
    # Ask for street/cross-street only. Strip a trailing house number if one was entered.
    street_for_lookup = re.sub(r"(?:,?\s*(?:№|N|#)?\s*\d+[A-Za-zА-Яа-я]?)$", "", payload.street_address.strip()).strip(" ,")
    query = ", ".join(part.strip() for part in [street_for_lookup, payload.district, payload.city, "Georgia"] if part.strip())
    cache_key = query.casefold()
    if cache_key in GEOCODE_CACHE:
        return {**GEOCODE_CACHE[cache_key], "cached": True, "attribution": "© OpenStreetMap contributors"}
    async with GEOCODE_LOCK:
        now = time.monotonic()
        wait = 1.05 - (now - GEOCODE_LAST_REQUEST)
        if wait > 0:
            await asyncio.sleep(wait)
        try:
            async with httpx.AsyncClient(timeout=8.0, headers={"User-Agent": settings.geocoder_user_agent}) as client:
                response = await client.get(settings.geocoder_url, params={
                    "q": query, "format": "jsonv2", "limit": 1, "countrycodes": "ge",
                })
                response.raise_for_status()
                rows = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise HTTPException(status_code=502, detail="მისამართის მოძიების სერვისი დროებით მიუწვდომელია") from exc
        finally:
            GEOCODE_LAST_REQUEST = time.monotonic()
    if not rows:
        raise HTTPException(status_code=404, detail="ეს მისამართი OpenStreetMap-ის მონაცემებში ვერ მოიძებნა. გადაამოწმე ქუჩის სახელი და ქალაქი.")
    row = rows[0]
    result = {
        "latitude": float(row["lat"]), "longitude": float(row["lon"]),
        "display_name": str(row.get("display_name", query))[:300],
        "source": "OpenStreetMap Nominatim",
        "attribution": "© OpenStreetMap contributors",
    }
    GEOCODE_CACHE[cache_key] = result
    return {**result, "cached": False}


@app.get("/api/stores/nearby")
async def get_nearby_stores(radius_km: float = Query(default=5, ge=1, le=20), request: Request = None):
    profile = _session(request)["profile"]
    latitude, longitude = profile.get("latitude"), profile.get("longitude")
    if latitude is None or longitude is None:
        raise HTTPException(status_code=400, detail="ჯერ მიუთითე ქუჩის მისამართი ან ჩართე ბრაუზერის გეოლოკაცია")
    if settings.overpass_url and profile.get("consent_to_query_external_map"):
        try:
            results = await find_osm_shops(
                float(latitude), float(longitude), radius_km,
                settings.overpass_url, settings.overpass_user_agent,
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail="რუკის მაღაზიების წყარო დროებით მიუწვდომელია; სცადე მოგვიანებით.") from exc
        return {
            "results": results, "radius_km": radius_km,
            "location": {"city": profile.get("location"), "district": profile.get("district")},
            "data_quality": "openstreetmap_mapped_place",
            "notice": "ეს ადგილები OpenStreetMap-ის რუკაზეა მონიშნული; მათი მუშაობა, მარაგი და ფასები დადასტურებული არ არის. წყარო: © OpenStreetMap contributors.",
            "attribution": "© OpenStreetMap contributors",
        }
    results = find_nearby_stores(float(latitude), float(longitude), radius_km)
    return {
        "results": results, "radius_km": radius_km,
        "location": {"city": profile.get("location"), "district": profile.get("district")},
        "data_quality": "synthetic_demo_location",
        "notice": "ეს არის სატესტო წერტილები და არა მაღაზიების რეალური მისამართები ან დადასტურებული სამუშაო ფილიალები. Live OSM Places წყარო გამორთულია ან მასზე თანხმობა არ არის გაცემული.",
    }


@app.get("/api/products/nearby")
async def get_nearby_products(query: str = Query(min_length=1, max_length=100), radius_km: float = Query(default=5, ge=1, le=20), request: Request = None):
    profile = _session(request)["profile"]
    latitude, longitude = profile.get("latitude"), profile.get("longitude")
    if latitude is None or longitude is None:
        raise HTTPException(status_code=400, detail="ახლომდებარე პროდუქტებისთვის ჯერ მიუთითე ლოკაცია")
    return {
        "results": search_nearby_products(query, float(latitude), float(longitude), radius_km),
        "radius_km": radius_km, "data_quality": "synthetic_demo",
        "notice": "ფასები და ფილიალების წერტილები დემოა და არა live შეთავაზებები.",
    }


@app.post("/api/cart/quote")
async def quote_selected_cart(payload: CheckoutPreviewRequest, request: Request):
    """Re-optimize only the selected cart lines, including their own delivery fees."""
    state = _session(request)
    requested = [item.model_dump() for item in payload.items]
    if payload.store_id:
        for item in requested:
            item["store_id"] = payload.store_id
    basket = optimize_basket(requested)
    if len(basket["items"]) != len(requested):
        raise HTTPException(status_code=422, detail="მონიშნული პროდუქტებიდან ერთი ან მეტი ვერ მოიძებნა ან შეთავაზება მიუწვდომელია")
    violations = evaluate_cart(basket["items"], basket["total_gel"], state["policy"])
    if violations:
        raise HTTPException(status_code=422, detail={"message": "მონიშნული კალათა აღემატება შესყიდვის უფლებამოსილებას", "violations": violations})
    return {"basket": basket, "data_quality": "synthetic_demo", "selection_count": len(requested)}


@app.post("/api/checkout/preview")
async def checkout_preview(payload: CheckoutPreviewRequest, request: Request):
    state = _session(request)
    requested = [item.model_dump() for item in payload.items]
    if payload.store_id:
        for item in requested:
            item["store_id"] = payload.store_id
    basket = optimize_basket(requested)
    if len(basket["items"]) != len(requested):
        raise HTTPException(status_code=422, detail="ერთი ან მეტი პროდუქტი ვერ მოიძებნა ან არჩეულ მაღაზიაში არ არის ხელმისაწვდომი")
    violations = evaluate_cart(basket["items"], basket["total_gel"], state["policy"])
    if violations:
        db.audit(settings.database_path, "checkout_blocked", _session_hash(request), {"violations": violations})
        raise HTTPException(status_code=422, detail={"message": "შესყიდვა დაბლოკილია პოლიტიკის მიერ", "violations": violations})

    checkout_id = "chk_" + secrets.token_urlsafe(16)
    expires_at = int(time.time()) + 300
    core = _cart_core(basket)
    checkout = {
        "checkout_id": checkout_id,
        "session_hash": _session_hash(request),
        "items": basket["items"],
        "stores": basket["stores"],
        "subtotal_gel": basket["subtotal_gel"],
        "delivery_fee_gel": basket["delivery_fee_gel"],
        "total_gel": basket["total_gel"],
        "cart_hash": hash_payload(core),
        "policy": dict(state["policy"]),
        "expires_at": expires_at,
        "status": "pending_user_approval",
    }
    checkout["checkout_mandate"] = create_checkout_mandate(checkout, settings.app_secret)
    ACTIVE_CHECKOUTS[checkout_id] = checkout
    state["checkout_ids"].append(checkout_id)
    db.audit(settings.database_path, "checkout_preview_created", _session_hash(request), {
        "checkout_id": checkout_id, "cart_hash": checkout["cart_hash"], "total_gel": checkout["total_gel"],
        "line_count": len(checkout["items"]),
    })
    return {
        "checkout_id": checkout_id,
        "items": checkout["items"],
        "stores": checkout["stores"],
        "subtotal_gel": checkout["subtotal_gel"],
        "delivery_fee_gel": checkout["delivery_fee_gel"],
        "total_gel": checkout["total_gel"],
        "expires_at": expires_at,
        "status": checkout["status"],
        "mandate": checkout["checkout_mandate"]["payload"],
        "mandate_signature": checkout["checkout_mandate"]["signature"],
        "require_human_approval": True,
        "wallet": db.get_wallet(settings.database_path, _session_hash(request)),
    }


@app.post("/api/checkout/approve")
async def approve_checkout(payload: ApproveRequest, request: Request):
    state = _session(request)
    checkout = ACTIVE_CHECKOUTS.get(payload.checkout_id)
    if not checkout or checkout["session_hash"] != _session_hash(request):
        raise HTTPException(status_code=404, detail="Checkout ვერ მოიძებნა")
    if not payload.confirmed:
        checkout["status"] = "rejected_by_user"
        db.audit(settings.database_path, "checkout_rejected", _session_hash(request), {"checkout_id": payload.checkout_id})
        return {"ok": True, "status": checkout["status"]}
    if checkout["status"] != "pending_user_approval":
        raise HTTPException(status_code=409, detail="ეს checkout უკვე გამოყენებულია ან დასრულებულია")
    if checkout["expires_at"] < int(time.time()):
        checkout["status"] = "expired"
        raise HTTPException(status_code=410, detail="თანხმობის დრო ამოიწურა; მოამზადე ახალი კალათა")

    # Rebuild the cart from the server catalog and current prices. Never trust values sent by the browser/LLM.
    requested = [
        {"canonical_id": item["canonical_id"], "quantity": item["quantity"], "store_id": item["store_id"]}
        for item in checkout["items"]
    ]
    current_basket = optimize_basket(requested)
    if hash_payload(_cart_core(current_basket)) != checkout["cart_hash"]:
        checkout["status"] = "cart_changed"
        raise HTTPException(status_code=409, detail="ფასი ან კალათა შეიცვალა. საჭიროა ახალი დადასტურება.")
    violations = evaluate_cart(current_basket["items"], current_basket["total_gel"], state["policy"])
    if violations:
        checkout["status"] = "blocked_by_policy"
        raise HTTPException(status_code=422, detail={"message": "მიმდინარე პოლიტიკის მიხედვით შეკვეთა აღარ დაიშვება", "violations": violations})
    if not verify_signature(checkout["checkout_mandate"]["payload"], checkout["checkout_mandate"]["signature"], settings.app_secret):
        checkout["status"] = "invalid_mandate"
        raise HTTPException(status_code=403, detail="Checkout mandate-ის ხელმოწერა არასწორია")

    checkout["status"] = "approved_by_user"
    checkout["approved_at"] = int(time.time())
    checkout["approval_token"] = _make_approval_token(checkout)
    provider_name = "mock_sandbox" if settings.payment_provider == "mock_sandbox" else "tbc_checkout_sandbox"
    checkout["payment_mandate"] = create_payment_mandate(checkout, settings.app_secret, provider_name)
    db.audit(settings.database_path, "checkout_user_approved", _session_hash(request), {
        "checkout_id": payload.checkout_id, "cart_hash": checkout["cart_hash"], "total_gel": checkout["total_gel"],
    })
    return {
        "ok": True,
        "status": checkout["status"],
        "approval_token": checkout["approval_token"],
        "payment_mandate": checkout["payment_mandate"]["payload"],
        "payment_mandate_signature": checkout["payment_mandate"]["signature"],
        "expires_at": checkout["expires_at"],
    }


@app.post("/api/checkout/pay")
async def pay_checkout(payload: PayRequest, request: Request):
    state = _session(request)
    checkout_id = payload.checkout_id
    approval_token = payload.approval_token
    checkout = ACTIVE_CHECKOUTS.get(checkout_id)
    if not checkout or checkout["session_hash"] != _session_hash(request):
        raise HTTPException(status_code=404, detail="Checkout ვერ მოიძებნა")
    if checkout["status"] != "approved_by_user":
        raise HTTPException(status_code=409, detail="გადახდამდე საჭიროა ახალი, მკაფიო მომხმარებლის თანხმობა")
    if not _verify_approval_token(approval_token, checkout) or not secrets.compare_digest(approval_token, checkout["approval_token"]):
        raise HTTPException(status_code=403, detail="თანხმობის token არასწორია ან ვადაგასულია")
    if approval_token in state["consumed_approval_tokens"]:
        raise HTTPException(status_code=409, detail="ეს თანხმობა უკვე გამოყენებულია")
    # Reprice again immediately before the external payment request. A stale approval cannot authorize a changed cart.
    requested = [
        {"canonical_id": item["canonical_id"], "quantity": item["quantity"], "store_id": item["store_id"]}
        for item in checkout["items"]
    ]
    current_basket = optimize_basket(requested)
    if hash_payload(_cart_core(current_basket)) != checkout["cart_hash"]:
        checkout["status"] = "cart_changed"
        db.audit(settings.database_path, "payment_blocked_cart_changed", _session_hash(request), {"checkout_id": checkout_id})
        raise HTTPException(status_code=409, detail="თანხმობის შემდეგ ფასი ან ხელმისაწვდომობა შეიცვალა. მოამზადე ახალი კალათა და დაადასტურე თავიდან.")
    if not verify_signature(checkout["payment_mandate"]["payload"], checkout["payment_mandate"]["signature"], settings.app_secret):
        raise HTTPException(status_code=403, detail="Payment mandate-ის ხელმოწერა არასწორია")
    # Final independent policy verification. The model has no ability to reach this endpoint or provider.
    violations = evaluate_cart(checkout["items"], checkout["total_gel"], state["policy"])
    if violations:
        raise HTTPException(status_code=422, detail={"message": "შესყიდვა დაბლოკილია პოლიტიკის მიერ", "violations": violations})

    try:
        provider = get_payment_provider()
    except PaymentConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    # Lock the checkout before the external call. An ambiguous timeout must never be blindly retried.
    checkout["status"] = "payment_in_progress"
    wallet_charge = None
    if provider.name == "mock_sandbox":
        wallet_charge = db.charge_wallet(
            settings.database_path, _session_hash(request), int(round(checkout["total_gel"] * 100)),
            f"სატესტო შეკვეთის გადახდა {checkout_id}",
        )
        if wallet_charge is None:
            checkout["status"] = "approved_by_user"
            raise HTTPException(status_code=402, detail="საფულის ბალანსი არასაკმარისია. დაამატე სატესტო კრედიტი და ხელახლა სცადე.")
    db.audit(settings.database_path, "payment_attempt_started", _session_hash(request), {
        "checkout_id": checkout_id, "provider": provider.name, "cart_hash": checkout["cart_hash"],
    })
    try:
        payment = await provider.create_payment(checkout["total_gel"], checkout_id, "Georgian Shopping Agent demo order")
    except Exception as exc:
        if wallet_charge is not None:
            db.refund_wallet_charge(settings.database_path, _session_hash(request), int(round(checkout["total_gel"] * 100)), "გადახდის შეცდომის გამო სატესტო ბალანსის აღდგენა")
        checkout["status"] = "payment_unknown"
        db.audit(settings.database_path, "payment_status_unknown", _session_hash(request), {
            "checkout_id": checkout_id, "provider": provider.name,
        })
        raise HTTPException(status_code=502, detail="გადახდის პასუხი გაურკვეველია. უსაფრთხოების მიზნით განმეორებით გადახდას ვბლოკავთ; საჭიროა პროვაიდერის სტატუსის შემოწმება.") from exc

    state["consumed_approval_tokens"].add(approval_token)
    checkout["status"] = "payment_simulated" if payment["status"] == "SIMULATED_SUCCESS" else "payment_pending"
    wallet_after = db.get_wallet(settings.database_path, _session_hash(request)) if wallet_charge is not None else None
    order_id = "ord_" + secrets.token_urlsafe(12)
    order_payload = {
        "checkout_id": checkout_id,
        "items": checkout["items"],
        "stores": checkout["stores"],
        "total_gel": checkout["total_gel"],
        "cart_hash": checkout["cart_hash"],
        "payment": payment,
        "wallet_after": wallet_after,
        "checkout_mandate": checkout["checkout_mandate"],
        "payment_mandate": checkout["payment_mandate"],
        "checkout_status": checkout["status"],
        "post_purchase": "refunds_and_disputes_require_manual_merchant/bank_handling",
    }
    db.save_order(settings.database_path, {
        "id": order_id,
        "checkout_id": checkout_id,
        "session_hash": _session_hash(request),
        "payload": order_payload,
        "status": checkout["status"],
    })
    db.audit(settings.database_path, "sandbox_payment_created", _session_hash(request), {
        "payment_provider": payment["provider"], "payment_id": payment["payment_id"], "payment_status": payment["status"],
        "total_gel": checkout["total_gel"],
    }, order_id=order_id)

    # Remove only the purchased lines after a confirmed successful payment.
    # Unselected draft-cart items must remain available to the customer.
    session_hash = _session_hash(request)
    if payment["status"] == "SIMULATED_SUCCESS":
        purchased_ids = {item["canonical_id"] for item in checkout["items"]}
        remaining_cart = [item for item in db.get_cart(settings.database_path, session_hash)
                          if item["canonical_id"] not in purchased_ids]
        db.set_cart(settings.database_path, session_hash, remaining_cart)
        _invalidate_checkouts(session_hash, "another_order_completed")
        db.audit(settings.database_path, "purchased_cart_lines_removed", session_hash, {
            "purchased_line_count": len(purchased_ids), "remaining_line_count": len(remaining_cart),
        }, order_id=order_id)
    else:
        remaining_cart = db.get_cart(settings.database_path, session_hash)
    remaining_basket = optimize_basket(remaining_cart) if remaining_cart else {
        "items": [], "stores": [], "subtotal_gel": 0, "delivery_fee_gel": 0, "total_gel": 0,
    }
    return {
        "ok": True,
        "order_id": order_id,
        "status": checkout["status"],
        "payment": payment,
        "wallet": wallet_after,
        "cart_items": remaining_cart,
        "cart_basket": remaining_basket,
        "message": payment["message"],
    }


@app.get("/api/orders")
async def get_orders(request: Request):
    rows = db.list_orders(settings.database_path, _session_hash(request))
    return [{
        "id": row["id"], "status": row["status"], "created_at": row["created_at"],
        "items": row["payload"]["items"], "total_gel": row["payload"]["total_gel"],
        "payment": row["payload"]["payment"],
    } for row in rows]


@app.post("/api/orders/{order_id}/issues")
async def create_issue(order_id: str, payload: IssueRequest, request: Request):
    order = db.get_order(settings.database_path, order_id, _session_hash(request))
    if not order:
        raise HTTPException(status_code=404, detail="შეკვეთა ვერ მოიძებნა")
    issue_id = "iss_" + secrets.token_urlsafe(10)
    db.add_issue(settings.database_path, {
        "id": issue_id, "order_id": order_id, "issue_type": payload.issue_type,
        "note": payload.note.strip(),
    })
    db.audit(settings.database_path, "post_purchase_issue_opened", _session_hash(request), {
        "issue_id": issue_id, "issue_type": payload.issue_type,
    }, order_id=order_id)
    return {
        "ok": True,
        "issue_id": issue_id,
        "status": "OPEN_REQUEST_ONLY",
        "message": "მოთხოვნა დაფიქსირდა. თანხის დაბრუნება ავტომატურად არ შესრულებულა; საჭიროა მაღაზიის/გადახდის პროვაიდერის განხილვა.",
    }


@app.get("/api/orders/{order_id}/issues")
async def get_order_issues(order_id: str, request: Request):
    order = db.get_order(settings.database_path, order_id, _session_hash(request))
    if not order:
        raise HTTPException(status_code=404, detail="შეკვეთა ვერ მოიძებნა")
    return db.list_issues(settings.database_path, order_id)


@app.get("/api/retailers")
async def retailers_directory(
    search: str | None = Query(default=None, max_length=100),
    city: str | None = Query(default=None, max_length=80),
    category: str | None = Query(default=None, max_length=80),
):
    """Return the seed nationwide retailer discovery directory, not live price coverage."""
    return {
        "overview": retailer_overview(),
        "retailers": list_retailers(search=search, city=city, category=category),
    }


@app.get("/api/retailers/overview")
async def retailers_directory_overview():
    return retailer_overview()


@app.get("/api/demo/catalog")
async def demo_catalog():
    return {
        "data_quality": "synthetic_demo",
        "notice": "ფასები და მარაგები სატესტო მონაცემებია და არ ასახავს რეალურ მაღაზიებს.",
        "products": PRODUCTS,
        "stores": STORES,
    }
