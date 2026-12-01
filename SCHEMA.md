# LankaCiv Data Schemas (`web/data/*.json`)

Reverse-engineered from `usaciv` (`usaciv_ref/usaciv/docs/DATA_CONTRACTS.md` and `web/js/*`) and adapted for Sri Lanka.

## Coordinate System & Hex Grid

- **Projection:** Equal-area conic (Albers Equal-Area centered on Sri Lanka: `lat1=6.5, lat2=9.2, lat0=7.8731, lon0=80.7718`), shifted so top-left is `(0, 0)` in **map km** with `y` pointing **down**.
- **Hex Grid:** Pointy-top **odd-r** offset layout (`pipeline/core/hexgrid.py` ⇄ `web/js/hex.js`).
  - Cell `(col, row)` index: `row * cols + col`
  - Center: `x = sqrt(3) * radius * (col + 0.5 * (row & 1))`, `y = 1.5 * radius * row`
  - Sri Lanka grid: `radius = 2.5` km (hex flat-to-flat width `4.33` km, area `~16.24 km²`), yielding ~4,000 Sri Lanka land cells (~9,000 total grid cells including coastal/ocean margin).
- **Null Convention:** `null` always means unknown/no data; never substitute `0` for missing data.

## Administrative Hierarchy Mapping (`usaciv` → `LankaCiv`)

| `usaciv` concept | `LankaCiv` equivalent | Count |
|---|---|---|
| `states` (US States) | **Provinces** of Sri Lanka (`WP`, `CP`, `SP`, `NP`, `EP`, `NW`, `NC`, `UV`, `SG`) | 9 |
| `counties` (US Counties) | **Districts** of Sri Lanka (Colombo, Gampaha, Kandy, Galle, Jaffna, etc.) | 25 |
| Sub-county / DS Divisions | **Divisional Secretariat (DS) Divisions** (per-cell `ds_div` lookup & search) | 331 |
| `cities` (CBSAs / Metros) | **Major Sri Lankan Cities & Urban Centers** | ~25 |

---

## Core Files (Loaded at Startup)

### 1. `world.json`
```jsonc
{
  "version": 2,
  "grid": { "radius": 2.5, "cols": 68, "rows": 135 },
  "width": 290.0,
  "height": 500.0,
  "margin": 25.0,
  "projection": { "lat1": 6.5, "lat2": 9.2, "lat0": 7.8731, "lon0": 80.7718, "min_x": 0.0, "max_y": 0.0, "margin": 25.0 },
  "owner": [int],      // -1 water, -2 foreign land, >= 0 index into `states` (Provinces)
  "county": [int],     // index into `counties` (Districts), -1 if water/none
  "ds_div": [int],     // index into `ds_divisions` (331 DS Divisions), -1 if water/none
  "elev": [int],       // metres (land >= 0, ocean <= 0)
  "elev_max": [int],   // max elevation in hex (metres, 0 for water)
  "water": [int],      // 0 land, 1 ocean, 2 coast (adjacent to land), 3 lake/reservoir/lagoon
  "relief": [int],     // 0 flat, 1 hills, 2 mountains, 3 peaks (Central Highlands)
  "cover": [int],      // dominant land-cover id (0..11, matches `tables.cover`)
  "pct": {             // 0..100 integer shares per cell
    "forest": [int], "crop": [int], "pasture": [int], "grass": [int],
    "shrub": [int], "wetland": [int], "developed": [int]
  },
  "tables": {
    "water":  [{ "id": 0, "name": "Land" }, ...],
    "relief": [{ "id": 0, "name": "Flat", "rule": "..." }, ...],
    "cover":  [{ "id": 1, "key": "forest_deciduous", "name": "Tropical Rainforest", "color": "#...", "rule": "..." }, ...]
  },
  "states": [{ "fips": "1", "abbr": "WP", "name": "Western Province" }],
  "counties": [{ "geoid": "11", "name": "Colombo District", "province": "WP" }],
  "ds_divisions": [{ "id": "LKA.1.1.1", "name": "Colombo", "district": "11", "province": "WP" }],
  "rivers": [{ "name": "Mahaweli Ganga", "rank": 1, "pts": [x0, y0, x1, y1, ...] }]
}
```
Cover IDs (fixed by renderer): `0 none`, `1 forest_deciduous` (Wet Zone Rainforest), `2 forest_evergreen` (Montane/Cloud Forest), `3 forest_mixed` (Dry Monsoon Forest), `4 scrub` (Dry Zone Scrub), `5 grassland` (Patana/Savanna), `6 pasture` (Tea & Plantation Estates), `7 cropland` (Paddy & Cropland), `8 wetland` (Coastal Lagoon/Mangrove), `9 urban` (Urban/Built-up), `10 barren`, `11 ice`.

