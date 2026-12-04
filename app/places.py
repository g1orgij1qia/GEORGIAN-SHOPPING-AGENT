from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx

from .catalog import haversine_km

_CACHE: dict[tuple[float, float, int], tuple[float, list[dict[str, Any]]]] = {}
_LOCK = asyncio.Lock()
_LAST_REQUEST = 0.0
_CACHE_TTL_SECONDS = 900


def _clean(value: Any, limit: int = 160) -> str:
    text = " ".join(str(value or "").replace("\x00", "").split())
    return text[:limit]


def _overpass_query(latitude: float, longitude: float, radius_m: int) -> str:
    return f"""[out:json][timeout:18];
(
  nwr[\"shop\"~\"supermarket|convenience|greengrocer|butcher|bakery|deli|seafood|cheese|dairy|farm|general\"](around:{radius_m},{latitude:.6f},{longitude:.6f});
  nwr[\"amenity\"=\"marketplace\"](around:{radius_m},{latitude:.6f},{longitude:.6f});
);
out center tags 60;"""


async def find_osm_shops(
    latitude: float,
    longitude: float,
    radius_km: float,
    endpoint: str,
    user_agent: str,
    limit: int = 40,
) -> list[dict[str, Any]]:
    """Query a self-hosted/paid Overpass endpoint; public default is intentionally disabled.

    Results describe OpenStreetMap-mapped places, not verified opening status or stock.
    Requests are cached for 15 minutes and serialized to avoid parallel bursts.
    """
    global _LAST_REQUEST
    radius_m = int(max(500, min(20_000, radius_km * 1000)))
    cache_key = (round(latitude, 3), round(longitude, 3), radius_m)
    now = time.monotonic()
    cached = _CACHE.get(cache_key)
    if cached and cached[0] > now:
        return [dict(row) for row in cached[1]][:limit]

    async with _LOCK:
        now = time.monotonic()
        cached = _CACHE.get(cache_key)
        if cached and cached[0] > now:
            return [dict(row) for row in cached[1]][:limit]
        # Conservative delay even for a paid endpoint; hosting provider limits may be stricter.
        delay = 2.0 - (now - _LAST_REQUEST)
        if delay > 0:
            await asyncio.sleep(delay)
        try:
            async with httpx.AsyncClient(timeout=22.0, headers={"User-Agent": user_agent}) as client:
                response = await client.post(endpoint, data={"data": _overpass_query(latitude, longitude, radius_m)})
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise RuntimeError("OSM places provider unavailable") from exc
        finally:
            _LAST_REQUEST = time.monotonic()

        results: list[dict[str, Any]] = []
        for element in payload.get("elements", [])[:150]:
            tags = element.get("tags") or {}
            lat = element.get("lat")
            lon = element.get("lon")
            if lat is None or lon is None:
                center = element.get("center") or {}
                lat, lon = center.get("lat"), center.get("lon")
            if lat is None or lon is None:
                continue
            distance = haversine_km(latitude, longitude, float(lat), float(lon))
            if distance > radius_km:
                continue
            name = _clean(tags.get("name") or tags.get("brand") or tags.get("operator") or tags.get("shop") or "მაღაზია")
            address_parts = [tags.get("addr:street"), tags.get("addr:housenumber"), tags.get("addr:suburb") or tags.get("addr:district")]
            address = _clean(", ".join(str(part) for part in address_parts if part), 180)
            element_type = _clean(element.get("type", "node"), 12)
            element_id = int(element.get("id", 0))
            results.append({
                "place_id": f"{element_type}/{element_id}",
                "name": name,
                "brand": _clean(tags.get("brand"), 100),
                "operator": _clean(tags.get("operator"), 100),
                "shop_type": _clean(tags.get("shop") or tags.get("amenity") or "shop", 40),
                "address": address,
                "city": _clean(tags.get("addr:city"), 80),
                "latitude": float(lat),
                "longitude": float(lon),
                "distance_km": round(distance, 2),
                "website": _clean(tags.get("website") or tags.get("contact:website"), 240),
                "phone": _clean(tags.get("phone") or tags.get("contact:phone"), 60),
                "map_url": f"https://www.openstreetmap.org/{element_type}/{element_id}",
                "data_quality": "openstreetmap_mapped_place",
                "verified_live": False,
            })
        results.sort(key=lambda row: (row["distance_km"], row["name"].casefold()))
        _CACHE[cache_key] = (time.monotonic() + _CACHE_TTL_SECONDS, results)
        return [dict(row) for row in results[:limit]]
