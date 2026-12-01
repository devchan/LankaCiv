# LankaCiv — Licenses & Attributions (`ATTRIBUTIONS.md`)

LankaCiv is an independent open-data visualization project. It is **not affiliated with or endorsed by** the Government of Sri Lanka, Sri Lankan Provincial Councils, or Take-Two Interactive / Firaxis Games.

---

## 1. Upstream Code

- **usaciv** — Copyright © 2026 Andrej Karpathy, licensed under the **MIT License**. See [`LICENSE`](./LICENSE).

---

## 2. Geospatial & Statistical Datasets

| Dataset | Publisher | License | Notes |
|---|---|---|---|
| **GADM v4.1 Administrative Boundaries (LKA Levels 0–2)** | GADM (UC Davis) | **Academic & non-commercial use only** | Not licensed for commercial redistribution. Replace with HDX/OCHA or OSM boundaries if deploying commercially. |
| **OpenStreetMap Sri Lanka Extract** | © OpenStreetMap contributors (via Geofabrik) | **ODbL 1.0** | Roads, railways, rivers, landuse, buildings, power plants, ports, airports & POIs. |
| **Copernicus DEM GLO-90** | European Space Agency (via Open-Meteo Elevation API) | **Copernicus Open Access / CC BY 4.0** | 90 m elevation samples for 4,069 Sri Lanka hexes. |
| **World Bank Open Data (LKA)** | The World Bank Group | **CC BY 4.0** | National macroeconomic, demographic & sector employment indicators. |
| **DCS / CBSL / CEB / GSMB / NBRO Public Baselines** | Sri Lankan Public Agencies | Public statistical reference | Published baselines used for sub-national estimates (clearly marked `≈` in UI; see [`DATA_GAPS.md`](./DATA_GAPS.md)). |

---

## 3. Original LankaCiv Artwork & Vector Graphics

Created specifically for LankaCiv (MIT License):
- **Brand Crest:** `web/assets/brand/lankaciv-crest.svg` — original Golden Lotus (*Nelum*) & hexagonal cartographic seal.
- **Custom Map & Resource Art:** `web/js/icons.js` (Ceylon Tea, Blue Sapphire, Ceylon Cinnamon, Vein Graphite, Mineral Sands, Apatite Phosphate) and `web/js/render/art/sites.js` (Sigiriya, Great Stupa, Dalada Maligawa, Lotus Tower, Galle Fort, Ancient Wewa).
- **4X Strategy Illustrations (14 images):** `web/assets/brand/og-lankaciv.png`, `web/assets/wonders/lk-{sigiriya,dalada,galle-fort,ruwanwelisaya,sinharaja,yala,wilpattu,horton,udawalawe}.webp`, and `web/assets/cities/{colombo,kandy,galle,jaffna}.webp`.

---

## 3b. Official Unmodified Sri Lanka National & Provincial Flags (Wikimedia Commons)

All 10 flag files in `web/assets/flags/` are **unmodified** official flag files sourced from Wikimedia Commons and displayed solely for respectful geographic identification:

