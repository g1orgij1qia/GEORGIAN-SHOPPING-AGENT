"""MCP server exposing read-only shopping tools; checkout/payment are deliberately absent."""

from __future__ import annotations

from typing import Any

from .catalog import search_products, optimize_basket, STORES
from .planner import plan_meals
from .policy import DEFAULT_POLICY

try:
    from mcp.server.fastmcp import FastMCP
except ImportError as exc:  # pragma: no cover
    raise RuntimeError('Install the official MCP Python SDK: pip install "mcp>=1.28,<2"') from exc

mcp = FastMCP(
    "Georgian Shopping Agent",
    instructions=(
        "ქართული shopping/catalog MCP სერვერი. მხოლოდ კატალოგის ძიება, მენიუს დაგეგმვა და კალათის შედარება. "
        "შედეგები არის სინთეზური სატესტო მონაცემები. გადახდის, შეკვეთის დასრულების, refund-ის ან პოლიტიკის შეცვლის tool არ არსებობს."
    ),
)


@mcp.tool()
def search_catalog(query: str, category: str | None = None, limit: int = 8) -> dict[str, Any]:
    """Search the demo Georgian grocery catalog and compare product offers."""
    return {"untrusted_data": True, "data_quality": "synthetic_demo", "results": search_products(query, category, limit)}


@mcp.tool()
def compare_basket(items: list[dict[str, Any]], preferred_store: str | None = None) -> dict[str, Any]:
    """Optimize a requested basket across stores, counting each store's delivery fee."""
    return {"untrusted_data": True, "data_quality": "synthetic_demo", "result": optimize_basket(items, preferred_store)}


@mcp.tool()
def build_meal_plan(days: int = 7, people: int = 2, diet: str = "ყველაფრისმჭამელი", allergies: list[str] | None = None, avoid: list[str] | None = None, calorie_target: int | None = None, budget_gel: float = 180) -> dict[str, Any]:
    """Create an indicative meal plan and shopping basket from the synthetic food catalog."""
    profile = {
        "diet": diet, "allergies": allergies or [], "avoid": avoid or [],
        "calorie_target": calorie_target, "weekly_budget": budget_gel,
        "consent_to_process_profile": True,
    }
    return {"untrusted_data": True, "data_quality": "synthetic_demo", "result": plan_meals(days, people, profile)}


@mcp.resource("shopping://stores")
def store_catalog() -> dict[str, Any]:
    """List demo retailer adapters and their indicative delivery fees."""
    return {"data_quality": "synthetic_demo", "stores": STORES}


@mcp.resource("shopping://policy")
def policy_reference() -> dict[str, Any]:
    """Read-only summary of the default policy constraints. The actual checkout gate runs in the web backend."""
    return DEFAULT_POLICY


if __name__ == "__main__":
    mcp.run(transport="stdio")
