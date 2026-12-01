"""Step 3.2: Enrich the Sri Lanka hex grid with real OSM terrain, rivers, and infrastructure.

Reads:
  - ./pipeline/interim/grid.json
  - ./raw_data/sri-lanka-latest.osm.pbf

Extracts in a single streaming osmium pass:
  - Land-cover signals (urban/buildings, paddy/cropland, tea/plantations, forest, scrub, wetland/lagoons)
  - Major rivers (Mahaweli, Kelani, Kalu, Walawe, Deduru, Malwathu, Kala Oya, etc.)
  - Expressways (E01-E04) & A-grade highways -> hex-edge links
  - Sri Lanka Railways -> hex-edge links
  - Real OSM POIs: power plants, ports, airports, universities, national parks,
    religious/heritage/tourism density, military sites, mines/quarries

Outputs:
  - ./pipeline/interim/enriched.json
"""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import osmium

from geo_grid import HexGrid, MapProjection

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "raw_data"
INTERIM_DIR = ROOT / "pipeline" / "interim"

MAJOR_RIVERS = {
    "mahaweli": ("Mahaweli Ganga", 1),
    "kelani": ("Kelani Ganga", 1),
    "kalu": ("Kalu Ganga", 1),
    "walawe": ("Walawe Ganga", 1),
    "deduru": ("Deduru Oya", 2),
    "malwathu": ("Malwathu Oya", 2),
    "aruv": ("Malwathu Oya", 2),
    "kala oya": ("Kala Oya", 2),
    "yan oya": ("Yan Oya", 2),
    "maduru": ("Maduru Oya", 2),
    "gal oya": ("Gal Oya", 2),
    "menik": ("Menik Ganga", 2),
    "kirindi": ("Kirindi Oya", 2),
    "nilwala": ("Nilwala Ganga", 2),
    "gin ganga": ("Gin Ganga", 2),
    "maha oya": ("Maha Oya", 2),
    "bentota": ("Bentota Ganga", 3),
    "mi oya": ("Mi Oya", 3),
    "kumbukkan": ("Kumbukkan Oya", 3),
    "mundeni": ("Mundeni Aru", 3),
}


def match_river(name: str) -> tuple[str, int] | None:
    low = name.lower()
    for key, val in MAJOR_RIVERS.items():
        if key in low:
            return val
    return None


