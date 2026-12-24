# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx"]
# ///
"""Write data/map.json: streets of Trnava from OpenStreetMap and positions of schools.

Run it when streets or schools change: uv run scripts/map.py
Map data: OpenStreetMap contributors, ODbL.
"""

import json
import math
import re
from collections import defaultdict
from pathlib import Path

import httpx

from update import street_key

DATA = Path(__file__).resolve().parent.parent / "data"
OVERPASS = "https://overpass-api.de/api/interpreter"
AREA = "area(3602204009)->.a;"  # the municipality of Trnava
WEST, EAST, SOUTH, NORTH = 17.541, 17.632, 48.3385, 48.4005
WIDTH = 1000
_X = WIDTH / (EAST - WEST)
_Y = _X / math.cos(math.radians((SOUTH + NORTH) / 2))
HEIGHT = round((NORTH - SOUTH) * _Y)


def project(lat: float, lon: float) -> tuple[int, int]:
    return round((lon - WEST) * _X), round((NORTH - lat) * _Y)


def inside(point: tuple[int, int]) -> bool:
    return 0 <= point[0] <= WIDTH and 0 <= point[1] <= HEIGHT


def simplify(points: list[tuple[int, int]], tolerance: float = 1.0) -> list[tuple[int, int]]:
    """Douglas-Peucker. One unit is about 7 metres."""
    if len(points) < 3:
        return points
    (ax, ay), (bx, by) = points[0], points[-1]
    length = math.hypot(bx - ax, by - ay)
    away = [math.hypot(x - ax, y - ay) if not length else abs((bx - ax) * (ay - y) - (ax - x) * (by - ay)) / length for x, y in points]
    far = max(range(len(points)), key=away.__getitem__)
    if away[far] <= tolerance:
        return [points[0], points[-1]]
    return simplify(points[:far + 1], tolerance)[:-1] + simplify(points[far:], tolerance)


def path(ways: list[list[dict]]) -> str:
    out = []
    for way in ways:
        points = [project(p["lat"], p["lon"]) for p in way]
        if any(map(inside, points)):
            points = simplify(points)
            if len(set(points)) > 1:
                out.append("M" + "L".join(f"{x} {y}" for x, y in points))
    return "".join(out)


def areas(items: list[dict]) -> str:
    """Closed shapes. Small ones are left out."""
    out = []
    for item in items:
        rings = [item["geometry"]] if "geometry" in item else [m["geometry"] for m in item.get("members", []) if m.get("role") == "outer" and "geometry" in m]
        for ring in rings:
            points = simplify_ring([project(p["lat"], p["lon"]) for p in ring])
            size = abs(sum(ax * by - bx * ay for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]))) / 2
            if size > 60 and any(map(inside, points)):
                out.append("M" + "L".join(f"{x} {y}" for x, y in points) + "Z")
    return "".join(out)


def simplify_ring(points: list[tuple[int, int]]) -> list[tuple[int, int]]:
    middle = len(points) // 2
    return simplify(points[:middle + 1], 1.5)[:-1] + simplify(points[middle:], 1.5) if middle > 1 else points


def house(address: str) -> tuple[str, str]:
    """(street, number) of an address such as "Ulica Ružindolská 3185/4"."""
    street, number = re.fullmatch(r"(.*?)\s*(\d+(?:/\w+)?)", address).groups()
    return street_key(street), number if re.search(r"/[A-Z]$", number) else number.split("/")[-1]


def main() -> None:
    def ask(query: str) -> list[dict]:
        answer = httpx.post(OVERPASS, data={"data": f"[out:json][timeout:120];{AREA}({query});out tags center geom;"}, timeout=180,
                            headers={"User-Agent": "trnava-byvanie (samosprava.data.opravy@gmail.com)"})
        return answer.raise_for_status().json()["elements"]

    streets, rest, rail, main_roads = defaultdict(list), [], [], []
    for way in ask('way(area.a)["highway"]["name"];way(area.a)["highway"~"^(motorway|trunk|primary|secondary|tertiary|residential|unclassified)$"];'
                   'way(area.a)["railway"="rail"][!"service"];'):
        tags = way["tags"]
        if tags.get("highway") in ("motorway", "trunk", "primary", "secondary"):
            main_roads.append(way["geometry"])
        if "railway" in tags:
            rail.append(way["geometry"])
        elif "name" in tags:
            streets[street_key(tags["name"])].append(way["geometry"])
        else:
            rest.append(way["geometry"])
    ground = defaultdict(list)
    for item in ask('way(area.a)["landuse"~"^(residential|commercial|retail|industrial)$"];relation(area.a)["landuse"~"^(residential|commercial|retail|industrial)$"];'
                    'way(area.a)["leisure"="park"];way(area.a)["landuse"="forest"];way(area.a)["natural"~"^(water|wood)$"];relation(area.a)["natural"="water"];'):
        tags = item["tags"]
        kind = "water" if tags.get("natural") == "water" else "green" if tags.get("landuse") in (None, "forest") else "homes" if tags["landuse"] == "residential" else "work"
        ground[kind].append(item)
    numbers = {}
    for item in ask('nwr(area.a)["addr:street"]["addr:housenumber"];'):
        tags, at = item["tags"], item.get("center") or item
        if "lat" not in at:
            bounds = item["bounds"]
            at = {"lat": (bounds["minlat"] + bounds["maxlat"]) / 2, "lon": (bounds["minlon"] + bounds["maxlon"]) / 2}
        number = tags.get("addr:streetnumber") or tags["addr:housenumber"].split("/")[-1]
        numbers.setdefault((street_key(tags["addr:street"]), number.replace(" ", "")), [at["lat"], at["lon"]])
    places = json.loads((DATA / "places.json").read_text("utf-8"))
    schools, missing = {}, []
    data = json.loads((DATA / "schools.json").read_text("utf-8"))
    for school in data["kindergartens"] + data["primary"]:
        address = school["address"]
        key = house(address)
        at = places["schools"].get(address) or numbers.get(key) or numbers.get((key[0], key[1].replace("/", "")))
        if at:
            schools[address] = project(*at)
        else:
            missing.append(address)
    if missing:
        raise SystemExit(f"add these addresses to `schools` in data/places.json: {missing}")
    result = {
        "width": WIDTH, "height": HEIGHT, "rest": path(rest), "rail": path(rail), "main": path(main_roads),
        "ground": {kind: areas(ground[kind]) for kind in ("work", "homes", "green", "water")},
        "streets": {name: d for name, ways in sorted(streets.items()) if (d := path(ways))}, "schools": schools,
        "sites": {s["name"]: {"at": project(s["lat"], s["lon"]), "label": s["label"], "side": s["side"]} for s in places["sites"]},
    }
    (DATA / "map.json").write_text(json.dumps(result, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(f"{len(result['streets'])} streets, {len(schools)} schools, height {HEIGHT}, {(DATA / 'map.json').stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
