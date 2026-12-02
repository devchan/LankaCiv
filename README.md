# LankaCiv — Sri Lanka as a 4X Strategy Map

> **Live Interactive Map:** [https://chanakadesilva.dev/lankaciv/index.html](https://chanakadesilva.dev/lankaciv/index.html)  
> **Portfolio:** [https://chanakadesilva.dev](https://chanakadesilva.dev) · [Project Case Study](https://chanakadesilva.dev/projects/lankaciv-sri-lanka-strategy-map/) · [Engineering Blog Post](https://chanakadesilva.dev/blog/building-lankaciv-real-data-map-sri-lanka/)

**LankaCiv** is an interactive, Civilization-style real-data map of **Sri Lanka**, ported end-to-end from Andrej Karpathy's MIT-licensed [`usaciv`](https://karpathy.ai/usaciv).

- **4,069 Sri Lanka land hexes** (`76 × 135` pointy-top odd-r grid, `R = 2.5 km`, ~4.3 km flat-to-flat) in an Albers equal-area projection centered on Sri Lanka (`7.8731°N, 80.7718°E`).
- **Real Open Data:** GADM v4.1 boundaries (9 Provinces, 25 Districts, 323 mapped DS Divisions), OpenStreetMap Sri Lanka extract (Geofabrik: expressways, A-grade highways, Sri Lanka Railways, major rivers, buildings, power plants, ports, airports, universities, parks & places of worship), Copernicus DEM 90m elevation (Central Highlands vs. coastal plains), and World Bank macroeconomic indicators.
- **Civilization Mechanics:** Yields (Food, Production, Gold, Science, Culture), 26 Sri Lankan cities with City View (citizens & industry districts), 15 Sri Lanka Wonders (Sigiriya, Temple of the Tooth, Galle Fort, Ruwanwelisaya, Parakrama Samudra, Sinharaja, Victoria Dam, Lotus Tower, Yala, Wilpattu, Horton Plains, Peradeniya/Colombo/Moratuwa universities), strategic & luxury resources (Ceylon Tea, Sapphires & Gems, Vein Graphite, Ceylon Cinnamon, Mineral Sands, Phosphate, Hydro/Coal/LNG/Wind/Solar power), 15 Map Lenses, Advisors, Almanac, Search (`/` or `Ctrl+K` across cities, provinces & DS divisions), and Explorer (table + scatter plot).

## Quick Start (Run Locally)

All built data bundles live in `./web/data/` and `./web/` is a self-contained static ES-module site (no bundler or npm build step required):

```bash
python3 -m http.server 8765 --directory web --bind 127.0.0.1
```

Then open [http://127.0.0.1:8765/](http://127.0.0.1:8765/) in your browser.

## Rebuild All Data From Scratch

Requires [`uv`](https://docs.astral.sh/uv/) (Python 3.11+):

```bash
# 1. Install ETL dependencies (geopandas, shapely, h3, osmium, pandas, numpy, requests)
uv sync

# 2. Fetch raw public datasets into ./raw_data/ (GADM, Geofabrik OSM PBF, World Bank API)
uv run python pipeline/00_fetch_data.py

# 3. Build the 4-5 km Sri Lanka hex grid & sample Copernicus DEM 90m elevations
uv run python pipeline/01_build_grid.py

# 4. Extract OSM terrain, rivers, expressways, railways & infrastructure POIs
uv run python pipeline/02_enrich_data.py

# 5. Generate all 15 LankaCiv JSON bundles in ./web/data/
uv run python pipeline/03_build_civ_json.py
```

## Automated Verification & Testing

```bash
# Validate all 15 web/data/*.json files against SCHEMA.md
uv run python pipeline/test_data.py

# Run headless Chromium end-to-end verification (with local server running on :8765)
uv run --with playwright python pipeline/test_e2e.py
```

## Documentation

- [`SCHEMA.md`](./SCHEMA.md) — Reverse-engineered JSON data contracts for all 15 `web/data/*.json` files.
- [`DATA_GAPS.md`](./DATA_GAPS.md) — Transparent log of fetched open datasets vs. official CBSL/DCS PDF tables and the geospatial proxies/estimates used.
- [`ATTRIBUTIONS.md`](./ATTRIBUTIONS.md) — Complete per-file license and author attributions for all datasets, Wikimedia Commons photographs, and upstream code.

## License & Legal Notice

- **Source Code:** Licensed under the [MIT License](./LICENSE) (preserving upstream `usaciv` copyright © 2026 Andrej Karpathy).
- **Geospatial & Statistical Data:**
  - **GADM v4.1** administrative boundaries are licensed for **academic and non-commercial use only** (if deploying commercially, replace with HDX/OCHA or OpenStreetMap boundaries).
  - **OpenStreetMap** data © OpenStreetMap contributors (**ODbL 1.0**).
  - **Copernicus DEM GLO-90** (via Open-Meteo) & **World Bank Open Data** (**CC BY 4.0**).
- **Media & Flags:** Original LankaCiv Golden Lotus crest, heraldic SVG flags, and 4X strategy illustrations are bundled locally alongside CC BY-SA / Public Domain Sri Lanka photographs from Wikimedia Commons (see [`ATTRIBUTIONS.md`](./ATTRIBUTIONS.md) for per-image photographer & license credits).
- **Non-Affiliation:** LankaCiv is an independent open-data visualization project and is **not affiliated with or endorsed by** the Government of Sri Lanka, Provincial Councils, or Take-Two Interactive / Firaxis Games. National and provincial flags are displayed solely for respectful geographic identification.