### 2. `cities.json`
Sorted by `population` descending:
```jsonc
[
  {
    "id": "LK-CMB",
    "name": "Colombo",
    "full": "Colombo Metropolitan Area, Western Province",
    "states": ["WP"],
    "metro": true,
    "capital": true,
    "x": 120.4, "y": 345.2,
    "cell": 4123,
    "population": 2324349,
    "employed": 980000,
    "yields": { "food": 18000, "production": 240000, "gold": 28500000000, "science": 115000, "culture": 62000 },
    "jobs": { "agriculture": 18000, "manufacturing": 180000, "trade": 210000, "services": 320000, "finance": 95000, "education_health": 85000, "public_admin": 72000 },
    "median_income": 9200,
    "median_rent": 380,
    "home_value": 125000,
    "unemployment": 0.042,
    "rent_burden": 0.28,
    "gdp": 28500000000,
    "gdp_year": 2023,
    "gdp_by_industry": { "agriculture": 4.2e8, "manufacturing": 7.1e9, "services": 2.1e10 },
    "growth": 0.032,
    "growth_years": [2012, 2024],
    "counties": ["11"],
    "footprint": [4122, 4123, 4124],
    "pop_series": { "2012": 2324349, "2024": 2398000 },
    "ranks": { "population": 1, "gdp": 1, "gdp_per_capita": 1, "growth": 8, "food": 12, "production": 1, "gold": 1, "science": 1, "culture": 1 },
    "peers": ["LK-GMP", "LK-KDY", "LK-GAL", "LK-KUR", "LK-JAF"]
  }
]
```

### 3. `states.json` (9 Provinces)
Same order as `world.json["states"]`. Economic fields matching a city plus:
- `fips`, `abbr`, `name`
- `growth`, `growth_years`, `ranks: { yieldKey: 1..9 }`
- `label: { x, y, angle, size }`
- `land: { forest, crop, pasture, grass, shrub, wetland, developed }` (0..1 fractions)
- `energy: { unit: "MW", total, by_type: { hydro, coal_plant, thermal_oil, wind, solar }, sites: { ... }, note }`

### 4. `nation.json`
```jsonc
{
  "vintage": "DCS Census & CBSL Estimates (2023–2024)",
  "year": 2024,
  "gdp_vintage": "CBSL Provincial GDP Estimates, 2023",
  "nation": { /* same economic shape as a city */ },
  "yields": [
    { "key": "food", "icon": "y-food", "emoji": "🌾", "label": "Food", "color": "#7fbf3f", "unit": "workers", "description": "..." },
    { "key": "production", "icon": "y-prod", "emoji": "⚙️", "label": "Production", "color": "#d9822b", "unit": "workers", "description": "..." },
    { "key": "gold", "icon": "y-gold", "emoji": "🪙", "label": "Gold", "color": "#e8c448", "unit": "usd", "description": "..." },
    { "key": "science", "icon": "y-sci", "emoji": "🔬", "label": "Science", "color": "#58a6ff", "unit": "workers", "description": "..." },
    { "key": "culture", "icon": "y-cult", "emoji": "🎭", "label": "Culture", "color": "#c07ae8", "unit": "workers", "description": "..." }
  ],
  "industries": { "agriculture": "Agriculture, Tea, Paddy & Fisheries", ... }
}
```

### 5. `lenses.json`
```jsonc
{
  "vintage": "Sri Lanka Open Geospatial & DCS/CBSL Data (2024)",
  "groups": [
    { "id": "people", "name": "People" },
    { "id": "prosperity", "name": "Economy & Gold" },
    { "id": "knowledge", "name": "Knowledge" },
    { "id": "energy", "name": "Power & Transport" },
    { "id": "hazards", "name": "Hazards" },
    { "id": "land", "name": "Land & Crops" }
  ],
  "lenses": [
    {
      "id": "density", "group": "people", "name": "Population", "icon": "l-people", "emoji": "👥",
      "unit": "people / km²", "format": "int|usd|pct|float|category",
      "scale": "log|linear", "domain": [min, max], "ramp": ["#...", "..."],
      "higher_is": "good|bad|neutral", "source": "dcs_census", "description": "...",
      "values": [number|null],
      "note": "..."
    }
  ]
}
```

