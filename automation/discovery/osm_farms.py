"""OpenStreetMap : points shop=farm à vérifier, licence ODbL (04 §6.3).

Une source de découverte seulement : jamais une preuve.
"""
from __future__ import annotations

from dataclasses import dataclass

from automation.discovery.deduplicator import Candidate

OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def build_overpass_query(nuts2_bbox: tuple[float, float, float, float] | None = None,
                         limit: int = 50) -> str:
    area = ""
    if nuts2_bbox:
        s, w, n, e = nuts2_bbox
        area = f"({s},{w},{n},{e})"
    return (
        "[out:json][timeout:25];("
        f'node["shop"="farm"]{area};'
        f'way["shop"="farm"]{area};'
        f'node["landuse"="farm"]["name"]{area};'
        f");out center {limit};"
    )


@dataclass
class OsmFarm:
    osm_id: int
    name: str
    lat: float | None
    lng: float | None
    website: str | None = None
    operator: str | None = None


def parse_overpass(payload: dict) -> list[OsmFarm]:
    farms = []
    for el in payload.get("elements", []):
        tags = el.get("tags", {})
        name = tags.get("name") or tags.get("operator")
        if not name:
            continue
        center = el.get("center", {})
        farms.append(OsmFarm(
            osm_id=el.get("id", 0), name=name,
            lat=el.get("lat", center.get("lat")), lng=el.get("lon", center.get("lon")),
            website=tags.get("website") or tags.get("contact:website"),
            operator=tags.get("operator")))
    return farms


def farms_to_candidates(farms: list[OsmFarm], country_code: str = "") -> list[Candidate]:
    return [Candidate(name=f.name, url=f.website or "", commune=None,
                      country_code=country_code, lat=f.lat, lng=f.lng)
            for f in farms]


def fetch_osm_farms(bbox=None, *, transport=None, timeout: float = 30.0) -> list[OsmFarm]:
    import httpx

    query = build_overpass_query(bbox)
    with httpx.Client(timeout=timeout, transport=transport,
                      headers={"User-Agent": "EUGrassProducersBot/1.0 (OSM discovery, ODbL)"}) as client:
        resp = client.post(OVERPASS_URL, data={"data": query})
        resp.raise_for_status()
        return parse_overpass(resp.json())
