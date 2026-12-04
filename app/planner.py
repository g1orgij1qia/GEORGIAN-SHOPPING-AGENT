from __future__ import annotations

import math
from collections import Counter
from itertools import combinations
from typing import Any

from .catalog import optimize_basket, product_by_id


RECIPES: list[dict[str, Any]] = [
    {"id":"oatmeal_banana", "name":"შვრიის ფაფა ბანანით", "meal":"breakfast", "ingredients":{"oats":1,"milk":1,"banana":1}, "kcal_per_serving":360, "tags":["vegetarian"]},
    {"id":"eggs_tomato", "name":"კვერცხი პომიდვრით და პურით", "meal":"breakfast", "ingredients":{"eggs":1,"tomato":1,"bread":1}, "kcal_per_serving":390, "tags":["vegetarian"]},
    {"id":"chicken_rice", "name":"ქათამი ბრინჯით და ბოსტნეულით", "meal":"lunch", "ingredients":{"chicken":1,"rice":1,"carrot":1,"onion":1}, "kcal_per_serving":570, "tags":["high_protein"]},
    {"id":"lobio_stew", "name":"ლობიოს ჩაშუშული", "meal":"lunch", "ingredients":{"beans":1,"tomato":1,"onion":1,"bread":1}, "kcal_per_serving":510, "tags":["vegetarian","vegan"]},
    {"id":"buckwheat_chicken", "name":"წიწიბურა ქათმით", "meal":"dinner", "ingredients":{"buckwheat":1,"chicken":1,"cucumber":1}, "kcal_per_serving":540, "tags":["high_protein"]},
    {"id":"lentil_soup", "name":"ოსპის სუპი", "meal":"dinner", "ingredients":{"lentils":1,"carrot":1,"onion":1,"potato":1}, "kcal_per_serving":430, "tags":["vegetarian","vegan"]},
    {"id":"tomato_cucumber_salad", "name":"პომიდვრისა და კიტრის სალათი ყველით", "meal":"dinner", "ingredients":{"tomato":1,"cucumber":1,"cheese":1,"bread":1}, "kcal_per_serving":420, "tags":["vegetarian"]},
]

BREAKFASTS = [r for r in RECIPES if r["meal"] == "breakfast"]
LUNCHES = [r for r in RECIPES if r["meal"] == "lunch"]
DINNERS = [r for r in RECIPES if r["meal"] == "dinner"]


SUPRA_DISHES = [
    {
        "name": "ხინკალი", "servings": "დაახლოებით 24 ცალი",
        "description": "საშუალოდ 4 ცალი თითო სტუმარზე; შერეული ფარშით, ხახვითა და მწვანილით.",
        "ingredients": {"minced_meat", "flour", "onion", "herbs", "spice_mix"},
    },
    {
        "name": "იმერული ხაჭაპური", "servings": "2 საშუალო ზომის",
        "description": "სუფრისთვის დასაჭრელად; ყველითა და კვერცხით.",
        "ingredients": {"flour", "cheese", "eggs"},
    },
    {
        "name": "ლობიო ქოთანში", "servings": "1 დიდი ქოთანი",
        "description": "ხმელი ლობიოთი, ხახვით, ნიორითა და მწვანილით.",
        "ingredients": {"dry_beans_500g", "onion", "garlic", "herbs", "spice_mix", "bread"},
    },
    {
        "name": "ბადრიჯანი ნიგვზით", "servings": "1 დიდი ლანგარი",
        "description": "ბადრიჯნის რულეტები ნიგვზის გულსართით.",
        "ingredients": {"eggplant", "walnuts", "garlic", "sunflower_oil", "spice_mix"},
    },
    {
        "name": "ქართული სალათი", "servings": "1 დიდი ჯამი",
        "description": "პომიდორი, კიტრი, ხახვი და ახალი მწვანილი.",
        "ingredients": {"tomato", "cucumber", "onion", "herbs"},
    },
    {
        "name": "მჭადი", "servings": "8–10 ცალი",
        "description": "სიმინდის ფქვილით; უხდება ლობიოსა და ყველს.",
        "ingredients": {"corn_flour", "sunflower_oil"},
    },
]