def hex_line_walk(grid: HexGrid, c0: int, c1: int) -> list[int]:
    """Walk between two cells in straight-line steps to fill small gaps."""
    if c0 == c1 or c0 < 0 or c1 < 0:
        return [c0] if c0 >= 0 else []
    if c1 in grid.neighbours(c0):
        return [c0, c1]
    x0, y0 = grid.center_idx(c0)
    x1, y1 = grid.center_idx(c1)
    dist = math.hypot(x1 - x0, y1 - y0)
    steps = max(2, int(math.ceil(dist / (grid.radius * 0.6))))
    path = [c0]
    for s in range(1, steps + 1):
        t = s / steps
        c = grid.cell_at(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
        if c >= 0 and c != path[-1]:
            path.append(c)
    return path


class SriLankaOSMHandler(osmium.SimpleHandler):
    def __init__(self, proj: MapProjection, grid: HexGrid, owner: list[int]):
        super().__init__()
        self.proj = proj
        self.grid = grid
        self.owner = owner
        n = grid.size

        # Per-cell counters
        self.buildings = [0] * n
        self.urban_lu = [0] * n
        self.paddy_lu = [0] * n
        self.tea_lu = [0] * n
        self.forest_lu = [0] * n
        self.scrub_lu = [0] * n
        self.wetland_lu = [0] * n
        self.water_lu = [0] * n
        self.worship_cnt = [0] * n
        self.worship_rel = defaultdict(Counter)  # cell -> Counter(religion)
        self.tourism_cnt = [0] * n
        self.heritage_cnt = [0] * n
        self.uni_cnt = [0] * n

        # Links: (a, b) -> (best_class, route_name)
        self.road_links: dict[tuple[int, int], tuple[int, str | None]] = {}
        self.rail_links: dict[tuple[int, int], int] = {}

        # Rivers: list of {name, rank, pts}
        self.river_segs: list[dict] = []

        # Extracted POIs
        self.power_plants: list[dict] = []
        self.ports: list[dict] = []
        self.airports: list[dict] = []
        self.universities: list[dict] = []
        self.parks: list[dict] = []
        self.military: list[dict] = []
        self.mines: list[dict] = []
        self.places: list[dict] = []

        self._seen_poi: set[tuple[str, str]] = set()

    def _cell_xy(self, lon: float, lat: float) -> tuple[int, float, float]:
        x, y = self.proj(lon, lat)
        return self.grid.cell_at(x, y), x, y

    def _record_poi_tags(self, tags, lon: float, lat: float) -> None:
        cell, x, y = self._cell_xy(lon, lat)
        if cell < 0:
            return
        name = tags.get("name:en") or tags.get("name") or ""

        # Worship / Faith
        if tags.get("amenity") == "place_of_worship":
            self.worship_cnt[cell] += 1
            rel = (tags.get("religion") or "buddhist").lower()
            if rel in ("buddhist", "hindu", "muslim", "christian"):
                self.worship_rel[cell][rel] += 1
            else:
                self.worship_rel[cell]["other"] += 1

        # Tourism & Heritage
        if tags.get("tourism") in ("attraction", "museum", "viewpoint", "hotel", "resort", "theme_park", "zoo"):
            self.tourism_cnt[cell] += 1
        if tags.get("historic") in ("monument", "archaeological_site", "fort", "ruins", "temple", "castle", "memorial"):
            self.heritage_cnt[cell] += 1

        # Universities
        if tags.get("amenity") == "university" and name:
            key = ("uni", name.lower()[:32])
            if key not in self._seen_poi:
                self._seen_poi.add(key)
                self.uni_cnt[cell] += 1
                self.universities.append({"name": name, "x": round(x, 2), "y": round(y, 2), "cell": cell, "lon": round(lon, 5), "lat": round(lat, 5)})

        # Power plants
        if tags.get("power") == "plant" or (tags.get("power") == "generator" and tags.get("generator:output:electricity")):
            src = (tags.get("plant:source") or tags.get("generator:source") or "").lower()
            out_raw = tags.get("plant:output:electricity") or tags.get("generator:output:electricity") or ""
            mw = _parse_mw(out_raw)
            if name or (mw and mw >= 5):
                key = ("pwr", (name or f"{src}_{cell}").lower()[:36])
                if key not in self._seen_poi:
                    self._seen_poi.add(key)
                    self.power_plants.append({
                        "name": name or f"{src.title() or 'Power'} Station",
                        "source": src or "thermal",
                        "mw": mw,
                        "x": round(x, 2), "y": round(y, 2), "cell": cell,
                    })

        # Airports
        if tags.get("aeroway") == "aerodrome":
            iata = tags.get("iata") or ""
            icao = tags.get("icao") or ""
            if iata or icao or (name and ("airport" in name.lower() or "air base" in name.lower())):
                key = ("air", (iata or icao or name).lower()[:24])
                if key not in self._seen_poi:
                    self._seen_poi.add(key)
                    self.airports.append({
                        "name": name or iata or icao,
                        "iata": iata, "icao": icao,
                        "x": round(x, 2), "y": round(y, 2), "cell": cell,
                    })

        # Ports
        if tags.get("industrial") == "port" or tags.get("landuse") == "port" or tags.get("harbour") == "yes" or (
            tags.get("seamark:type") == "harbour" and name
        ):
            if name:
                key = ("port", name.lower()[:28])
                if key not in self._seen_poi:
                    self._seen_poi.add(key)
                    self.ports.append({"name": name, "x": round(x, 2), "y": round(y, 2), "cell": cell})

        # National Parks & Nature Reserves
        if tags.get("boundary") == "national_park" or tags.get("leisure") == "nature_reserve":
            if name:
                key = ("park", name.lower()[:32])
                if key not in self._seen_poi:
                    self._seen_poi.add(key)
                    self.parks.append({"name": name, "x": round(x, 2), "y": round(y, 2), "cell": cell})

        # Military
        if tags.get("military") or tags.get("landuse") == "military":
            if name:
                key = ("mil", name.lower()[:32])
                if key not in self._seen_poi:
                    self._seen_poi.add(key)
                    self.military.append({
                        "name": name,
                        "kind": tags.get("military") or "base",
                        "x": round(x, 2), "y": round(y, 2), "cell": cell,
                    })

        # Mines / Quarries
        if tags.get("landuse") == "quarry" or tags.get("man_made") == "mine":
            res = (tags.get("resource") or "").lower()
            if name or res:
                key = ("mine", (name or f"{res}_{cell}").lower()[:28])
                if key not in self._seen_poi:
                    self._seen_poi.add(key)
                    self.mines.append({
                        "name": name or f"{res.title()} Mine",
                        "resource": res,
                        "x": round(x, 2), "y": round(y, 2), "cell": cell,
                    })

        # Places (cities/towns)
        place = tags.get("place")
        if place in ("city", "town") and name:
            pop = _parse_int(tags.get("population"))
            self.places.append({
                "name": name, "place": place, "pop": pop,
                "x": round(x, 2), "y": round(y, 2), "cell": cell,
                "lon": round(lon, 5), "lat": round(lat, 5),
            })

    def node(self, n) -> None:
        if not n.tags or not n.location.valid():
            return
        self._record_poi_tags(n.tags, n.location.lon, n.location.lat)

    def way(self, w) -> None:
        if not w.tags or len(w.nodes) < 2:
            return
        tags = w.tags

        # Fast path for buildings (only need first valid node)
        if "building" in tags:
            for nd in w.nodes:
                if nd.location.valid():
                    c, _, _ = self._cell_xy(nd.location.lon, nd.location.lat)
                    if c >= 0:
                        self.buildings[c] += 1
                    break
            return

        # Collect valid coordinates (subsampled for huge polygons)
        step = max(1, len(w.nodes) // 40)
        coords = []
        for idx in range(0, len(w.nodes), step):
            nd = w.nodes[idx]
            if nd.location.valid():
                coords.append((nd.location.lon, nd.location.lat))
        if w.nodes[-1].location.valid():
            last = (w.nodes[-1].location.lon, w.nodes[-1].location.lat)
            if not coords or coords[-1] != last:
                coords.append(last)
        if not coords:
            return

        mid_lon = sum(p[0] for p in coords) / len(coords)
        mid_lat = sum(p[1] for p in coords) / len(coords)

        # POIs mapped as areas/ways
        if (
            "amenity" in tags or "power" in tags or "aeroway" in tags or "tourism" in tags
            or "historic" in tags or "military" in tags or "boundary" in tags or "leisure" in tags
            or tags.get("landuse") in ("port", "military", "quarry") or tags.get("industrial") == "port"
        ):
            self._record_poi_tags(tags, mid_lon, mid_lat)

        # Landuse / Natural land-cover signals
        lu = tags.get("landuse") or ""
        nat = tags.get("natural") or ""
        crop = (tags.get("crop") or tags.get("produce") or "").lower()
        name_low = (tags.get("name") or "").lower()

        if lu or nat or crop:
            cells_hit = set()
            for lon, lat in coords[:: max(1, len(coords) // 8)]:
                c, _, _ = self._cell_xy(lon, lat)
                if c >= 0:
                    cells_hit.add(c)
            for c in cells_hit:
                if lu in ("residential", "commercial", "industrial", "retail", "construction"):
                    self.urban_lu[c] += 2
                elif "tea" in crop or "tea" in lu or "tea estate" in name_low or "rubber" in crop:
                    self.tea_lu[c] += 3
                elif lu in ("farmland", "farmyard", "orchard", "plant_nursery", "allotments") or "rice" in crop or "paddy" in crop:
                    self.paddy_lu[c] += 2
                elif lu == "forest" or nat == "wood":
                    self.forest_lu[c] += 2
                elif nat in ("scrub", "heath", "grassland") or lu in ("meadow", "grass"):
                    self.scrub_lu[c] += 2
                elif nat == "wetland":
                    self.wetland_lu[c] += 3
                elif nat == "water" or tags.get("water") in ("reservoir", "lake", "lagoon"):
                    self.water_lu[c] += 2

        # Major Rivers
        if tags.get("waterway") == "river":
            rname = tags.get("name:en") or tags.get("name") or ""
            m = match_river(rname)
            if m and len(coords) >= 2:
                canon, rank = m
                pts = []
                for lon, lat in coords:
                    x, y = self.proj(lon, lat)
                    if not pts or math.hypot(x - pts[-2], y - pts[-1]) >= 1.5:
                        pts.extend([round(x, 1), round(y, 1)])
                if len(pts) >= 4:
                    self.river_segs.append({"name": canon, "rank": rank, "pts": pts})

        # Roads: Expressways (0) and A-Grade Highways (1)
        hw = tags.get("highway")
        if hw in ("motorway", "trunk", "primary"):
            ref = tags.get("ref") or ""
            is_exp = hw == "motorway" or ref.upper().startswith("E0") or ref.upper().startswith("E 0")
            cls_idx = 0 if is_exp else 1
            route = ref.split(";")[0].strip() if ref else (tags.get("name") or None)
            if route and len(route) > 18:
                route = route[:18]
            self._rasterize_line(coords, is_road=True, cls_idx=cls_idx, route=route)

        # Railways
        if tags.get("railway") == "rail" and tags.get("service") not in ("siding", "yard", "spur"):
            name = (tags.get("name") or "").lower()
            tier = 0 if any(k in name for k in ("main", "coastal", "northern", "puttalam")) else 1
            self._rasterize_line(coords, is_road=False, cls_idx=tier, route=None)

    def _rasterize_line(self, coords: list[tuple[float, float]], is_road: bool, cls_idx: int, route: str | None) -> None:
        prev_c = -1
        for lon, lat in coords:
            c, _, _ = self._cell_xy(lon, lat)
            if c < 0:
                prev_c = -1
                continue
            if prev_c >= 0 and c != prev_c:
                walk = hex_line_walk(self.grid, prev_c, c)
                for a, b in zip(walk, walk[1:]):
                    if a == b or b not in self.grid.neighbours(a):
                        continue
                    if self.owner[a] < 0 and self.owner[b] < 0:
                        continue
                    pair = (a, b) if a < b else (b, a)
                    if is_road:
                        cur = self.road_links.get(pair)
                        if cur is None or cls_idx < cur[0] or (cls_idx == cur[0] and not cur[1] and route):
                            self.road_links[pair] = (cls_idx, route)
                    else:
                        cur = self.rail_links.get(pair)
                        if cur is None or cls_idx < cur:
                            self.rail_links[pair] = cls_idx
            prev_c = c


def _parse_mw(raw: str) -> float | None:
    if not raw:
        return None
    s = raw.strip().lower().replace(",", "")
    try:
        if "gw" in s:
            return round(float(s.split("gw")[0].strip()) * 1000.0, 1)
        if "mw" in s:
            return round(float(s.split("mw")[0].strip()), 1)
        if "kw" in s:
            return round(float(s.split("kw")[0].strip()) / 1000.0, 2)
        return round(float(s.split()[0]), 1)
    except Exception:
        return None


def _parse_int(raw: str | None) -> int | None:
    if not raw:
        return None
    try:
        return int(raw.replace(",", "").strip().split()[0])
    except Exception:
        return None


def classify_landcover(grid_data: dict, h: SriLankaOSMHandler) -> tuple[list[int], dict[str, list[int]], list[int]]:
    """Combine real OSM land-use/building signals with Copernicus DEM elevation & Sri Lanka climate zones."""
    n = len(grid_data["owner"])
    owner = grid_data["owner"]
    water = list(grid_data["water"])
    elev = grid_data["elev"]
    lons = grid_data["cell_lons"]
    lats = grid_data["cell_lats"]

    cover = [0] * n
    pct = {k: [0] * n for k in ("forest", "crop", "pasture", "grass", "shrub", "wetland", "developed")}

    for i in range(n):
        if owner[i] < 0:
            continue
        lon, lat = lons[i], lats[i]
        z = elev[i]

        # Sri Lanka climatic zone heuristic (real geography):
        # Wet Zone: SW quadrant (lat < 7.65 and lon < 80.75) + Central Highlands (z >= 500)
        # Intermediate Zone: transitional belt around highlands & Kurunegala/Badulla
        # Dry Zone: North, North-Central, East, and SE (Hambantota/Moneragala)
        is_wet = (lat < 7.55 and lon < 80.72) or (z >= 600 and lon < 81.15)
        is_highland = z >= 900
        is_mid_hill = 350 <= z < 900

        # Raw weights from OSM + eco-geographic baseline
        bldg = h.buildings[i]
        u_sig = h.urban_lu[i] * 8 + min(100, bldg * 0.25)
        tea_sig = h.tea_lu[i] * 14
        pad_sig = h.paddy_lu[i] * 10
        for_sig = h.forest_lu[i] * 10
        scr_sig = h.scrub_lu[i] * 10
        wet_sig = h.wetland_lu[i] * 16
        wat_sig = h.water_lu[i] * 12

        # Baseline eco-shares (blend with OSM observations)
        w_dev = u_sig
        w_crop = pad_sig + (22 if not is_highland else 4)
        w_past = tea_sig + (36 if is_highland else (18 if is_mid_hill and is_wet else 4))
        w_for = for_sig + (38 if is_highland else (32 if is_wet else 26))
        w_shr = scr_sig + (28 if not is_wet and not is_highland else 6)
        w_grs = (12 if is_highland else 8)
        w_wet = wet_sig + (10 if (z <= 12 and wat_sig > 0) else 2)

        # Normalize to 100
        tot = w_dev + w_crop + w_past + w_for + w_shr + w_grs + w_wet
        p_dev = int(round(100 * w_dev / tot))
        p_crop = int(round(100 * w_crop / tot))
        p_past = int(round(100 * w_past / tot))
        p_for = int(round(100 * w_for / tot))
        p_shr = int(round(100 * w_shr / tot))
        p_grs = int(round(100 * w_grs / tot))
        p_wet = max(0, 100 - (p_dev + p_crop + p_past + p_for + p_shr + p_grs))

        pct["developed"][i] = p_dev
        pct["crop"][i] = p_crop
        pct["pasture"][i] = p_past
        pct["forest"][i] = p_for
        pct["shrub"][i] = p_shr
        pct["grass"][i] = p_grs
        pct["wetland"][i] = p_wet

        # Dominant cover id (matches usaciv renderer cover ids 1..9)
        if p_dev >= 28 or bldg >= 450:
            cover[i] = 9  # Urban
        elif p_wet >= 28 or (z <= 5 and h.wetland_lu[i] >= 2):
            cover[i] = 8  # Coastal Lagoon / Wetland
        elif p_past >= max(p_crop, p_for, p_shr) or (is_highland and tea_sig > 0):
            cover[i] = 6  # Tea & Plantation Estates
        elif p_crop >= max(p_for, p_shr, p_past):
            cover[i] = 7  # Paddy & Cropland
        elif p_for >= p_shr:
            if is_highland:
                cover[i] = 2  # Montane / Cloud Forest
            elif is_wet:
                cover[i] = 1  # Tropical Rainforest
            else:
                cover[i] = 3  # Dry Monsoon Forest
        else:
            cover[i] = 4 if not is_highland else 5  # Dry Zone Scrub / Patana Grassland

    return cover, pct, water


def main() -> None:
    print("=== 02_enrich_data: Extracting OSM terrain, rivers & infrastructure ===")
    grid_data = json.loads((INTERIM_DIR / "grid.json").read_text(encoding="utf-8"))
    g = grid_data["grid"]
    grid = HexGrid(g["radius"], g["cols"], g["rows"])
    p = grid_data["projection"]
    proj = MapProjection(p["min_x"], p["max_y"], p["margin"])

    pbf_path = RAW_DIR / "sri-lanka-latest.osm.pbf"
    if not pbf_path.exists():
        raise FileNotFoundError(f"Missing {pbf_path}. Run pipeline/00_fetch_data.py first.")

    handler = SriLankaOSMHandler(proj, grid, grid_data["owner"])
    print(f"  Streaming {pbf_path.name} ({pbf_path.stat().st_size / 1e6:.1f} MB)...")
    handler.apply_file(str(pbf_path), locations=True)

    print(
        f"  Extracted: {len(handler.road_links)} road links, {len(handler.rail_links)} rail links, "
        f"{len(handler.river_segs)} river segs, {len(handler.power_plants)} power plants, "
        f"{len(handler.ports)} ports, {len(handler.airports)} airports, "
        f"{len(handler.universities)} universities, {len(handler.parks)} parks, "
        f"{len(handler.military)} military, {len(handler.mines)} mines"
    )

    cover, pct, water = classify_landcover(grid_data, handler)

    # Compact worship religions per cell (dominant religion id or None)
    dominant_rel = []
    for i in range(grid.size):
        cnt = handler.worship_rel.get(i)
        if cnt:
            dominant_rel.append(cnt.most_common(1)[0][0])
        else:
            dominant_rel.append(None)

    roads = [[a, b, cls_idx, route] for (a, b), (cls_idx, route) in sorted(handler.road_links.items())]
    rail = [[a, b, tier] for (a, b), tier in sorted(handler.rail_links.items())]

    enriched = {
        "cover": cover,
        "pct": pct,
        "water": water,
        "buildings": handler.buildings,
        "worship_cnt": handler.worship_cnt,
        "dominant_rel": dominant_rel,
        "tourism_cnt": handler.tourism_cnt,
        "heritage_cnt": handler.heritage_cnt,
        "uni_cnt": handler.uni_cnt,
        "roads": roads,
        "rail": rail,
        "rivers": handler.river_segs,
        "power_plants": handler.power_plants,
        "ports": handler.ports,
        "airports": handler.airports,
        "universities": handler.universities,
        "parks": handler.parks,
        "military": handler.military,
        "mines": handler.mines,
        "places": handler.places,
    }

    out_path = INTERIM_DIR / "enriched.json"
    out_path.write_text(json.dumps(enriched), encoding="utf-8")
    print(f"  Wrote {out_path} ({out_path.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
