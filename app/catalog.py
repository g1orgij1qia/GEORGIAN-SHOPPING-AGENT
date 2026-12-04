from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from decimal import Decimal
from functools import lru_cache
from typing import Any


# Synthetic prices and offers for the hackathon demo. These are NOT live retailer prices.
STORES: dict[str, dict[str, Any]] = {
    "carrefour_demo": {"name": "Carrefour · DEMO", "delivery_fee": 5.90, "coverage": "თბილისი · სატესტო მიწოდების ზონა"},
    "nikora_demo": {"name": "ნიკორა · DEMO", "delivery_fee": 4.90, "coverage": "თბილისი · სატესტო მიწოდების ზონა"},
    "agrohub_demo": {"name": "აგროჰაბი · DEMO", "delivery_fee": 7.50, "coverage": "თბილისი · სატესტო მიწოდების ზონა"},
    "spar_demo": {"name": "სპარი · DEMO", "delivery_fee": 5.50, "coverage": "თბილისი · სატესტო მიწოდების ზონა"},
}

PRODUCTS: list[dict[str, Any]] = [
    {"canonical_id":"oats", "name":"შვრიის ფანტელი", "aliases":["oats","შვრია"], "category":"grains", "unit":"500 გ შეფუთვა", "nutrition_kcal":370, "offers":{"carrefour_demo":5.20,"nikora_demo":5.50,"agrohub_demo":6.10,"spar_demo":5.35}},
    {"canonical_id":"milk", "name":"რძე 1 ლ", "aliases":["milk","რძე"], "category":"dairy", "unit":"1 ლ ბოთლი", "nutrition_kcal":61, "offers":{"carrefour_demo":4.10,"nikora_demo":4.35,"agrohub_demo":4.60,"spar_demo":4.20}},
    {"canonical_id":"banana", "name":"ბანანი", "aliases":["banana","ბანანი"], "category":"produce", "unit":"1 კგ", "nutrition_kcal":89, "offers":{"carrefour_demo":5.90,"nikora_demo":6.20,"agrohub_demo":6.80,"spar_demo":5.75}},
    {"canonical_id":"eggs", "name":"კვერცხი", "aliases":["eggs","კვერცხი"], "category":"dairy", "unit":"10 ცალი", "nutrition_kcal":143, "offers":{"carrefour_demo":6.80,"nikora_demo":6.50,"agrohub_demo":7.40,"spar_demo":6.95}},
    {"canonical_id":"tomato", "name":"პომიდორი", "aliases":["tomato","tomatoes","პომიდორი"], "category":"produce", "unit":"1 კგ", "nutrition_kcal":18, "offers":{"carrefour_demo":5.80,"nikora_demo":5.40,"agrohub_demo":6.20,"spar_demo":5.95}},
    {"canonical_id":"bread", "name":"პური", "aliases":["bread","პური"], "category":"bakery", "unit":"1 ცალი", "nutrition_kcal":265, "offers":{"carrefour_demo":2.20,"nikora_demo":2.00,"agrohub_demo":2.60,"spar_demo":2.15}},
    {"canonical_id":"chicken", "name":"ქათმის ფილე", "aliases":["chicken","chicken breast","ქათამი","ქათმის ფილე"], "category":"meat", "unit":"1 კგ", "nutrition_kcal":165, "offers":{"carrefour_demo":17.90,"nikora_demo":18.50,"agrohub_demo":19.90,"spar_demo":18.20}},
    {"canonical_id":"rice", "name":"ბრინჯი", "aliases":["rice","ბრინჯი"], "category":"grains", "unit":"1 კგ შეფუთვა", "nutrition_kcal":130, "offers":{"carrefour_demo":5.50,"nikora_demo":5.90,"agrohub_demo":6.30,"spar_demo":5.65}},
    {"canonical_id":"carrot", "name":"სტაფილო", "aliases":["carrot","სტაფილო"], "category":"produce", "unit":"1 კგ", "nutrition_kcal":41, "offers":{"carrefour_demo":2.80,"nikora_demo":2.60,"agrohub_demo":3.10,"spar_demo":2.95}},
    {"canonical_id":"onion", "name":"ხახვი", "aliases":["onion","ხახვი"], "category":"produce", "unit":"1 კგ", "nutrition_kcal":40, "offers":{"carrefour_demo":2.50,"nikora_demo":2.30,"agrohub_demo":2.90,"spar_demo":2.60}},
    {"canonical_id":"beans", "name":"ლობიო (მშრალი) ", "aliases":["beans","ლობიო"], "category":"legumes", "unit":"1 კგ შეფუთვა", "nutrition_kcal":333, "offers":{"carrefour_demo":7.20,"nikora_demo":6.90,"agrohub_demo":7.80,"spar_demo":7.10}},
    {"canonical_id":"buckwheat", "name":"წიწიბურა", "aliases":["buckwheat","წიწიბურა"], "category":"grains", "unit":"800 გ შეფუთვა", "nutrition_kcal":343, "offers":{"carrefour_demo":5.70,"nikora_demo":5.40,"agrohub_demo":6.20,"spar_demo":5.80}},
    {"canonical_id":"cucumber", "name":"კიტრი", "aliases":["cucumber","კიტრი"], "category":"produce", "unit":"1 კგ", "nutrition_kcal":15, "offers":{"carrefour_demo":4.50,"nikora_demo":4.10,"agrohub_demo":4.90,"spar_demo":4.60}},
    {"canonical_id":"cheese", "name":"იმერული ყველი", "aliases":["cheese","ყველი","იმერული ყველი"], "category":"dairy", "unit":"500 გ შეფუთვა", "nutrition_kcal":300, "offers":{"carrefour_demo":10.90,"nikora_demo":10.50,"agrohub_demo":11.80,"spar_demo":11.20}},
    {"canonical_id":"lentils", "name":"ოსპი", "aliases":["lentils","ოსპი"], "category":"legumes", "unit":"500 გ შეფუთვა", "nutrition_kcal":116, "offers":{"carrefour_demo":5.90,"nikora_demo":5.60,"agrohub_demo":6.40,"spar_demo":6.10}},
    {"canonical_id":"potato", "name":"კარტოფილი", "aliases":["potato","potatoes","კარტოფილი"], "category":"produce", "unit":"1 კგ", "nutrition_kcal":77, "offers":{"carrefour_demo":2.80,"nikora_demo":2.50,"agrohub_demo":3.00,"spar_demo":2.70}},
    {"canonical_id":"olive_oil", "name":"ზეთისხილის ზეთი", "aliases":["olive oil","ზეთი"], "category":"pantry", "unit":"500 მლ ბოთლი", "nutrition_kcal":884, "offers":{"carrefour_demo":16.90,"nikora_demo":17.50,"agrohub_demo":18.90,"spar_demo":17.20}},
    {"canonical_id":"minced_meat", "name":"შერეული ფარში", "aliases":["ფარში","ხორცის ფარში","minced meat","ground meat"], "category":"meat", "unit":"500 გ შეფუთვა", "nutrition_kcal":250, "offers":{"carrefour_demo":9.20,"nikora_demo":8.90,"agrohub_demo":10.50,"spar_demo":9.60}},
    {"canonical_id":"flour", "name":"ხორბლის ფქვილი", "aliases":["ფქვილი","flour"], "category":"grains", "unit":"1 კგ შეფუთვა", "nutrition_kcal":364, "offers":{"carrefour_demo":2.90,"nikora_demo":2.70,"agrohub_demo":3.40,"spar_demo":3.00}},
    {"canonical_id":"eggplant", "name":"ბადრიჯანი", "aliases":["eggplant","ბადრიჯანი"], "category":"produce", "unit":"1 კგ", "nutrition_kcal":25, "offers":{"carrefour_demo":4.40,"nikora_demo":4.20,"agrohub_demo":4.90,"spar_demo":4.50}},
    {"canonical_id":"walnuts", "name":"ნიგოზი", "aliases":["walnuts","კაკალი","ნიგოზი"], "category":"pantry", "unit":"200 გ შეფუთვა", "nutrition_kcal":654, "offers":{"carrefour_demo":5.20,"nikora_demo":5.00,"agrohub_demo":5.80,"spar_demo":5.30}},
    {"canonical_id":"corn_flour", "name":"სიმინდის ფქვილი", "aliases":["corn flour","სიმინდის ფქვილი"], "category":"grains", "unit":"500 გ შეფუთვა", "nutrition_kcal":365, "offers":{"carrefour_demo":3.20,"nikora_demo":3.00,"agrohub_demo":3.70,"spar_demo":3.30}},
    {"canonical_id":"garlic", "name":"ნიორი", "aliases":["garlic","ნიორი"], "category":"produce", "unit":"100 გ", "nutrition_kcal":149, "offers":{"carrefour_demo":1.70,"nikora_demo":1.50,"agrohub_demo":1.90,"spar_demo":1.60}},
    {"canonical_id":"herbs", "name":"ქინძი და ოხრახუში", "aliases":["მწვანილი","ქინძი","ოხრახუში","herbs","cilantro"], "category":"produce", "unit":"1 კონა", "nutrition_kcal":30, "offers":{"carrefour_demo":1.80,"nikora_demo":1.50,"agrohub_demo":2.20,"spar_demo":1.70}},
    {"canonical_id":"sunflower_oil", "name":"მზესუმზირის ზეთი", "aliases":["sunflower oil","მზესუმზირის ზეთი"], "category":"pantry", "unit":"1 ლ ბოთლი", "nutrition_kcal":884, "offers":{"carrefour_demo":6.30,"nikora_demo":5.90,"agrohub_demo":6.80,"spar_demo":6.20}},
    {"canonical_id":"spice_mix", "name":"ქართული სანელებლების ნარევი", "aliases":["სუნელი","ხმელი სუნელი","spice mix"], "category":"pantry", "unit":"50 გ შეფუთვა", "nutrition_kcal":250, "offers":{"carrefour_demo":2.50,"nikora_demo":2.30,"agrohub_demo":2.90,"spar_demo":2.60}},
    {"canonical_id":"dry_beans_500g", "name":"ლობიო (მშრალი)", "aliases":["dry beans","წითელი ლობიო"], "category":"legumes", "unit":"500 გ შეფუთვა", "nutrition_kcal":333, "offers":{"carrefour_demo":3.90,"nikora_demo":3.60,"agrohub_demo":4.30,"spar_demo":3.80}},
]