### 6. `resources.json`
```jsonc
{
  "types": [
    { "id": "tea", "name": "Ceylon Tea", "category": "agri", "emoji": "🍵", "icon": "r-tea", "color": "#4ea832", "unit": "estates", "description": "...", "source": "osm_lka" }
  ],
  "items": [
    { "type": "tea", "name": "Nuwara Eliya High-Grown Tea", "x": 150.2, "y": 310.4, "cell": 3402, "value": 45, "detail": "...", "state": "CP", "cbsa": "LK-NWE" }
  ],
  "summary": { "note": "...", "national": { ... }, "states": { ... } }
}
```

### 7. `sources.json`
List of `{ id, title, publisher, homepage, license, description, used_for, vintage, files: [{ file, url, retrieved, sha256, bytes }] }` used by the Almanac.

---

## Optional & Extension Files

### 8. `counties.json` (25 Districts — Lazy Loaded by Explorer & Advisors)
Column-oriented table (`vintage`, `fields`, `columns`, `rows`) with one row per Sri Lankan District in `world.json["counties"]` order. Includes `geoid`, `name`, `state` (Province abbr), `population`, `land_km2`, `density`, `income`, `poverty`, `bachelors`, `forest`, `crop`, `pasture`, `developed`, `cbsa`, `cell`, plus Sri Lanka metrics (`tea_paddy_pct`, `tourism_sites`, `flood_risk`, `power_mw`, `faith`, `faith_tradition`, `amenities`, `disasters`).

### 9. `infrastructure.json` (Eager)
- `roads`: `[[cell_a, cell_b, class_idx, route_name], ...]` (`0` = Expressway E01/E02/E03/E04, `1` = A-Grade Highway)
- `rail`: `[[cell_a, cell_b, tier_idx], ...]` (`0` = Main/Coastal/Northern Line, `1` = Up-Country/Branch Line)
- `ports`: Colombo, Hambantota, Trincomalee, Galle, Oluvil, Kankesanthurai
- `airports`: BIA (CMB), Mattala (HRI), Ratmalana (RML), Jaffna (JAF), Batticaloa (BTC), Sigiriya (GIU)

### 10. `wonders.json` (Eager)
Natural, heritage, engineering, and university wonders: Sigiriya, Temple of the Tooth (Sri Dalada Maligawa), Galle Fort, Ruwanwelisaya, Parakrama Samudra, Sinharaja Forest Reserve, Victoria Dam, Lotus Tower, Yala National Park, Wilpattu National Park, Horton Plains, University of Peradeniya, University of Colombo, University of Moratuwa.

### 11. `trade.json` (Eager)
Inter-provincial freight & economic corridors (Colombo–Kandy, Colombo–Galle/Hambantota, Colombo–Jaffna, Colombo–Trincomalee, Colombo–Kurunegala/Anuradhapura, Kandy–Badulla, etc.) with `zones`, `routes` (path of hex cells along road/rail links), `modes`, `commodities`.

### 12. `citizens.json` (Lazy — City View)
Per-city breakdown of `workforce` (20 figures), `age` (10 figures), `commute` (10 figures), `education`, `nativity`, `specialists`, and `reliable`.

### 13. `districts.json` (Lazy — City View & Advisors)
Per-city and per-district specialization badges (`Harbor`, `Commercial hub`, `Campus`, `Industrial zone`, `Theater square`, `Entertainment complex`, `Aerodrome`, `Government plaza`, `Aqueduct & dam`) using location quotients (LQ) and `catalog` definitions.

### 14. `military.json` (Eager) & `disasters.json` (Lazy)
- `military.json`: Sri Lanka Armed Forces bases/installations (Trincomalee Naval Dockyard, Palaly, Katunayake Air Base, Diyatalawa, Panagoda, Hingurakgoda, etc.) and provincial summaries.
- `disasters.json`: Flood, landslide, drought, and cyclone hazard records by District & Province (matching the Advisor & Hazards lens).