| Local Asset | Official Flag | Wikimedia Commons File | Author / Uploader | License |
|---|---|---|---|---|
| `web/assets/flags/LK.svg` | Flag of Sri Lanka | [File:Flag_of_Sri_Lanka.svg](https://commons.wikimedia.org/wiki/File:Flag_of_Sri_Lanka.svg) | Sri Lanka (vectorized by Zscout370, Mike Rohsopht) | Public domain |
| `web/assets/flags/WP.png` | Western Province | [File:Western_Province_Flag_(SRI_LANKA).png](https://commons.wikimedia.org/wiki/File:Western_Province_Flag_(SRI_LANKA).png) | Chamath237 | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) |
| `web/assets/flags/CP.png` | Central Province | [File:Flag_of_the_Central_Province_(Sri_Lanka).PNG](https://commons.wikimedia.org/wiki/File:Flag_of_the_Central_Province_(Sri_Lanka).PNG) | Trengarasu (ta.wikipedia) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) |
| `web/assets/flags/SP.png` | Southern Province | [File:Flag_of_the_Southern_Province_(Sri_Lanka).PNG](https://commons.wikimedia.org/wiki/File:Flag_of_the_Southern_Province_(Sri_Lanka).PNG) | Trengarasu (ta.wikipedia) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) |
| `web/assets/flags/NP.svg` | Northern Province | [File:Flag_of_the_Northern_Province.svg](https://commons.wikimedia.org/wiki/File:Flag_of_the_Northern_Province.svg) | Life of Riley | Public domain |
| `web/assets/flags/EP.png` | Eastern Province | [File:Eastern_Province_Flag_(SRI_LANKA).png](https://commons.wikimedia.org/wiki/File:Eastern_Province_Flag_(SRI_LANKA).png) | AlexR.L. | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) |
| `web/assets/flags/NW.svg` | North Western Province | [File:Flag_of_the_North_Western_Province_(Sri_Lanka).svg](https://commons.wikimedia.org/wiki/File:Flag_of_the_North_Western_Province_(Sri_Lanka).svg) | Uvants2 | Public domain |
| `web/assets/flags/NC.png` | North Central Province | [File:Flag_of_the_North_Central_Province_(Sri_Lanka).PNG](https://commons.wikimedia.org/wiki/File:Flag_of_the_North_Central_Province_(Sri_Lanka).PNG) | Trengarasu (ta.wikipedia) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) |
| `web/assets/flags/UV.svg` | Uva Province | [File:Flag_of_the_Uva_Province_(Sri_Lanka).svg](https://commons.wikimedia.org/wiki/File:Flag_of_the_Uva_Province_(Sri_Lanka).svg) | Uvants2 | Public domain |
| `web/assets/flags/SG.png` | Sabaragamuwa Province | [File:Flag_of_the_Sabaragamuwa_Province_(Sri_Lanka).PNG](https://commons.wikimedia.org/wiki/File:Flag_of_the_Sabaragamuwa_Province_(Sri_Lanka).PNG) | Trengarasu (ta.wikipedia) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) |

---

## 4. Wikimedia Commons / Wikipedia Photography Credits

The following 10 Sri Lanka landmark and city photographs were sourced from Wikimedia Commons / Wikipedia and adapted (cropped/resized to `800×450` WebP and lightly color-graded for visual consistency):

| Local Asset | Original File | Photographer / Author | License |
|---|---|---|---|
| `web/assets/wonders/lk-parakrama.webp` | [File:Reflection_of_the_sky_in_Parakrama_Samudraya.jpg](https://commons.wikimedia.org/wiki/File:Reflection_of_the_sky_in_Parakrama_Samudraya.jpg) | Udeshika Jayapali | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| `web/assets/wonders/lk-victoria-dam.webp` | [File:VictoriaDam-SriLanka-April2011-1.jpg](https://commons.wikimedia.org/wiki/File:VictoriaDam-SriLanka-April2011-1.jpg) | Rehman Abubakr | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| `web/assets/wonders/lk-lotus-tower.webp` | [File:Lotus_Tower_2018.jpg](https://en.wikipedia.org/wiki/File:Lotus_Tower_2018.jpg) | Sarah Nichols | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/) |
| `web/assets/wonders/lk-peradeniya.webp` | [File:University_of_Peradeniya_outside.jpg](https://commons.wikimedia.org/wiki/File:University_of_Peradeniya_outside.jpg) | Anuradha Ratnaweera | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/) |
| `web/assets/wonders/lk-colombo-uni.webp` | [File:Faculty-of-science-maths-dept.JPG](https://commons.wikimedia.org/wiki/File:Faculty-of-science-maths-dept.JPG) | නිපුන දොඩන්තැන්න | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| `web/assets/wonders/lk-moratuwa.webp` | [File:Bolgoda_lake.JPG](https://commons.wikimedia.org/wiki/File:Bolgoda_lake.JPG) | Chamal N | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) |
| `web/assets/cities/anuradhapura.webp` | [File:Ruwanweli_Maha_Saaya.jpg](https://commons.wikimedia.org/wiki/File:Ruwanweli_Maha_Saaya.jpg) | Thisaru Tharuka | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| `web/assets/cities/trincomalee.webp` | [File:Bay_of_Trincomalee.jpg](https://commons.wikimedia.org/wiki/File:Bay_of_Trincomalee.jpg) | Kondephy | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| `web/assets/cities/nuwara-eliya.webp` | [File:NuwaraEliya_from_top.jpg](https://commons.wikimedia.org/wiki/File:NuwaraEliya_from_top.jpg) | Abdul malik77 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| `web/assets/cities/negombo.webp` | [File:Negombo_Beach_resort_pool_(Unsplash).jpg](https://commons.wikimedia.org/wiki/File:Negombo_Beach_resort_pool_(Unsplash).jpg) | Recal Media | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