_BY_ID = {p["canonical_id"]: p for p in PRODUCTS}


def _safe_text(value: Any, limit: int = 100) -> str:
    text = unicodedata.normalize("NFKC", str(value))
    text = re.sub(r"[\u0000-\u001f\u007f-\u009f\u200b-\u200f\ufeff]", "", text)
    text = re.sub(r"<[^>]*>", "", text)
    return " ".join(text.split())[:limit]


def product_by_id(canonical_id: str) -> dict[str, Any] | None:
    return _BY_ID.get(canonical_id)


def search_products(query: str, category: str | None = None, limit: int = 8) -> list[dict[str, Any]]:
    q = _safe_text(query, 100).casefold()
    matches: list[tuple[int, dict[str, Any]]] = []
    for product in PRODUCTS:
        if category and product["category"] != category:
            continue
        terms = [product["name"], *product["aliases"], product["canonical_id"]]
        score = 0
        for term in terms:
            term = term.casefold()
            if q and q == term:
                score = max(score, 10)
            elif q and q in term or term in q:
                score = max(score, 5)
        if score:
            matches.append((score, product))
    matches.sort(key=lambda x: (-x[0], x[1]["name"]))
    output = []
    for _, product in matches[: max(1, min(limit, 20))]:
        offers = [
            {"store_id": sid, "store": STORES[sid]["name"], "price_gel": round(price, 2), "delivery_fee_gel": STORES[sid]["delivery_fee"]}
            for sid, price in product["offers"].items()
        ]
        offers.sort(key=lambda x: x["price_gel"])
        output.append({
            "canonical_id": product["canonical_id"],
            "name": _safe_text(product["name"]),
            "category": product["category"],
            "unit": product["unit"],
            "lowest_price_gel": offers[0]["price_gel"],
            "lowest_store": offers[0]["store"],
            "offers": offers,
            "data_quality": "synthetic_demo",
        })
    return output


