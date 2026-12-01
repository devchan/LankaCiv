"""Step 3.1: Build the Sri Lanka 4-5 km hex grid clipped to GADM boundaries.

Assigns every hex its:
  - Province (owner: 0..8, or -1 for water)
  - District (county: 0..24, or -1 for water)
  - DS Division (ds_div: 0..322, or -1 for water)
  - Water class (0 land, 1 ocean, 2 coast)
  - Real Copernicus DEM 90m elevation (fetched & cached via Open-Meteo Elevation API)

Outputs ./pipeline/interim/grid.json
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import requests
from shapely.geometry import Point
from shapely.ops import unary_union

from geo_grid import AlbersLKA, HexGrid, MapProjection

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "raw_data"
INTERIM_DIR = ROOT / "pipeline" / "interim"
INTERIM_DIR.mkdir(parents=True, exist_ok=True)

# 9 Provinces of Sri Lanka (official order)
PROVINCES = [
    {"fips": "1", "abbr": "WP", "name": "Western"},
    {"fips": "2", "abbr": "CP", "name": "Central"},
    {"fips": "3", "abbr": "SP", "name": "Southern"},
    {"fips": "4", "abbr": "NP", "name": "Northern"},
    {"fips": "5", "abbr": "EP", "name": "Eastern"},
    {"fips": "6", "abbr": "NW", "name": "North Western"},
    {"fips": "7", "abbr": "NC", "name": "North Central"},
    {"fips": "8", "abbr": "UV", "name": "Uva"},
    {"fips": "9", "abbr": "SG", "name": "Sabaragamuwa"},
]
PROV_IDX = {p["abbr"]: i for i, p in enumerate(PROVINCES)}

# Mapping from GADM NAME_1 (25 Districts) -> (display_name, geoid, province_abbr)
DISTRICT_META = {
    "Colombo": ("Colombo", "11", "WP"),
    "Gampaha": ("Gampaha", "12", "WP"),
    "Kalutara": ("Kalutara", "13", "WP"),
    "Kandy": ("Kandy", "21", "CP"),
    "Matale": ("Matale", "22", "CP"),
    "NuwaraEliya": ("Nuwara Eliya", "23", "CP"),
    "Galle": ("Galle", "31", "SP"),
    "Matara": ("Matara", "32", "SP"),
    "Hambantota": ("Hambantota", "33", "SP"),
    "Jaffna": ("Jaffna", "41", "NP"),
    "Mannar": ("Mannar", "42", "NP"),
    "Vavuniya": ("Vavuniya", "43", "NP"),
    "Mullaitivu": ("Mullaitivu", "44", "NP"),
    "Kilinochchi": ("Kilinochchi", "45", "NP"),
    "Batticaloa": ("Batticaloa", "51", "EP"),
    "Ampara": ("Ampara", "52", "EP"),
    "Trincomalee": ("Trincomalee", "53", "EP"),
    "Kurunegala": ("Kurunegala", "61", "NW"),
    "Puttalam": ("Puttalam", "62", "NW"),
    "Anuradhapura": ("Anuradhapura", "71", "NC"),
    "Polonnaruwa": ("Polonnaruwa", "72", "NC"),
    "Badulla": ("Badulla", "81", "UV"),
    "Moneragala": ("Moneragala", "82", "UV"),
    "Ratnapura": ("Ratnapura", "91", "SG"),
    "Kegalle": ("Kegalle", "92", "SG"),
}

HEX_RADIUS_KM = 2.5  # Flat-to-flat width = 4.33 km, area ~16.24 km², ~4,000 land hexes
MARGIN_KM = 32.0     # Coastal/ocean margin around Sri Lanka


def fetch_elevations(coords_lat_lon: list[tuple[float, float]], cache_path: Path) -> list[float]:
    """Fetch Copernicus DEM 90m elevation via Open-Meteo Elevation API in batches of 100."""
    cache: dict[str, float] = {}
    if cache_path.exists():
        cache = json.loads(cache_path.read_text(encoding="utf-8"))

    keys = [f"{lat:.4f},{lon:.4f}" for lat, lon in coords_lat_lon]
    missing = [(k, lat, lon) for k, (lat, lon) in zip(keys, coords_lat_lon) if k not in cache]
    if missing:
        print(f"  Fetching Copernicus DEM 90m elevation for {len(missing)} land hexes...")
        session = requests.Session()
        batch_size = 100
        for i in range(0, len(missing), batch_size):
            batch = missing[i : i + batch_size]
            lats = ",".join(f"{lat:.4f}" for _, lat, _ in batch)
            lons = ",".join(f"{lon:.4f}" for _, _, lon in batch)
            url = f"https://api.open-meteo.com/v1/elevation?latitude={lats}&longitude={lons}"
            for attempt in range(6):
                try:
                    r = session.get(url, timeout=30)
                    if r.status_code == 429:
                        wait_s = 6.0 * (attempt + 1)
                        print(f"    [429 rate-limit] sleeping {wait_s:.0f}s...")
                        time.sleep(wait_s)
                        continue
                    r.raise_for_status()
                    vals = r.json().get("elevation", [])
                    if len(vals) == len(batch):
                        for (k, _, _), v in zip(batch, vals):
                            cache[k] = float(v) if v is not None else 0.0
                        break
                except Exception as exc:
                    if attempt == 5:
                        raise RuntimeError(f"Elevation fetch failed at batch {i}: {exc}") from exc
                    time.sleep(3.0 * (attempt + 1))
            time.sleep(0.35)
            if (i // batch_size) % 5 == 4:
                cache_path.write_text(json.dumps(cache), encoding="utf-8")
                print(f"    ... {min(i + batch_size, len(missing))}/{len(missing)} done")
        cache_path.write_text(json.dumps(cache), encoding="utf-8")
        print(f"  Cached {len(cache)} elevations -> {cache_path.name}")
    else:
        print(f"  [cached] Using {len(cache)} elevations from {cache_path.name}")

    return [cache[k] for k in keys]


def main() -> None:
    print("=== 01_build_grid: Building Sri Lanka hex grid ===")
    gdf_dist = gpd.read_file(RAW_DIR / "gadm41_LKA_1.json")
    gdf_ds = gpd.read_file(RAW_DIR / "gadm41_LKA_2.json")

    # Sort districts by official geoid
    gdf_dist["geoid"] = gdf_dist["NAME_1"].map(lambda n: DISTRICT_META[n][1])
    gdf_dist["display_name"] = gdf_dist["NAME_1"].map(lambda n: DISTRICT_META[n][0])
    gdf_dist["prov_abbr"] = gdf_dist["NAME_1"].map(lambda n: DISTRICT_META[n][2])
    gdf_dist["prov_idx"] = gdf_dist["prov_abbr"].map(PROV_IDX)
    gdf_dist = gdf_dist.sort_values("geoid").reset_index(drop=True)

    # Sort DS divisions cleanly
    gdf_ds["dist_geoid"] = gdf_ds["NAME_1"].map(lambda n: DISTRICT_META[n][1])
    gdf_ds["prov_abbr"] = gdf_ds["NAME_1"].map(lambda n: DISTRICT_META[n][2])
    gdf_ds = gdf_ds.sort_values(["dist_geoid", "NAME_2"]).reset_index(drop=True)

    # Compute projection bounds from Sri Lanka landmass
    albers = AlbersLKA()
    min_lon, min_lat, max_lon, max_lat = gdf_dist.total_bounds
    xs, ys = [], []
    for lon in np.linspace(min_lon, max_lon, 20):
        for lat in np.linspace(min_lat, max_lat, 20):
            ax, ay = albers(float(lon), float(lat))
            xs.append(ax)
            ys.append(ay)
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)

    proj = MapProjection(min_x=min_x, max_y=max_y, margin=MARGIN_KM)
    width = (max_x - min_x) + 2 * MARGIN_KM
    height = (max_y - min_y) + 2 * MARGIN_KM
    grid = HexGrid.covering(width, height, HEX_RADIUS_KM)
    print(f"  Map: {width:.1f} x {height:.1f} km | Grid: {grid.cols} x {grid.rows} = {grid.size} cells (R={grid.radius} km)")

    # Build GeoDataFrame of all hex cell centers in WGS84
    cell_lons = np.empty(grid.size, dtype=np.float64)
    cell_lats = np.empty(grid.size, dtype=np.float64)
    for idx in range(grid.size):
        cx, cy = grid.center_idx(idx)
        lon, lat = proj.inverse(cx, cy)
        cell_lons[idx] = lon
        cell_lats[idx] = lat

    pts_gdf = gpd.GeoDataFrame(
        {"cell": np.arange(grid.size)},
        geometry=[Point(lon, lat) for lon, lat in zip(cell_lons, cell_lats)],
        crs="EPSG:4326",
    )

    # Spatial join with Districts (25)
    j_dist = gpd.sjoin(pts_gdf, gdf_dist[["geoid", "prov_idx", "geometry"]], how="left", predicate="within")
    j_dist = j_dist.drop_duplicates(subset=["cell"]).set_index("cell")

    owner = [-1] * grid.size
    county = [-1] * grid.size
    dist_geoid_to_idx = {row["geoid"]: int(i) for i, row in gdf_dist.iterrows()}
    for idx, row in j_dist.iterrows():
        if not np.isnan(row["prov_idx"]):
            owner[int(idx)] = int(row["prov_idx"])
            county[int(idx)] = dist_geoid_to_idx[row["geoid"]]

    # Spatial join with DS Divisions (323)
    j_ds = gpd.sjoin(pts_gdf, gdf_ds[["GID_2", "geometry"]], how="left", predicate="within")
    j_ds = j_ds.drop_duplicates(subset=["cell"]).set_index("cell")
    ds_id_to_idx = {row["GID_2"]: int(i) for i, row in gdf_ds.iterrows()}
    ds_div = [-1] * grid.size
    for idx, row in j_ds.iterrows():
        gid = row["GID_2"]
        if isinstance(gid, str) and gid in ds_id_to_idx:
            ds_div[int(idx)] = ds_id_to_idx[gid]

    land_cells = [i for i, o in enumerate(owner) if o >= 0]
    print(f"  Land cells: {len(land_cells)} | Water cells: {grid.size - len(land_cells)}")

    # Ensure every District has at least 1 land cell (sanity check)
    dist_counts = np.bincount([c for c in county if c >= 0], minlength=len(gdf_dist))
    assert (dist_counts > 0).all(), f"Empty districts: {np.where(dist_counts == 0)}"

    # Water classification: 0 = land, 2 = coast (within 2 hexes of land), 1 = deep ocean
    water = [0 if owner[i] >= 0 else 1 for i in range(grid.size)]
    ring1 = set()
    for i in land_cells:
        for nb in grid.neighbours(i):
            if water[nb] == 1:
                water[nb] = 2
                ring1.add(nb)
    for i in ring1:
        for nb in grid.neighbours(i):
            if water[nb] == 1:
                # Second coastal shelf ring
                water[nb] = 2

    # Fetch real Copernicus DEM 90m elevations for all land cells
    land_lat_lon = [(float(cell_lats[i]), float(cell_lons[i])) for i in land_cells]
    land_elevs = fetch_elevations(land_lat_lon, RAW_DIR / "elevation_cache.json")

    elev = [-1200] * grid.size
    elev_max = [0] * grid.size
    for i, e_val in zip(land_cells, land_elevs):
        ei = max(0, int(round(e_val)))
        elev[i] = ei
        elev_max[i] = ei

    # Bathymetry depth gradient for ocean/coast hexes (BFS distance from land)
    dist_sea = [0 if owner[i] >= 0 else 999 for i in range(grid.size)]
    frontier = list(land_cells)
    step = 0
    while frontier:
        step += 1
        nxt = []
        for i in frontier:
            for nb in grid.neighbours(i):
                if dist_sea[nb] > step:
                    dist_sea[nb] = step
                    nxt.append(nb)
        frontier = nxt
    for i in range(grid.size):
        if owner[i] < 0:
            d = dist_sea[i]
            # Shallow continental shelf around Sri Lanka (Palk Strait especially shallow)
            if d == 1:
                elev[i] = -25
            elif d == 2:
                elev[i] = -85
            elif d == 3:
                elev[i] = -260
            else:
                elev[i] = -min(3500, 260 + (d - 3) * 320)

    # Relief classification (0 flat, 1 hills, 2 mountains, 3 alpine peaks)
    # Sri Lanka Central Highlands reach 2,524 m (Pidurutalagala)
    relief = [0] * grid.size
    for i in land_cells:
        z = elev[i]
        nb_elevs = [elev[nb] for nb in grid.neighbours(i) if owner[nb] >= 0]
        spread = (max(nb_elevs) - min(nb_elevs)) if nb_elevs else 0
        if z >= 1500 or (z >= 1200 and spread >= 500):
            relief[i] = 3
        elif z >= 750 or (z >= 450 and spread >= 350):
            relief[i] = 2
        elif z >= 220 or spread >= 150:
            relief[i] = 1
        else:
            relief[i] = 0

    # Compute District land areas (km²) and centroids
    gdf_dist_ea = gdf_dist.to_crs("EPSG:5235")  # SL99 / Sri Lanka Grid 1999 (metres)
    counties_list = []
    for i, row in gdf_dist.iterrows():
        area_km2 = round(float(gdf_dist_ea.geometry.iloc[i].area / 1e6), 1)
        cent = row.geometry.centroid
        cx, cy = proj(float(cent.x), float(cent.y))
        c_cell = grid.cell_at(cx, cy)
        if c_cell < 0 or county[c_cell] != i:
            # Fallback to land cell of this district closest to centroid
            d_cells = [k for k in land_cells if county[k] == i]
            c_cell = min(d_cells, key=lambda k: math.hypot(grid.center_idx(k)[0] - cx, grid.center_idx(k)[1] - cy))
        counties_list.append({
            "geoid": row["geoid"],
            "name": f"{row['display_name']} District",
            "short": row["display_name"],
            "province": row["prov_abbr"],
            "prov_idx": int(row["prov_idx"]),
            "land_km2": area_km2,
            "centroid_lon": round(float(cent.x), 5),
            "centroid_lat": round(float(cent.y), 5),
            "cell": int(c_cell),
        })

    ds_list = []
    for i, row in gdf_ds.iterrows():
        ds_list.append({
            "id": row["GID_2"],
            "name": row["NAME_2"],
            "district": row["dist_geoid"],
            "province": row["prov_abbr"],
        })

    out = {
        "grid": grid.to_dict(),
        "width": round(width, 2),
        "height": round(height, 2),
        "margin": MARGIN_KM,
        "projection": proj.to_dict(),
        "states": PROVINCES,
        "counties": counties_list,
        "ds_divisions": ds_list,
        "owner": owner,
        "county": county,
        "ds_div": ds_div,
        "water": water,
        "elev": elev,
        "elev_max": elev_max,
        "relief": relief,
        "cell_lons": [round(float(x), 5) for x in cell_lons],
        "cell_lats": [round(float(y), 5) for y in cell_lats],
    }

    out_path = INTERIM_DIR / "grid.json"
    out_path.write_text(json.dumps(out), encoding="utf-8")
    print(f"  Wrote {out_path} ({out_path.stat().st_size / 1e6:.2f} MB)")
    print(f"  Elevation stats (land): min={min(land_elevs):.0f}m, max={max(land_elevs):.0f}m, median={np.median(land_elevs):.0f}m")
    print(f"  Relief counts: flat={relief.count(0)-grid.size+len(land_cells)}, hills={relief.count(1)}, mtns={relief.count(2)}, peaks={relief.count(3)}")


if __name__ == "__main__":
    main()
