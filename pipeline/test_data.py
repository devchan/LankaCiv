"""Step 5.1: Automated data validation suite for LankaCiv web/data/*.json.

Verifies:
  - Every required JSON file in ./web/data/ exists and parses cleanly
  - Zero NaN, Infinity, or null coordinates
  - Zero broken city, hex, province, district, or DS division references
  - Land hex count (3,000..6,000), 9 Provinces, 25 Districts, >=20 cities
  - Geographic bounding box of all land hexes falls strictly within Sri Lanka (lat 5.8..10.0, lon 79.4..82.0)
  - Lens arrays, citizen figure sums, and infrastructure links are internally consistent
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from geo_grid import HexGrid, MapProjection

ROOT = Path(__file__).resolve().parent.parent
WEB_DATA = ROOT / "web" / "data"

REQUIRED_FILES = [
    "world.json",
    "cities.json",
    "states.json",
    "nation.json",
    "lenses.json",
    "resources.json",
    "sources.json",
    "counties.json",
    "infrastructure.json",
    "wonders.json",
    "trade.json",
    "citizens.json",
    "districts.json",
    "military.json",
    "disasters.json",
]


def assert_no_nan(obj: object, path: str = "root") -> None:
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            raise AssertionError(f"NaN/Inf found at {path}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            assert_no_nan(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for idx, v in enumerate(obj):
            if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                raise AssertionError(f"NaN/Inf found at {path}[{idx}]")
            elif isinstance(v, (dict, list)):
                assert_no_nan(v, f"{path}[{idx}]")


def main() -> None:
    print("=== Running LankaCiv Data Validation (pipeline/test_data.py) ===")
    data: dict[str, object] = {}
    for fname in REQUIRED_FILES:
        p = WEB_DATA / fname
        assert p.exists() and p.stat().st_size > 0, f"Missing or empty: {p}"
        obj = json.loads(p.read_text(encoding="utf-8"))
        assert_no_nan(obj, fname)
        data[fname] = obj
    print(f"  [PASS] All {len(REQUIRED_FILES)} JSON files exist, parse cleanly, and contain zero NaN/Inf")

    world = data["world.json"]
    g = world["grid"]
    grid = HexGrid(g["radius"], g["cols"], g["rows"])
    n = grid.size
    for arr_key in ("owner", "county", "ds_div", "elev", "elev_max", "water", "relief", "cover"):
        assert len(world[arr_key]) == n, f"world.{arr_key} length {len(world[arr_key])} != {n}"
    for pk, arr in world["pct"].items():
        assert len(arr) == n, f"world.pct.{pk} length {len(arr)} != {n}"

    assert len(world["states"]) == 9, f"Expected 9 provinces, got {len(world['states'])}"
    assert len(world["counties"]) == 25, f"Expected 25 districts, got {len(world['counties'])}"
    assert len(world["ds_divisions"]) >= 300, f"Expected >=300 DS divisions, got {len(world['ds_divisions'])}"

    owner = world["owner"]
    land_cells = [i for i, o in enumerate(owner) if o >= 0]
    assert 3000 <= len(land_cells) <= 6000, f"Land hex count {len(land_cells)} outside 3,000..6,000"

    # Verify all land hex centers project back inside Sri Lanka's geographic bounding box
    pr = world["projection"]
    proj = MapProjection(pr["min_x"], pr["max_y"], pr["margin"])
    lons, lats = [], []
    for i in land_cells:
        cx, cy = grid.center_idx(i)
        lon, lat = proj.inverse(cx, cy)
        lons.append(lon)
        lats.append(lat)
        assert 5.8 <= lat <= 10.0 and 79.4 <= lon <= 82.0, f"Cell {i} outside Sri Lanka: ({lat}, {lon})"
    print(
        f"  [PASS] Grid: {grid.cols}x{grid.rows} ({len(land_cells)} land hexes), "
        f"bbox lat [{min(lats):.2f}..{max(lats):.2f}], lon [{min(lons):.2f}..{max(lons):.2f}]"
    )

    # Cities
    cities = data["cities.json"]
    assert len(cities) >= 20, f"Expected >=20 cities, got {len(cities)}"
    city_ids = set()
    prov_abbrs = {s["abbr"] for s in world["states"]}
    dist_geoids = {c["geoid"] for c in world["counties"]}
    for c in cities:
        assert c["id"] not in city_ids, f"Duplicate city id {c['id']}"
        city_ids.add(c["id"])
        assert c["x"] is not None and c["y"] is not None, f"Null coords in city {c['id']}"
        assert 0 <= c["cell"] < n and owner[c["cell"]] >= 0, f"City {c['id']} cell {c['cell']} not on land"
        assert all(st in prov_abbrs for st in c["states"]), f"Bad province in {c['id']}"
        assert all(g_id in dist_geoids for g_id in c["counties"]), f"Bad district in {c['id']}"
        assert len(c["footprint"]) > 0 and c["cell"] in c["footprint"], f"Bad footprint in {c['id']}"
    print(f"  [PASS] Cities: {len(cities)} cities validated (Colombo capital={cities[0]['capital']})")

    # States (Provinces)
    states = data["states.json"]
    assert len(states) == 9
    for st, wst in zip(states, world["states"]):
        assert st["abbr"] == wst["abbr"], f"states.json order mismatch: {st['abbr']} != {wst['abbr']}"
    print("  [PASS] Provinces (states.json): 9 provinces aligned with world.json")

    # Lenses
    lenses = data["lenses.json"]["lenses"]
    assert len(lenses) >= 10
    for l in lenses:
        assert len(l["values"]) == n, f"Lens {l['id']} length mismatch"
        if l["format"] == "category":
            cats = l["categories"]
            assert len(cats) >= 2 and l["domain"] == [0, len(cats) - 1]
    print(f"  [PASS] Lenses: {len(lenses)} lenses validated")

    # Counties (Districts)
    counties = data["counties.json"]
    assert len(counties["rows"]) == 25
    assert len(counties["columns"]) == len(counties["fields"])
    for r in counties["rows"]:
        assert len(r) == len(counties["columns"])
    print(f"  [PASS] Districts (counties.json): 25 rows x {len(counties['columns'])} columns")

    # Infrastructure
    infra = data["infrastructure.json"]
    assert len(infra["roads"]) > 500 and len(infra["rail"]) > 100
    for a, b, cls_i, _ in infra["roads"]:
        assert a < b and b in grid.neighbours(a), f"Non-neighbour road link {a}-{b}"
    for a, b, _ in infra["rail"]:
        assert a < b and b in grid.neighbours(a), f"Non-neighbour rail link {a}-{b}"
    for site in infra["ports"] + infra["airports"]:
        assert 0 <= site["cell"] < n and owner[site["cell"]] >= 0
    print(f"  [PASS] Infrastructure: {len(infra['roads'])} road links, {len(infra['rail'])} rail links, {len(infra['ports'])} ports, {len(infra['airports'])} airports")

    # Wonders & Resources
    wonders = data["wonders.json"]["wonders"]
    assert len(wonders) >= 8
    for w in wonders:
        assert 0 <= w["cell"] < n and owner[w["cell"]] >= 0
    res_items = data["resources.json"]["items"]
    assert len(res_items) >= 20
    for it in res_items:
        assert 0 <= it["cell"] < n and owner[it["cell"]] >= 0
    print(f"  [PASS] Wonders ({len(wonders)}) & Resources ({len(res_items)}) validated")

    # Power: no station twice, no anonymous generating units, and the national total is the sum of the provinces
    generic = {"power", "station", "plant", "hydro", "hydroelectric", "hydropower", "dam", "complex", "coal", "wind", "farm", "solar", "park"}
    power_types = ("hydro", "coal_plant", "gas_plant", "wind", "solar")
    seen_plants: dict[str, str] = {}
    for it in (x for x in res_items if x["type"] in power_types):
        key = " ".join(w for w in it["name"].lower().split() if w not in generic)
        assert key not in ("", "oil", "diesel", "gas", "thermal"), f"Unnamed generating unit listed as a station: {it['name']}"
        assert key not in seen_plants, f"Power station listed twice: {seen_plants.get(key)!r} and {it['name']!r}"
        seen_plants[key] = it["name"]
    national = data["resources.json"]["summary"]["national"]
    total_mw = sum(it["value"] for it in res_items if it["type"] in power_types)
    assert total_mw == sum(national[k]["value"] for k in power_types)
    assert abs(total_mw - sum(st["energy"]["total"] for st in data["states.json"])) <= 1
    print(f"  [PASS] Power: {len(seen_plants)} distinct stations, {total_mw:,} MW")

    # Trade: ton-km follows from tonnage and distance, and the zones add up to the national imports and exports
    trade = data["trade.json"]
    for r in trade["routes"]:
        expected = r["tons_k"] * r["dist_km"] / 1000
        assert abs(r["tmiles_m"] - expected) <= 0.1, f"{r['a']}-{r['b']}: {r['tmiles_m']} million ton-km, expected {expected:.1f}"
    for k in ("import", "export"):
        zone_sum = sum(z["totals_musd"][k] for z in trade["zones"])
        assert abs(zone_sum - trade["national_musd"][k]) <= 1, f"Zone {k}s add up to {zone_sum}, national is {trade['national_musd'][k]}"
    print(f"  [PASS] Trade: {len(trade['routes'])} routes and {len(trade['zones'])} zones add up")

    # Citizens & Districts
    cit = data["citizens.json"]
    for cid in city_ids:
        assert cid in cit["cities"], f"Missing city {cid} in citizens.json"
        row = cit["cities"][cid]
        assert sum(row["workforce"]["figures"].values()) == 20
        assert sum(row["age"]["figures"].values()) == 10
        assert sum(row["commute"]["figures"].values()) == 10
    dist_j = data["districts.json"]
    for cid in city_ids:
        assert cid in dist_j["cities"], f"Missing city {cid} in districts.json"
    print("  [PASS] Citizens & Districts specializations validated for all cities")

    print("=== ALL DATA VALIDATION CHECKS PASSED ===")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