def plan_georgian_supra(
    guests: int = 6,
    budget_gel: float | None = None,
    profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create a Georgian supra plan while excluding explicitly declared dietary risks.

    The recipe/price data are indicative demo data. Allergens are conservatively handled
    by omitting dishes that contain the mapped ingredient; this is not a guarantee against
    cross-contamination and must not be treated as medical advice.
    """
    guests = max(2, min(int(guests), 12))
    profile = profile or {}
    excluded = _excluded(profile)
    available_dishes = [dish for dish in SUPRA_DISHES if not (dish["ingredients"] & excluded)]

    if not available_dishes:
        return {
            "occasion": "ქართული სუფრა", "guest_count": guests, "days": [{"day": 1, "meals": []}],
            "shopping_list": [],
            "basket": {"items": [], "stores": [], "subtotal_gel": 0, "delivery_fee_gel": 0, "total_gel": 0, "data_quality": "synthetic_demo"},
            "budget_gel": budget_gel, "within_budget": True,
            "budget_note": "მითითებული კვებითი შეზღუდვებით უსაფრთხო საბაზისო სუფრის მენიუ ვერ შედგა; საჭიროა მენიუს ხელით გადახედვა.",
            "note": "არ არის სამედიცინო რეკომენდაცია; ინგრედიენტების ჯვარედინი დაბინძურება არ მოწმდება.",
            "data_quality": "synthetic_demo",
        }

    base_quantities = {
        "minced_meat": 2, "flour": 2, "cheese": 2, "eggs": 1,
        "dry_beans_500g": 1, "tomato": 2, "cucumber": 1, "onion": 2,
        "eggplant": 1, "walnuts": 2, "corn_flour": 1, "garlic": 1,
        "herbs": 3, "sunflower_oil": 1, "spice_mix": 1, "bread": 2,
    }

    def build_candidate(dishes: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        used_ids = set().union(*(dish["ingredients"] for dish in dishes))
        shopping = [
            {"canonical_id": product_id, "quantity": math.ceil(qty * guests / 6)}
            for product_id, qty in base_quantities.items()
            if product_id in used_ids and product_id not in excluded
        ]
        return shopping, optimize_basket(shopping)

    candidates: list[tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]] = []
    for count in range(1, len(available_dishes) + 1):
        for subset in combinations(available_dishes, count):
            rows, candidate_basket = build_candidate(list(subset))
            candidates.append((list(subset), rows, candidate_basket))

    full_candidate = next((item for item in candidates if len(item[0]) == len(available_dishes)), None)
    under_budget = [item for item in candidates if budget_gel is not None and item[2]["total_gel"] <= float(budget_gel)]
    if budget_gel is None:
        selected = full_candidate or candidates[-1]
    elif under_budget:
        # Maximize the number of dishes first, preserve main dishes where possible,
        # then choose the least expensive complete basket including delivery.
        main_dishes = {"ხინკალი", "იმერული ხაჭაპური", "ლობიო ქოთანში"}
        selected = max(
            under_budget,
            key=lambda item: (
                len(item[0]),
                sum(1 for dish in item[0] if dish["name"] in main_dishes),
                -float(item[2]["total_gel"]),
            ),
        )
    else:
        selected = min(candidates, key=lambda item: float(item[2]["total_gel"]))

    selected_dishes, shopping_list, basket = selected
    shopping_rows = []
    for row in shopping_list:
        product = product_by_id(row["canonical_id"])
        if product:
            shopping_rows.append({
                **row,
                "name": product["name"].strip(),
                "unit": product["unit"],
                "category": product["category"],
            })
    within_budget = budget_gel is None or basket["total_gel"] <= float(budget_gel)
    picked = []
    for dish in selected_dishes:
        row = {key: value for key, value in dish.items() if key != "ingredients"}
        if row["name"] == "ხინკალი":
            row["servings"] = f"დაახლოებით {4 * guests} ცალი"
        elif row["name"] == "იმერული ხაჭაპური":
            row["servings"] = f"{max(1, math.ceil(2 * guests / 6))} საშუალო ზომის"
        elif row["name"] == "მჭადი":
            row["servings"] = f"დაახლოებით {math.ceil(1.5 * guests)} ცალი"
        else:
            row["servings"] = f"{max(1, math.ceil(guests / 6))} ლანგარი/ქოთანი"
        picked.append(row)
    note = "რაოდენობები საორიენტაციოა; პროდუქტები შეფუთვების ერთეულებითაა დათვლილი. ჯვარედინი დაბინძურება არ მოწმდება."
    if excluded:
        note += " პროფილში მითითებული ალერგენების/შეზღუდვების შემცველი კერძები სიიდან ამოღებულია."
    return {
        "occasion": "ქართული სუფრა",
        "guest_count": guests,
        "days": [{"day": 1, "meals": [{**dish, "meal": "სუფრა"} for dish in picked]}],
        "shopping_list": shopping_rows,
        "basket": basket,
        "budget_gel": round(float(budget_gel), 2) if budget_gel is not None else None,
        "within_budget": within_budget,
        "budget_note": (
            f"ბიუჯეტში სრული მენიუ ვერ ჩაეტია; შევამცირე კერძების რაოდენობა {len(selected_dishes)}/{len(available_dishes)}-მდე, თუმცა ყველაზე მცირე შესაძლო კალათა მაინც {basket['total_gel'] - float(budget_gel):.2f} ₾-ით აჭარბებს ზღვარს."
            if budget_gel is not None and not within_budget else
            f"ბიუჯეტში ჩავატიე {len(selected_dishes)}/{len(available_dishes)} ხელმისაწვდომი კერძი; არჩევანი გაკეთდა კერძების მრავალფეროვნებისა და მთლიანი კალათის ფასის მიხედვით."
            if budget_gel is not None and len(selected_dishes) < len(available_dishes) else
            "სრული მენიუ ბიუჯეტის ზღვარში ჯდება." if budget_gel is not None else
            "ბიუჯეტი მითითებული არ იყო; შერჩეულია სრული საბაზისო სუფრის ვარიანტი."
        ),
        "note": note,
        "data_quality": "synthetic_demo",
    }


def _excluded(profile: dict[str, Any]) -> set[str]:
    words = [*profile.get("allergies", []), *profile.get("avoid", []), profile.get("medical_food_constraints", "")]
    aliases = {
        "რძე": {"milk", "cheese"}, "ლაქტოზა": {"milk", "cheese"}, "რძის": {"milk", "cheese"},
        "ყველი": {"cheese"}, "კვერცხი": {"eggs"}, "კვერცხის": {"eggs"},
        "ნიგვზ": {"walnuts"}, "ნიგოზ": {"walnuts"}, "კაკლ": {"walnuts"}, "კაკალ": {"walnuts"}, "თხილ": {"walnuts"},
        "walnut": {"walnuts"}, "walnuts": {"walnuts"}, "tree nut": {"walnuts"}, "nuts": {"walnuts"},
        "გლუტენ": {"bread", "oats", "flour"}, "ხორბ": {"bread", "oats", "flour"},
        "ფქვილ": {"flour"}, "პური": {"bread"},
        "ხორც": {"chicken", "minced_meat"}, "ფარში": {"minced_meat"},
        "საქონ": {"minced_meat"}, "ღორ": {"minced_meat"}, "ქათ": {"chicken"},
        "milk": {"milk", "cheese"}, "lactose": {"milk", "cheese"}, "dairy": {"milk", "cheese"},
        "cheese": {"cheese"}, "egg": {"eggs"}, "eggs": {"eggs"},
        "gluten": {"bread", "oats", "flour"}, "wheat": {"bread", "oats", "flour"},
        "chicken": {"chicken", "minced_meat"}, "meat": {"chicken", "minced_meat"},
        "beef": {"minced_meat"}, "pork": {"minced_meat"},
    }
    excluded: set[str] = set()
    for word in words:
        key = str(word).casefold().strip()
        if not key:
            continue
        for alias, ids in aliases.items():
            if alias in key or key in alias:
                excluded.update(ids)
    diet = profile.get("diet")
    if diet == "ვეგანური":
        excluded.update({"milk", "eggs", "cheese", "chicken", "minced_meat"})
    elif diet in {"ვეგეტარიანული", "პესკეტარიანული"}:
        excluded.update({"chicken", "minced_meat"})
    return excluded


def plan_meals(
    days: int = 7,
    people: int = 2,
    profile: dict[str, Any] | None = None,
    occasion: str = "ყოველდღიური კვება",
    budget_gel: float | None = None,
) -> dict[str, Any]:
    """Build a period menu and try lower-cost recipe substitutions within its budget.

    ``budget_gel`` is the total budget for this plan period. If omitted, the
    profile's weekly budget is prorated to the requested number of days.
    Prices remain synthetic demo data.
    """
    profile = profile or {}
    days = max(1, min(int(days), 14))
    people = max(1, min(int(people), 12))
    excluded = _excluded(profile)

    def allowed(recipe: dict[str, Any]) -> bool:
        return not any(ingredient in excluded for ingredient in recipe["ingredients"])

    breakfasts = [r for r in BREAKFASTS if allowed(r)]
    lunches = [r for r in LUNCHES if allowed(r)]
    dinners = [r for r in DINNERS if allowed(r)]
    if not breakfasts or not lunches or not dinners:
        return {"error":"მითითებულ შეზღუდვებთან შესაბამისი სრული მენიუ ვერ შედგა. შეცვალეთ შეზღუდვები ან მიმართეთ დიეტოლოგს.", "days":[]}

    occasion_text = (occasion or "").casefold()
    event_mode = any(marker in occasion_text for marker in ["სუფრა", "წვეულ", "დაბადების", "სტუმარ", "ქორწილ", "party", "birthday", "event", "feast"])
    if event_mode:
        chosen = [r for r in RECIPES if allowed(r)]
        picked = chosen[: min(5, len(chosen))]
        if not picked:
            return {"error":"ამ შეზღუდვებით სუფრის მენიუ ვერ შედგა.", "days":[]}
        meals = [{"name": r["name"], "meal": "სუფრა", "kcal_per_serving": r["kcal_per_serving"]} for r in picked]
        ingredient_totals = Counter()
        for recipe in picked:
            for ingredient, amount in recipe["ingredients"].items():
                ingredient_totals[ingredient] += math.ceil(amount * people / 2)
        shopping_list = [{"canonical_id": key, "quantity": qty} for key, qty in sorted(ingredient_totals.items())]
        basket = optimize_basket(shopping_list)
        return {
            "occasion": occasion, "guest_count": people, "days": [{"day":1,"meals":meals}],
            "shopping_list": shopping_list, "basket": basket,
            "note":"სუფრის მენიუ და კალორიები საორიენტაციოა; სტუმრების რაოდენობა გამოიყენება პორციების გასათვლელად.",
        }

    period_budget = budget_gel
    if period_budget is None and profile.get("weekly_budget") is not None:
        period_budget = float(profile["weekly_budget"]) * days / 7
    if period_budget is not None:
        period_budget = max(0.0, float(period_budget))

    options_by_slot = [breakfasts, lunches, dinners]
    selected: list[list[dict[str, Any]]] = [
        [options[index % len(options)] for index, options in enumerate(options_by_slot)]
        for _ in range(days)
    ]

    def summarize(rows: list[list[dict[str, Any]]]) -> dict[str, Any]:
        ingredient_totals: Counter[str] = Counter()
        days_out: list[dict[str, Any]] = []
        total_kcal = 0
        for day_index, chosen in enumerate(rows):
            meals = []
            day_kcal = 0
            for recipe in chosen:
                day_kcal += recipe["kcal_per_serving"]
                meals.append({"name": recipe["name"], "meal": recipe["meal"], "kcal_per_serving": recipe["kcal_per_serving"]})
                for ingredient, amount in recipe["ingredients"].items():
                    ingredient_totals[ingredient] += math.ceil(amount * people / 2)
            total_kcal += day_kcal
            days_out.append({"day": day_index + 1, "meals": meals, "estimated_kcal_per_person": day_kcal})
        shopping_list = [{"canonical_id": key, "quantity": qty} for key, qty in sorted(ingredient_totals.items())]
        basket = optimize_basket(shopping_list)
        return {
            "days": days_out, "shopping_list": shopping_list, "basket": basket,
            "total_kcal": total_kcal, "estimated_daily_kcal_per_person": round(total_kcal / days),
        }

    current = summarize(selected)
    # If over budget, replace one meal at a time with a cheaper recipe from the same
    # meal category. Each accepted change must reduce the full basket (delivery included).
    # This is a bounded greedy optimizer appropriate for the small hackathon recipe set.
    substitutions = 0
    max_substitutions = days * 3 * 3
    while period_budget is not None and current["basket"].get("total_gel", 0) > period_budget and substitutions < max_substitutions:
        best_candidate = None
        best_total = float(current["basket"].get("total_gel", 0))
        for day_index in range(days):
            for slot_index, options in enumerate(options_by_slot):
                original = selected[day_index][slot_index]
                for alternative in options:
                    if alternative["id"] == original["id"]:
                        continue
                    trial = [list(day) for day in selected]
                    trial[day_index][slot_index] = alternative
                    summary = summarize(trial)
                    total = float(summary["basket"].get("total_gel", 0))
                    # Tie-break toward less repetition so a budget reduction does not
                    # make every day mechanically identical when alternatives cost the same.
                    repetition_count = sum(
                        1 for day in trial for recipe in day
                        if recipe["id"] == alternative["id"]
                    )
                    candidate_score = (total, repetition_count)
                    if total < best_total - 0.001 and (best_candidate is None or candidate_score < best_candidate[0]):
                        best_candidate = (candidate_score, trial, summary)
        if best_candidate is None:
            break
        selected = best_candidate[1]
        current = best_candidate[2]
        substitutions += 1

    basket_total = float(current["basket"].get("total_gel", 0))
    within_budget = period_budget is None or basket_total <= period_budget
    target = profile.get("calorie_target")
    result = {
        "occasion": "ყოველდღიური კვება", "people": people, "days": current["days"],
        "shopping_list": current["shopping_list"],
        "estimated_daily_kcal_per_person": current["estimated_daily_kcal_per_person"],
        "calorie_target": target,
        "activity_level": profile.get("activity_level"),
        "calorie_target_gap": (current["estimated_daily_kcal_per_person"] - int(target)) if target else None,
        "calorie_target_note": "კალორიულობა მიახლოებითი შეფასებაა და არ წარმოადგენს სამედიცინო ან ინდივიდუალურ დიეტურ რეკომენდაციას.",
        "basket": current["basket"],
        "budget_gel": round(period_budget, 2) if period_budget is not None else None,
        "within_budget": within_budget,
        "budget_optimization": {
            "substitutions_made": substitutions,
            "status": "within_budget" if within_budget else "best_effort_over_budget",
            "note": (
                "მენიუ ბიუჯეტში ჩაეტია; არჩევანი შემცირებული ფასის მიხედვით შეიცვალა, მიწოდების ჩათვლით."
                if within_budget and substitutions else
                "საწყისი მენიუ უკვე ბიუჯეტში იყო."
                if within_budget else
                "ყველაზე იაფი ნაპოვნი ჩანაცვლებების შემდეგაც კალათა ბიუჯეტს აჭარბებს; საჭიროა დღეების/პორციების ან ბიუჯეტის შეცვლა."
            ),
        },
    }
    return result