def _build_line(product: dict[str, Any], store_id: str, quantity: int) -> dict[str, Any]:
    price = Decimal(str(product["offers"][store_id])).quantize(Decimal("0.01"))
    subtotal = (price * quantity).quantize(Decimal("0.01"))
    return {
        "canonical_id": product["canonical_id"],
        "name": _safe_text(product["name"]),
        "category": product["category"],
        "unit": product["unit"],
        "quantity": quantity,
        "store_id": store_id,
        "store": STORES[store_id]["name"],
        "unit_price_gel": float(price),
        "line_total_gel": float(subtotal),
    }


def optimize_basket(requested_items: list[dict[str, Any]], preferred_store: str | None = None) -> dict[str, Any]:
    """Find lowest basket total including each distinct store's delivery fee."""
    normalized: list[tuple[dict[str, Any], int, list[str]]] = []
    for item in requested_items:
        product = _BY_ID.get(str(item.get("canonical_id", "")))
        quantity = int(item.get("quantity", 1))
        if not product or quantity < 1 or quantity > 30:
            continue
        available = list(product["offers"].keys())
        if item.get("store_id"):
            available = [sid for sid in available if sid == item["store_id"]]
        elif preferred_store:
            available = [sid for sid in available if sid == preferred_store]
        if available:
            normalized.append((product, quantity, available))
    if not normalized:
        return {"items": [], "total_gel": 0.0, "subtotal_gel": 0.0, "delivery_fee_gel": 0.0, "stores": [], "unavailable": []}

    # Dynamic programming over the small set of store IDs; state key is stores already used.
    store_ids = list(STORES.keys())
    bits = {sid: 1 << i for i, sid in enumerate(store_ids)}
    states: dict[int, tuple[Decimal, list[tuple[dict[str, Any], str, int]]]] = {0: (Decimal("0"), [])}
    for product, quantity, available in normalized:
        next_states: dict[int, tuple[Decimal, list[tuple[dict[str, Any], str, int]]]] = {}
        for mask, (cost, chosen) in states.items():
            for sid in available:
                new_mask = mask | bits[sid]
                new_cost = cost + Decimal(str(product["offers"][sid])) * quantity
                old = next_states.get(new_mask)
                if old is None or new_cost < old[0]:
                    next_states[new_mask] = (new_cost, chosen + [(product, sid, quantity)])
        states = next_states

    best_mask = None
    best_cost = None
    best_chosen = []
    for mask, (subtotal, chosen) in states.items():
        delivery = sum((Decimal(str(STORES[sid]["delivery_fee"])) for sid in store_ids if mask & bits[sid]), Decimal("0"))
        total = subtotal + delivery
        if best_cost is None or total < best_cost:
            best_mask, best_cost, best_chosen = mask, total, chosen

    best_items = [_build_line(product, sid, qty) for product, sid, qty in best_chosen]
    best_store_ids = [sid for sid in store_ids if best_mask and best_mask & bits[sid]]
    subtotal = sum((Decimal(str(x["line_total_gel"])) for x in best_items), Decimal("0"))
    delivery = sum((Decimal(str(STORES[sid]["delivery_fee"])) for sid in best_store_ids), Decimal("0"))

    # Single-retailer alternatives are useful for a fair whole-basket comparison.
    single_store_options = []
    for sid in store_ids:
        if all(sid in product["offers"] for product, _, _ in normalized):
            rows = [_build_line(product, sid, qty) for product, qty, _ in normalized]
            sub = sum((Decimal(str(x["line_total_gel"])) for x in rows), Decimal("0"))
            fee = Decimal(str(STORES[sid]["delivery_fee"]))
            single_store_options.append({
                "store_id": sid,
                "store": STORES[sid]["name"],
                "items": rows,
                "subtotal_gel": float(sub),
                "delivery_fee_gel": float(fee),
                "total_gel": float(sub + fee),
            })
    single_store_options.sort(key=lambda x: x["total_gel"])

    return {
        "items": best_items,
        "stores": [{"store_id": sid, **STORES[sid]} for sid in best_store_ids],
        "subtotal_gel": float(subtotal.quantize(Decimal("0.01"))),
        "delivery_fee_gel": float(delivery.quantize(Decimal("0.01"))),
        "total_gel": float((subtotal + delivery).quantize(Decimal("0.01"))),
        "single_store_options": single_store_options,
        "savings_vs_best_single_store_gel": round((single_store_options[0]["total_gel"] - float(subtotal + delivery)), 2) if single_store_options else 0.0,
        "data_quality": "synthetic_demo",
    }

