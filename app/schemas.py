from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator


FOOD_CATEGORIES = ["produce", "dairy", "meat", "grains", "bakery", "legumes", "pantry", "frozen"]
FIXED_BLOCKED_CATEGORIES = ["alcohol", "tobacco", "medicine", "supplements", "weapons", "adult"]


class Profile(BaseModel):
    household_size: int = Field(default=2, ge=1, le=12)
    location: str = Field(default="თბილისი", min_length=2, max_length=80)
    district: str = Field(default="საბურთალო", min_length=2, max_length=60)
    street_address: str = Field(default="", max_length=180)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    location_source: Literal["browser", "geocoded", "manual"] | None = None
    consent_to_query_external_map: bool = False
    activity_level: Literal["დაბალი", "საშუალო", "მაღალი"] = "საშუალო"
    diet: Literal["ყველაფრისმჭამელი", "ვეგეტარიანული", "ვეგანური", "პესკეტარიანული"] = "ყველაფრისმჭამელი"
    allergies: list[str] = Field(default_factory=list, max_length=12)
    avoid: list[str] = Field(default_factory=list, max_length=20)
    medical_food_constraints: str = Field(default="", max_length=300)
    preferences: str = Field(default="", max_length=500)
    calorie_target: int | None = Field(default=None, ge=800, le=5000)
    weekly_budget: float = Field(default=180, ge=10, le=5000)
    consent_to_process_profile: bool = False

    @model_validator(mode="after")
    def validate_coordinates(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("გეოკოორდინატებისთვის განედი და გრძედი ორივე უნდა იყოს მითითებული")
        if self.latitude is None and self.location_source in {"browser", "geocoded"}:
            raise ValueError("არჩეული ლოკაციის წყაროსთვის კოორდინატები აუცილებელია")
        return self

    @field_validator("allergies", "avoid")
    @classmethod
    def clean_lists(cls, values: list[str]) -> list[str]:
        result = []
        for value in values:
            value = " ".join(str(value).split())[:60]
            if value and value not in result:
                result.append(value)
        return result


class PolicyUpdate(BaseModel):
    max_cart_total: float = Field(ge=5, le=3000)
    max_item_quantity: int = Field(default=10, ge=1, le=30)
    max_unit_price: float = Field(default=150, ge=1, le=1000)
    allowed_categories: list[str] = Field(default_factory=lambda: FOOD_CATEGORIES.copy())
    require_human_approval: Literal[True] = True
    auto_purchase: Literal[False] = False

    @field_validator("allowed_categories")
    @classmethod
    def validate_categories(cls, values: list[str]) -> list[str]:
        clean = list(dict.fromkeys(values))
        unknown = set(clean) - set(FOOD_CATEGORIES)
        if unknown:
            raise ValueError(f"უცნობი კატეგორია: {', '.join(sorted(unknown))}")
        if not clean:
            raise ValueError("მინიმუმ ერთი დაშვებული კატეგორია უნდა აირჩიოთ")
        return clean


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=3000)
    history: list[dict] = Field(default_factory=list, max_length=12)

    @field_validator("message")
    @classmethod
    def strip_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("შეტყობინება ცარიელია")
        return value


class BasketLine(BaseModel):
    canonical_id: str = Field(min_length=2, max_length=50)
    quantity: int = Field(ge=1, le=30)
    store_id: str | None = Field(default=None, max_length=40)


class CheckoutPreviewRequest(BaseModel):
    items: list[BasketLine] = Field(min_length=1, max_length=30)
    store_id: str | None = Field(default=None, max_length=40)


class ApproveRequest(BaseModel):
    confirmed: bool
    checkout_id: str = Field(min_length=8, max_length=80)


class PayRequest(BaseModel):
    checkout_id: str = Field(min_length=8, max_length=80)
    approval_token: str = Field(min_length=20, max_length=1000)


class IssueRequest(BaseModel):
    issue_type: Literal["missing_item", "wrong_item", "quality", "delivery", "refund_request", "other"]
    note: str = Field(default="", max_length=1000)


class DeleteSessionRequest(BaseModel):
    confirm: bool


class CartUpdateRequest(BaseModel):
    items: list[BasketLine] = Field(default_factory=list, max_length=30)


class WalletTopUpRequest(BaseModel):
    amount_gel: float = Field(ge=1, le=1000)
    confirmed: Literal[True]


class GeocodeRequest(BaseModel):
    city: str = Field(min_length=2, max_length=80)
    district: str = Field(default="", max_length=60)
    street_address: str = Field(min_length=3, max_length=180)
    consent_to_send: Literal[True]
