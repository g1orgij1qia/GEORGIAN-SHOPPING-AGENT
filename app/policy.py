from __future__ import annotations

from typing import Any
from .schemas import FOOD_CATEGORIES, FIXED_BLOCKED_CATEGORIES


DEFAULT_POLICY: dict[str, Any] = {
    "max_cart_total": 120.0,
    "max_item_quantity": 10,
    "max_unit_price": 150.0,
    "allowed_categories": FOOD_CATEGORIES.copy(),
    "blocked_categories": FIXED_BLOCKED_CATEGORIES.copy(),
    "require_human_approval": True,
    "auto_purchase": False,
}


def validate_policy_update(data: dict[str, Any]) -> dict[str, Any]:
    # Security invariants cannot be weakened by UI input or an LLM.
    cleaned = {
        "max_cart_total": round(float(data["max_cart_total"]), 2),
        "max_item_quantity": int(data.get("max_item_quantity", DEFAULT_POLICY["max_item_quantity"])),
        "max_unit_price": round(float(data.get("max_unit_price", DEFAULT_POLICY["max_unit_price"])), 2),
        "allowed_categories": list(dict.fromkeys(data.get("allowed_categories", FOOD_CATEGORIES))),
        "blocked_categories": FIXED_BLOCKED_CATEGORIES.copy(),
        "require_human_approval": True,
        "auto_purchase": False,
    }
    if set(cleaned["allowed_categories"]) - set(FOOD_CATEGORIES):
        raise ValueError("დაშვებული კატეგორიების სიაში აკრძალული ან უცნობი კატეგორიაა")
    if not cleaned["allowed_categories"]:
        raise ValueError("მინიმუმ ერთი დაშვებული კატეგორია უნდა დარჩეს")
    if not (5 <= cleaned["max_cart_total"] <= 3000):
        raise ValueError("კალათის მაქსიმალური თანხა უნდა იყოს 5–3000 GEL")
    if not (1 <= cleaned["max_item_quantity"] <= 30):
        raise ValueError("პროდუქტის მაქსიმალური რაოდენობა უნდა იყოს 1–30")
    if not (1 <= cleaned["max_unit_price"] <= 1000):
        raise ValueError("ერთეულის ფასის ზღვარი უნდა იყოს 1–1000 GEL")
    return cleaned


def evaluate_cart(items: list[dict[str, Any]], total_gel: float, policy: dict[str, Any]) -> list[str]:
    violations: list[str] = []
    if not items:
        violations.append("კალათა ცარიელია")
    if total_gel > float(policy["max_cart_total"]):
        violations.append(f"ჯამი {total_gel:.2f} GEL აღემატება ლიმიტს {policy['max_cart_total']:.2f} GEL")
    for item in items:
        category = item.get("category")
        quantity = int(item.get("quantity", 0))
        unit_price = float(item.get("unit_price_gel", 0))
        if category in FIXED_BLOCKED_CATEGORIES:
            violations.append(f"კატეგორია აკრძალულია: {category}")
        elif category not in policy["allowed_categories"]:
            violations.append(f"კატეგორია არ არის დაშვებული: {category}")
        if quantity < 1 or quantity > int(policy["max_item_quantity"]):
            violations.append(f"რაოდენობა დაშვებულ ზღვარს სცდება: {item.get('name', item.get('canonical_id'))}")
        if unit_price > float(policy["max_unit_price"]):
            violations.append(f"ერთეულის ფასი ლიმიტს აღემატება: {item.get('name', item.get('canonical_id'))}")
    return violations