# Synthetic branch pins used only to demonstrate distance-aware discovery.
# They are intentionally labelled as DEMO and do not claim to be real retailer locations.
DEMO_BRANCHES: list[dict[str, Any]] = [
    {"branch_id": "carrefour_saburtalo_demo", "store_id": "carrefour_demo", "name": "Carrefour · DEMO ლოკაცია — საბურთალო", "city": "თბილისი", "district": "საბურთალო", "latitude": 41.7278, "longitude": 44.7681},
    {"branch_id": "carrefour_vake_demo", "store_id": "carrefour_demo", "name": "Carrefour · DEMO ლოკაცია — ვაკე", "city": "თბილისი", "district": "ვაკე", "latitude": 41.7162, "longitude": 44.7713},
    {"branch_id": "nikora_vera_demo", "store_id": "nikora_demo", "name": "ნიკორა · DEMO ლოკაცია — ვერა", "city": "თბილისი", "district": "ვერა", "latitude": 41.7046, "longitude": 44.7902},
    {"branch_id": "nikora_didube_demo", "store_id": "nikora_demo", "name": "ნიკორა · DEMO ლოკაცია — დიდუბე", "city": "თბილისი", "district": "დიდუბე", "latitude": 41.7498, "longitude": 44.7783},
    {"branch_id": "agrohub_vake_demo", "store_id": "agrohub_demo", "name": "აგროჰაბი · DEMO ლოკაცია — ვაკე", "city": "თბილისი", "district": "ვაკე", "latitude": 41.7072, "longitude": 44.7501},
    {"branch_id": "agrohub_isani_demo", "store_id": "agrohub_demo", "name": "აგროჰაბი · DEMO ლოკაცია — ისანი", "city": "თბილისი", "district": "ისანი", "latitude": 41.6888, "longitude": 44.8301},
    {"branch_id": "spar_gldani_demo", "store_id": "spar_demo", "name": "სპარი · DEMO ლოკაცია — გლდანი", "city": "თბილისი", "district": "გლდანი", "latitude": 41.7903, "longitude": 44.8102},
    {"branch_id": "spar_mtatsminda_demo", "store_id": "spar_demo", "name": "სპარი · DEMO ლოკაცია — მთაწმინდა", "city": "თბილისი", "district": "მთაწმინდა", "latitude": 41.6968, "longitude": 44.7956},
    {"branch_id": "carrefour_batumi_demo", "store_id": "carrefour_demo", "name": "Carrefour · DEMO ლოკაცია — ბათუმი", "city": "ბათუმი", "district": "ცენტრი", "latitude": 41.6458, "longitude": 41.6410},
    {"branch_id": "nikora_kutaisi_demo", "store_id": "nikora_demo", "name": "ნიკორა · DEMO ლოკაცია — ქუთაისი", "city": "ქუთაისი", "district": "ცენტრი", "latitude": 42.2679, "longitude": 42.6946},
]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    from math import asin, cos, radians, sin, sqrt
    d_lat = radians(lat2 - lat1)
    d_lon = radians(lon2 - lon1)
    a = sin(d_lat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(d_lon / 2) ** 2
    return 6371.0 * 2 * asin(sqrt(a))


def find_nearby_stores(latitude: float, longitude: float, radius_km: float = 5, limit: int = 20) -> list[dict[str, Any]]:
    found = []
    for branch in DEMO_BRANCHES:
        distance = haversine_km(latitude, longitude, branch["latitude"], branch["longitude"])
        if distance <= radius_km:
            found.append({
                **branch,
                "store_name": STORES[branch["store_id"]]["name"],
                "distance_km": round(distance, 2),
                "demo_location": True,
                "data_quality": "synthetic_demo_location",
            })
    found.sort(key=lambda item: item["distance_km"])
    return found[: max(1, min(limit, 50))]


def search_nearby_products(query: str, latitude: float, longitude: float, radius_km: float = 5, limit: int = 8) -> list[dict[str, Any]]:
    branches = find_nearby_stores(latitude, longitude, radius_km)
    by_store: dict[str, dict[str, Any]] = {}
    for branch in branches:
        by_store.setdefault(branch["store_id"], branch)
    if not by_store:
        return []
    products = search_products(query, limit=limit)
    output = []
    for product in products:
        offers = []
        for offer in product["offers"]:
            branch = by_store.get(offer["store_id"])
            if branch:
                offers.append({
                    **offer,
                    "branch_id": branch["branch_id"],
                    "branch_name": branch["name"],
                    "distance_km": branch["distance_km"],
                    "data_quality": "synthetic_demo",
                })
        if offers:
            offers.sort(key=lambda row: (row["price_gel"], row["distance_km"]))
            output.append({**product, "offers": offers, "nearby_best_offer": offers[0], "data_quality": "synthetic_demo"})
    return output
