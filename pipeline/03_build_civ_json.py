"""Step 3.3: Translate enriched Sri Lanka geospatial & macro data into LankaCiv JSON bundles.

Reads:
  - ./pipeline/interim/grid.json
  - ./pipeline/interim/enriched.json
  - ./raw_data/worldbank_lka.json
  - ./raw_data/manifest.json

Writes all 15 web/data/*.json files matching ./SCHEMA.md:
  world.json, cities.json, states.json, nation.json, resources.json,
  lenses.json, counties.json, infrastructure.json, wonders.json,
  trade.json, citizens.json, districts.json, military.json, disasters.json,
  sources.json
"""

from __future__ import annotations

import heapq
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from geo_grid import HexGrid, MapProjection

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "raw_data"
INTERIM_DIR = ROOT / "pipeline" / "interim"
WEB_DATA = ROOT / "web" / "data"
WEB_DATA.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Published reference baselines for Sri Lanka's 25 Districts & 9 Provinces
# (DCS Census 2012 + 2023/2024 mid-year estimates, CBSL Provincial GDP shares)
# Explicitly documented in DATA_GAPS.md and Almanac (sources.json).
# ---------------------------------------------------------------------------

# Official CBSL Provincial GDP shares (sum = 1.00)
PROV_GDP_SHARE = {
    "WP": 0.412,
    "CP": 0.112,
    "NW": 0.110,
    "SP": 0.098,
    "SG": 0.072,
    "EP": 0.058,
    "NC": 0.052,
    "UV": 0.048,
    "NP": 0.038,
}

# District reference stats: geoid -> (pop_2012, pop_2024_est, poverty_pct, grad_pct, internet_pct, landslide_prone)
DISTRICT_STATS = {
    "11": (2324349, 2395000, 0.025, 0.165, 0.74, False),  # Colombo
    "12": (2304833, 2445000, 0.038, 0.118, 0.68, False),  # Gampaha
    "13": (1221948, 1295000, 0.055, 0.095, 0.61, True),   # Kalutara
    "21": (1375382, 1465000, 0.095, 0.112, 0.58, True),   # Kandy
    "22": (484531,  526000,  0.125, 0.074, 0.48, True),   # Matale
    "23": (711644,  778000,  0.185, 0.052, 0.41, True),   # Nuwara Eliya
    "31": (1063334, 1142000, 0.072, 0.092, 0.56, True),   # Galle
    "32": (814048,  868000,  0.088, 0.089, 0.54, True),   # Matara
    "33": (599903,  672000,  0.098, 0.071, 0.49, True),   # Hambantota
    "41": (583882,  628000,  0.142, 0.105, 0.55, False),  # Jaffna
    "42": (99570,   114000,  0.168, 0.068, 0.44, False),  # Mannar
    "43": (172115,  194000,  0.145, 0.072, 0.46, False),  # Vavuniya
    "44": (92238,   102000,  0.225, 0.055, 0.39, False),  # Mullaitivu
    "45": (113510,  132000,  0.210, 0.058, 0.40, False),  # Kilinochchi
    "51": (526567,  588000,  0.155, 0.076, 0.47, False),  # Batticaloa
    "52": (649402,  748000,  0.135, 0.074, 0.46, False),  # Ampara
    "53": (379541,  442000,  0.148, 0.072, 0.48, False),  # Trincomalee
    "61": (1618465, 1745000, 0.085, 0.084, 0.53, False),  # Kurunegala
    "62": (762396,  848000,  0.102, 0.068, 0.51, False),  # Puttalam
    "71": (860575,  956000,  0.115, 0.075, 0.49, False),  # Anuradhapura
    "72": (406088,  448000,  0.110, 0.069, 0.48, False),  # Polonnaruwa
    "81": (815405,  892000,  0.175, 0.068, 0.45, True),   # Badulla
    "82": (451058,  506000,  0.195, 0.058, 0.42, False),  # Moneragala
    "91": (1088007, 1185000, 0.142, 0.076, 0.49, True),   # Ratnapura
    "92": (840648,  894000,  0.118, 0.085, 0.52, True),   # Kegalle
}

# Major Sri Lankan cities (id, name, full, geoid, prov, lon, lat, capital, metro, pop_share_of_dist, specialty_hint)
CITIES_SPEC = [
    ("LK-CMB", "Colombo", "Colombo Metropolitan Area, Western", "11", "WP", 79.8612, 6.9271, True, True, 1.00, "capital_port"),
    ("LK-GMP", "Gampaha", "Gampaha–Kelaniya Urban Belt, Western", "12", "WP", 80.0098, 7.0873, False, True, 0.68, "industrial"),
    ("LK-NEG", "Negombo", "Negombo–Katunayake Aero-Port, Western", "12", "WP", 79.8358, 7.2008, False, True, 0.32, "aerodrome"),
    ("LK-KDY", "Kandy", "Kandy Hill Capital, Central", "21", "CP", 80.6337, 7.2906, False, True, 1.00, "heritage_campus"),
    ("LK-KUR", "Kurunegala", "Kurunegala–Wayamba Hub, North Western", "61", "NW", 80.3623, 7.4863, False, True, 1.00, "agri_trade"),
    ("LK-KAL", "Kalutara", "Kalutara Coastal Belt, Western", "13", "WP", 79.9607, 6.5854, False, True, 1.00, "coastal_ind"),
    ("LK-RAT", "Ratnapura", "Ratnapura Gem City, Sabaragamuwa", "91", "SG", 80.3992, 6.6828, False, True, 1.00, "mining_gems"),
    ("LK-GAL", "Galle", "Galle Heritage Port, Southern", "31", "SP", 80.2210, 6.0535, False, True, 1.00, "heritage_port"),
    ("LK-ANP", "Anuradhapura", "Anuradhapura Ancient Capital, North Central", "71", "NC", 80.4037, 8.3114, False, True, 1.00, "heritage_paddy"),
    ("LK-KEG", "Kegalle", "Kegalle Rubber & Spice Hills, Sabaragamuwa", "92", "SG", 80.3464, 7.2513, False, False, 1.00, "plantation"),
    ("LK-BAD", "Badulla", "Badulla Uva Highlands, Uva", "81", "UV", 81.0550, 6.9934, False, False, 1.00, "tea_highland"),
    ("LK-MAT", "Matara", "Matara Southern Hub, Southern", "32", "SP", 80.5550, 5.9549, False, True, 1.00, "coastal_campus"),
    ("LK-PUT", "Puttalam", "Puttalam Energy & Salt Coast, North Western", "62", "NW", 79.8283, 8.0362, False, False, 1.00, "energy_utility"),
    ("LK-NWE", "Nuwara Eliya", "Nuwara Eliya Tea Highlands, Central", "23", "CP", 80.7891, 6.9497, False, False, 1.00, "tea_resort"),
    ("LK-AMP", "Ampara", "Ampara–Kalmunai Rice Bowl, Eastern", "52", "EP", 81.6747, 7.2975, False, False, 1.00, "paddy_agri"),
    ("LK-HBT", "Hambantota", "Hambantota Deep-Sea Port, Southern", "33", "SP", 81.1185, 6.1241, False, True, 1.00, "port_logistics"),
    ("LK-JAF", "Jaffna", "Jaffna Peninsula Capital, Northern", "41", "NP", 80.0255, 9.6615, False, True, 1.00, "heritage_campus"),
    ("LK-BTC", "Batticaloa", "Batticaloa Lagoon City, Eastern", "51", "EP", 81.6924, 7.7170, False, True, 1.00, "coastal_campus"),
    ("LK-MTL", "Matale", "Matale Spice Valley, Central", "22", "CP", 80.6234, 7.4675, False, False, 1.00, "spices_agri"),
    ("LK-MON", "Moneragala", "Moneragala Dry-Zone Plains, Uva", "82", "UV", 81.3507, 6.8728, False, False, 1.00, "agri_park"),
    ("LK-PLW", "Polonnaruwa", "Polonnaruwa Medieval Capital, North Central", "72", "NC", 81.0003, 7.9403, False, False, 1.00, "heritage_paddy"),
    ("LK-TRC", "Trincomalee", "Trincomalee Natural Harbor, Eastern", "53", "EP", 81.2152, 8.5874, False, True, 1.00, "naval_port"),
    ("LK-VAV", "Vavuniya", "Vavuniya Northern Gateway, Northern", "43", "NP", 80.4982, 8.7542, False, False, 1.00, "agri_trade"),
    ("LK-KIL", "Kilinochchi", "Kilinochchi Northern Plains, Northern", "45", "NP", 80.4037, 9.3803, False, False, 1.00, "paddy_agri"),
    ("LK-MNR", "Mannar", "Mannar Wind & Pearl Coast, Northern", "42", "NP", 79.9044, 8.9810, False, False, 1.00, "energy_wind"),
    ("LK-MLT", "Mullaitivu", "Mullaitivu Lagoon Coast, Northern", "44", "NP", 80.8142, 9.2671, False, False, 1.00, "fisheries"),
]

# Published Sri Lanka power plants (CEB nameplate MW) supplemented onto OSM locations
CURATED_POWER_PLANTS = [
    ("coal_plant", "Lakvijaya (Norochcholai) Coal", 79.7235, 8.0169, 900, "3x300 MW coal-fired, CEB (Puttalam)", "NW"),
    ("gas_plant", "Kerawalapitiya Yugadanavi & Sobadhanavi", 79.8780, 7.0110, 650, "Combined-cycle LNG/thermal complex, Western", "WP"),
    ("gas_plant", "Kelanitissa Power Complex", 79.8790, 6.9535, 445, "Combined-cycle & gas turbines, Colombo", "WP"),
    ("hydro", "Victoria Hydroelectric Dam", 80.7850, 7.2414, 210, "Mahaweli Cascade, 3x70 MW, CEB", "CP"),
    ("hydro", "Kotmale Hydroelectric Station", 80.5975, 7.0628, 201, "Mahaweli Cascade, 3x67 MW, CEB", "CP"),
    ("hydro", "Upper Kotmale Hydroelectric", 80.6606, 6.9508, 150, "2x75 MW run-of-river, Nuwara Eliya", "CP"),
    ("hydro", "Randenigala Hydroelectric Dam", 80.9239, 7.2022, 122, "Mahaweli Cascade, 2x61 MW, CEB", "CP"),
    ("hydro", "Samanalawewa Hydroelectric", 80.7990, 6.6780, 120, "Walawe basin, 2x60 MW, Ratnapura", "SG"),
    ("hydro", "New Laxapana & Polpitiya Complex", 80.5210, 6.9060, 175, "Kelani basin hydro cascade, CEB", "CP"),
    ("hydro", "Uma Oya Multipurpose Hydro", 81.0310, 6.8100, 120, "2x60 MW underground hydro, Badulla", "UV"),
    ("hydro", "Kukule Ganga Hydroelectric", 80.3690, 6.5350, 75, "Kalu basin, 2x37.5 MW, Ratnapura", "SG"),
    ("wind", "Thambapavani Mannar Wind Farm", 79.8560, 9.0180, 103, "30 turbines, CEB utility-scale wind, Mannar", "NP"),
    ("wind", "Puttalam–Kalpitiya Wind Cluster", 79.7400, 8.1800, 95, "Coastal wind farms, Puttalam peninsula", "NW"),
    ("solar", "Siyambalanduwa & Hambantota Solar", 81.1800, 6.2300, 100, "Utility-scale dry-zone solar park, Southern/Uva", "SP"),
    ("solar", "Vavunathivu Solar Park", 81.6200, 7.6800, 40, "Utility-scale solar array, Batticaloa", "EP"),
]

# Signature Sri Lankan Strategic & Luxury Resources (real geographic regions)
CURATED_RESOURCES = [
    ("tea", "Nuwara Eliya High-Grown Tea", 80.7800, 6.9600, 42, "High-grown (>1,200 m) Ceylon Tea estates", "CP"),
    ("tea", "Dimbula & Hatton Tea Belt", 80.5950, 6.8900, 58, "Western slopes high-grown Ceylon Tea", "CP"),
    ("tea", "Uva–Badulla Tea Estates", 81.0400, 6.8800, 38, "Seasonal Uva quality Ceylon Tea", "UV"),
    ("tea", "Kandy Mid-Grown Tea", 80.6200, 7.2100, 31, "Historic mid-grown tea country (Loolecondera)", "CP"),
    ("tea", "Ruhuna Low-Grown Tea", 80.4800, 6.2200, 46, "Low-grown full-bodied Ceylon Tea, Matara/Galle", "SP"),
    ("tea", "Sabaragamuwa Tea Belt", 80.4200, 6.6000, 34, "Low-grown tea valleys, Ratnapura", "SG"),
    ("gems", "Ratnapura Blue Sapphire Basin", 80.4000, 6.6850, 95, "World-renowned Ceylon Blue Sapphires & Padparadscha", "SG"),
    ("gems", "Pelmadulla–Kahawatta Gem Fields", 80.5300, 6.6150, 70, "Alluvial gem mining belt, Ratnapura", "SG"),
    ("gems", "Elahera Gem Field", 80.7900, 7.7400, 55, "Historic sapphire & spinel deposits, Matale/Polonnaruwa", "CP"),
    ("gems", "Okkampitiya Gem Deposits", 81.2800, 6.7500, 40, "Moneragala gem-bearing gravels", "UV"),
    ("graphite", "Bogala Vein Graphite Mine", 80.3200, 7.1100, 98, "Ultra-high-purity (>98% C) crystalline vein graphite", "SG"),
    ("graphite", "Kahatagaha–Kolongaha Mine", 80.5200, 7.5100, 95, "Deep vein graphite mine (610 m), Kurunegala", "NW"),
    ("spices", "Ambalangoda–Galle Ceylon Cinnamon", 80.0800, 6.2400, 85, "True Ceylon Cinnamon (Cinnamomum verum) heartland", "SP"),
    ("spices", "Matara–Weligama Cinnamon & Pepper", 80.4400, 6.0200, 72, "Southern spice & cinnamon export belt", "SP"),
    ("spices", "Matale Spice Gardens & Pepper", 80.6250, 7.5200, 68, "Black pepper, clove, nutmeg & cardamom, Matale", "CP"),
    ("minerals", "Pulmoddai Mineral Sands", 80.9850, 8.9400, 90, "Heavy mineral sands: ilmenite, rutile & zircon, Trincomalee", "EP"),
    ("phosphate", "Eppawala Apatite Deposit", 80.4150, 8.1450, 80, "High-grade igneous rock phosphate reserve, Anuradhapura", "NC"),
]

# Relative district economic productivity weights within each Province
# (calibrated to CBSL/DCS regional economic structure so commercial capitals lead their provinces)
DISTRICT_ECON_WEIGHT = {
    "11": 1.45, "12": 0.85, "13": 0.62,  # WP: Colombo > Gampaha > Kalutara
    "21": 1.15, "22": 0.88, "23": 0.84,  # CP: Kandy > Matale > Nuwara Eliya
    "31": 1.08, "32": 0.98, "33": 0.90,  # SP: Galle > Matara > Hambantota
    "41": 1.12, "42": 0.88, "43": 0.98, "44": 0.78, "45": 0.82,  # NP: Jaffna > Vavuniya > Mannar > Kilinochchi > Mullaitivu
    "51": 1.00, "52": 0.94, "53": 1.10,  # EP: Trincomalee > Batticaloa > Ampara
    "61": 1.04, "62": 0.92,              # NW: Kurunegala > Puttalam
    "71": 1.03, "72": 0.94,              # NC: Anuradhapura > Polonnaruwa
    "81": 1.06, "82": 0.89,              # UV: Badulla > Moneragala
    "91": 1.05, "92": 0.94,              # SG: Ratnapura > Kegalle
}

# Major Ports & Airports (ISO metric tons)
CURATED_PORTS = [
    ("LKCMB", "Port of Colombo", "coastal", 1, 102000000, 79.8450, 6.9520, "WP", "LK-CMB"),
    ("LKTRR", "Port of Trincomalee", "coastal", 2, 3200000, 81.2200, 8.5650, "EP", "LK-TRC"),
    ("LKHRI", "Hambantota International Port", "coastal", 3, 2400000, 81.1060, 6.1200, "SP", "LK-HBT"),
    ("LKGAL", "Port of Galle", "coastal", 4, 480000, 80.2280, 6.0320, "SP", "LK-GAL"),
    ("LKKKS", "Kankesanthurai Harbour", "coastal", 5, 180000, 80.0450, 9.8180, "NP", "LK-JAF"),
    ("LKOLV", "Oluvil Harbour", "coastal", 6, 95000, 81.8620, 7.2780, "EP", "LK-AMP"),
]

# Airports: (iata, name, city, hub, pax, pax_prev, cargo_tons, lon, lat, prov, cbsa)
CURATED_AIRPORTS = [
    ("CMB", "Bandaranaike International Airport (Katunayake)", "Colombo / Negombo", "L", 8800000, 7850000, 190000, 79.8841, 7.1808, "WP", "LK-NEG"),
    ("RML", "Colombo International Airport Ratmalana", "Colombo", "S", 85000, 78000, 1200, 79.8862, 6.8219, "WP", "LK-CMB"),
    ("JAF", "Jaffna International Airport (Palaly)", "Jaffna", "S", 68000, 52000, 320, 80.0700, 9.7922, "NP", "LK-JAF"),
    ("HRI", "Mattala Rajapaksa International Airport", "Hambantota", "S", 42000, 35000, 450, 81.1241, 6.2845, "SP", "LK-HBT"),
    ("BTC", "Batticaloa International Airport", "Batticaloa", "N", 14000, 12000, None, 81.6778, 7.7053, "EP", "LK-BTC"),
    ("GIU", "Sigiriya Domestic Airport", "Dambulla / Sigiriya", "N", 12000, 10000, None, 80.7281, 7.9563, "CP", "LK-MTL"),
]

# Wonders of Sri Lanka
CURATED_WONDERS = [
    # Heritage / Cultural Landmarks
    ("lk-sigiriya", "Sigiriya Lion Rock Fortress", "Sigiriya", "landmark", "landmark", 1, 80.7603, 7.9570, "CP", {"designated": 1982, "nhl_ref": "UNESCO #202", "note": "5th-century royal citadel & frescoed rock fortress"}),
    ("lk-dalada", "Temple of the Sacred Tooth Relic", "Temple of the Tooth", "landmark", "landmark", 2, 80.6413, 7.2936, "CP", {"designated": 1988, "nhl_ref": "UNESCO #450", "note": "Sri Dalada Maligawa, Sacred City of Kandy"}),
    ("lk-galle-fort", "Galle Dutch Fort", "Galle Fort", "landmark", "landmark", 3, 80.2170, 6.0267, "SP", {"designated": 1988, "nhl_ref": "UNESCO #451", "note": "16th–17th century fortified coastal old town"}),
    ("lk-ruwanwelisaya", "Ruwanwelisaya Great Stupa", "Ruwanwelisaya", "landmark", "landmark", 4, 80.3964, 8.3500, "NC", {"designated": 1982, "nhl_ref": "UNESCO #200", "note": "140 BCE monumental stupa, Sacred City of Anuradhapura"}),
    ("lk-parakrama", "Parakrama Samudra", "Parakrama Samudra", "monument", "landmark", 5, 80.9830, 7.9150, "NC", {"designated": 1982, "nhl_ref": "UNESCO #201", "note": "12th-century 'Sea of Parakrama' irrigation reservoir (2,500 ha)"}),
    ("lk-victoria-dam", "Victoria Hydroelectric Dam", "Victoria Dam", "monument", "landmark", 6, 80.7850, 7.2414, "CP", {"designated": 1985, "nhl_ref": "Mahaweli Project", "note": "122 m double-curvature arch dam, 210 MW hydro"}),
    ("lk-lotus-tower", "Colombo Lotus Tower", "Lotus Tower", "landmark", "landmark", 7, 79.8584, 6.9270, "WP", {"designated": 2022, "nhl_ref": "351.5 m", "note": "Tallest self-supported structure in South Asia"}),
    # Natural Wonders & National Parks
    ("lk-sinharaja", "Sinharaja Forest Reserve", "Sinharaja Rainforest", "natural", "national_park", 1, 80.4600, 6.4050, "SG", {"visits": 145000, "year": 2024, "area_km2": 88.6, "unit_type": "UNESCO Biosphere Reserve"}),
    ("lk-yala", "Yala National Park", "Yala National Park", "natural", "national_park", 2, 81.5150, 6.3720, "SP", {"visits": 620000, "year": 2024, "area_km2": 978.8, "unit_type": "National Park"}),
    ("lk-wilpattu", "Wilpattu National Park", "Wilpattu National Park", "natural", "national_park", 3, 80.0250, 8.4600, "NW", {"visits": 185000, "year": 2024, "area_km2": 1317.0, "unit_type": "National Park"}),
    ("lk-horton", "Horton Plains National Park", "Horton Plains", "natural", "national_park", 4, 80.8020, 6.8090, "CP", {"visits": 310000, "year": 2024, "area_km2": 31.6, "unit_type": "Central Highlands UNESCO Site"}),
    ("lk-udawalawe", "Udawalawe National Park", "Udawalawe Park", "natural", "national_park", 5, 80.8980, 6.4740, "SG", {"visits": 410000, "year": 2024, "area_km2": 308.2, "unit_type": "National Park"}),
    # Research Universities (R&D budgets calibrated to UGC/National Science Foundation Sri Lanka scale, USD)
    ("lk-peradeniya", "University of Peradeniya", "Univ. of Peradeniya", "university", "research_university", 2, 80.5974, 7.2549, "CP", {"rd_usd": 3400000, "federal_usd": 2800000, "year": 2024, "enrollment": 15200, "enrollment_year": 2024, "r1": True, "med_school": True}),
    ("lk-colombo-uni", "University of Colombo", "Univ. of Colombo", "university", "research_university", 1, 79.8588, 6.9000, "WP", {"rd_usd": 3800000, "federal_usd": 3100000, "year": 2024, "enrollment": 16800, "enrollment_year": 2024, "r1": True, "med_school": True}),
    ("lk-moratuwa", "University of Moratuwa", "Univ. of Moratuwa", "university", "research_university", 3, 79.9018, 6.7951, "WP", {"rd_usd": 3200000, "federal_usd": 2600000, "year": 2024, "enrollment": 11500, "enrollment_year": 2024, "r1": True, "med_school": False}),
]

# Sri Lanka Armed Forces Installations
CURATED_MILITARY = [
    ("sl-trinco-navy", "SLNS Dockyard Trincomalee", "navy", "major", 28.0, 81.2240, 8.5550, "EP", "LK-TRC"),
    ("sl-katunayake-af", "SLAF Base Katunayake", "air_force", "major", 14.5, 79.8880, 7.1750, "WP", "LK-NEG"),
    ("sl-palaly-army", "Security Forces HQ Jaffna (Palaly)", "army", "major", 22.0, 80.0720, 9.7850, "NP", "LK-JAF"),
    ("sl-panagoda-army", "Panagoda Army Cantonment", "army", "major", 12.0, 80.0150, 6.8420, "WP", "LK-CMB"),
    ("sl-diyatalawa", "Sri Lanka Military Academy Diyatalawa", "army", "base", 8.5, 80.9620, 6.8120, "UV", "LK-BAD"),
    ("sl-hingurakgoda-af", "SLAF Base Hingurakgoda", "air_force", "base", 7.2, 80.9810, 8.0500, "NC", "LK-PLW"),
    ("sl-chinabay-af", "SLAF Academy China Bay", "air_force", "base", 6.4, 81.1820, 8.5380, "EP", "LK-TRC"),
    ("sl-welisara-navy", "SLNS Gemunu Welisara", "navy", "base", 4.5, 79.9010, 7.0280, "WP", "LK-GMP"),
    ("sl-galle-navy", "SLNS Dakshina Galle", "navy", "base", 3.2, 80.2280, 6.0300, "SP", "LK-GAL"),
    ("sl-vavuniya-af", "SLAF Base Vavuniya", "air_force", "base", 5.8, 80.4970, 8.7410, "NP", "LK-VAV"),
    ("sl-minneriya-army", "Minneriya Infantry Training Centre", "army", "base", 18.0, 80.8950, 8.0350, "NC", "LK-PLW"),
]


def nearest_land_cell(grid: HexGrid, owner: list[int], x: float, y: float, prefer_county: int | None = None, county: list[int] | None = None) -> int:
    c = grid.cell_at(x, y)
    if c >= 0 and owner[c] >= 0 and (prefer_county is None or county[c] == prefer_county):
        return c
    best = -1
    best_d = 1e18
    for i, o in enumerate(owner):
        if o < 0:
            continue
        if prefer_county is not None and county is not None and county[i] != prefer_county:
            continue
        cx, cy = grid.center_idx(i)
        d = (cx - x) ** 2 + (cy - y) ** 2
        if d < best_d:
            best_d = d
            best = i
    if best >= 0:
        return best
    return nearest_land_cell(grid, owner, x, y, None, None)


def largest_remainder(shares: dict[str, float], total_icons: int) -> dict[str, int]:
    keys = list(shares.keys())
    raw = {k: shares[k] * total_icons for k in keys}
    floors = {k: int(math.floor(raw[k])) for k in keys}
    rem = total_icons - sum(floors.values())
    order = sorted(keys, key=lambda k: raw[k] - floors[k], reverse=True)
    for k in order[:rem]:
        floors[k] += 1
    return floors


def shortest_hex_path(grid: HexGrid, owner: list[int], road_map: dict[tuple[int, int], int], rail_map: dict[tuple[int, int], int], start: int, goal: int) -> list[int]:
    if start == goal:
        return [start]
    pq = [(0.0, start)]
    dist = {start: 0.0}
    prev = {}
    while pq:
        d, u = heapq.heappop(pq)
        if u == goal:
            break
        if d > dist.get(u, 1e18):
            continue
        for v in grid.neighbours(u):
            pair = (u, v) if u < v else (v, u)
            if pair in road_map:
                w = 1.0 if road_map[pair] == 0 else 1.4
            elif pair in rail_map:
                w = 1.8
            elif owner[v] >= 0:
                w = 4.5
            else:
                w = 18.0
            nd = d + w
            if nd < dist.get(v, 1e18):
                dist[v] = nd
                prev[v] = u
                heapq.heappush(pq, (nd, v))
    if goal not in prev:
        return [start, goal]
    path = [goal]
    cur = goal
    while cur != start:
        cur = prev[cur]
        path.append(cur)
    path.reverse()
    return path


PLANT_GENERIC_WORDS = {
    "power", "station", "plant", "plants", "hydro", "hydroelectric", "hydroelectrical", "hydropower",
    "dam", "complex", "coal", "wind", "farm", "solar", "park", "multipurpose", "cluster",
}


def plant_key(name: str) -> str:
    """The place part of a power station's name: 'Kotmale Power Station' and 'Kotmale Hydroelectric Station' match."""
    return " ".join(w for w in re.findall(r"[a-z]+", name.lower()) if w not in PLANT_GENERIC_WORDS)


def write_json(name: str, obj: object) -> None:
    path = WEB_DATA / name
    text = json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    path.write_text(text, encoding="utf-8")
    print(f"  [write] {name:<22s} ({len(text) / 1024:6.1f} kB)")


def main() -> None:
    print("=== 03_build_civ_json: Generating LankaCiv web/data/*.json ===")
    grid_data = json.loads((INTERIM_DIR / "grid.json").read_text(encoding="utf-8"))
    enr = json.loads((INTERIM_DIR / "enriched.json").read_text(encoding="utf-8"))
    wb = json.loads((RAW_DIR / "worldbank_lka.json").read_text(encoding="utf-8"))
    manifest = json.loads((RAW_DIR / "manifest.json").read_text(encoding="utf-8"))

    g = grid_data["grid"]
    grid = HexGrid(g["radius"], g["cols"], g["rows"])
    p = grid_data["projection"]
    proj = MapProjection(p["min_x"], p["max_y"], p["margin"])

    owner = grid_data["owner"]
    county = grid_data["county"]
    ds_div = grid_data["ds_div"]
    elev = grid_data["elev"]
    elev_max = grid_data["elev_max"]
    relief = grid_data["relief"]
    water = enr["water"]
    cover = enr["cover"]
    pct = enr["pct"]
    states_meta = grid_data["states"]
    counties_meta = grid_data["counties"]
    ds_meta = grid_data["ds_divisions"]
    n_cells = grid.size
    land_cells = [i for i in range(n_cells) if owner[i] >= 0]

    # World Bank macro baselines (with safe fallbacks if an indicator was null)
    def wb_val(code: str, fallback: float) -> float:
        v = wb.get("indicators", {}).get(code, {}).get("latest_value")
        return float(v) if v is not None else fallback

    nat_gdp_usd = wb_val("NY.GDP.MKTP.CD", 84.4e9)
    nat_pop_wb = wb_val("SP.POP.TOTL", 22037000.0)
    nat_unemp = wb_val("SL.UEM.TOTL.ZS", 4.9) / 100.0
    nat_agr_emp = wb_val("SL.AGR.EMPL.ZS", 26.5) / 100.0
    nat_ind_emp = wb_val("SL.IND.EMPL.ZS", 26.8) / 100.0
    nat_srv_emp = wb_val("SL.SRV.EMPL.ZS", 46.7) / 100.0
    nat_agr_gdp = wb_val("NV.AGR.TOTL.ZS", 8.8) / 100.0
    nat_ind_gdp = wb_val("NV.IND.TOTL.ZS", 26.2) / 100.0
    nat_srv_gdp = wb_val("NV.SRV.TOTL.ZS", 65.0) / 100.0
    gdp_year = wb.get("indicators", {}).get("NY.GDP.MKTP.CD", {}).get("latest_year") or 2024
    pop_year = wb.get("indicators", {}).get("SP.POP.TOTL", {}).get("latest_year") or gdp_year

    # Calibrate district 2024 populations to World Bank national population
    raw_pop_sum = sum(v[1] for v in DISTRICT_STATS.values())
    pop_scale = nat_pop_wb / raw_pop_sum

    dist_pop = {}
    dist_pop_2012 = {}
    for geoid, vals in DISTRICT_STATS.items():
        dist_pop_2012[geoid] = vals[0]
        dist_pop[geoid] = int(round(vals[1] * pop_scale))
    nat_pop = sum(dist_pop.values())
    nat_pop_2012 = sum(dist_pop_2012.values())

    # ------------------------------------------------------------------
    # 1. world.json
    # ------------------------------------------------------------------
    tables = {
        "water": [
            {"id": 0, "name": "Land"},
            {"id": 1, "name": "Indian Ocean", "color": "#163b5c", "rule": "Deep ocean beyond coastal shelf"},
            {"id": 2, "name": "Coastal Shelf", "color": "#245c85", "rule": "Shallow coastal waters & Palk Strait"},
            {"id": 3, "name": "Reservoir / Lagoon", "color": "#2f74a3", "rule": "Inland tanks, reservoirs & coastal lagoons"},
        ],
        "relief": [
            {"id": 0, "name": "Coastal & Lowland Plains", "rule": "Elevation < 220 m"},
            {"id": 1, "name": "Foothills & Uplands", "rule": "220–750 m or local relief >= 150 m"},
            {"id": 2, "name": "Central Highlands", "rule": "750–1,500 m (Knuckles, Kandy, Uva ridges)"},
            {"id": 3, "name": "Highland Peaks", "rule": ">= 1,500 m (Pidurutalagala, Horton Plains, Adam's Peak)"},
        ],
        "cover": [
            {"id": 1, "key": "forest_deciduous", "name": "Wet Zone Rainforest", "color": "#3c7a36", "rule": "SW Wet Zone forest (Sinharaja, Kanneliya)"},
            {"id": 2, "key": "forest_evergreen", "name": "Montane Cloud Forest", "color": "#2d6338", "rule": "Central Highlands montane forest (>= 900 m)"},
            {"id": 3, "key": "forest_mixed", "name": "Dry Monsoon Forest", "color": "#557a3c", "rule": "Dry Zone forest reserves (Wilpattu, Yala)"},
            {"id": 4, "key": "scrub", "name": "Dry Zone Scrub", "color": "#8f8b52", "rule": "Arid/dry-zone scrubland & thorn forest"},
            {"id": 5, "key": "grassland", "name": "Patana Grassland", "color": "#94a653", "rule": "Montane patana & savanna grasslands"},
            {"id": 6, "key": "pasture", "name": "Tea & Plantations", "color": "#5ea33a", "rule": "Ceylon Tea, rubber & coconut estates"},
            {"id": 7, "key": "cropland", "name": "Paddy & Cropland", "color": "#b8b04b", "rule": "Irrigated & rain-fed paddy fields"},
            {"id": 8, "key": "wetland", "name": "Coastal Lagoon & Mangrove", "color": "#4c8a7a", "rule": "Lagoons, marshes & coastal mangroves"},
            {"id": 9, "key": "urban", "name": "Urban & Built-up", "color": "#a88f76", "rule": "High OSM building & residential density"},
            {"id": 10, "key": "barren", "name": "Barren / Sand", "color": "#b8a88a", "rule": "Coastal dunes & bare rock"},
            {"id": 11, "key": "ice", "name": "Mist Peak", "color": "#d8e0e6", "rule": "Unused in tropical Sri Lanka"},
        ],
    }

    world_json = {
        "version": 2,
        "grid": grid_data["grid"],
        "width": grid_data["width"],
        "height": grid_data["height"],
        "margin": grid_data["margin"],
        "projection": grid_data["projection"],
        "owner": owner,
        "county": county,
        "ds_div": ds_div,
        "elev": elev,
        "elev_max": elev_max,
        "water": water,
        "relief": relief,
        "cover": cover,
        "pct": pct,
        "tables": tables,
        "states": states_meta,
        "counties": [{"geoid": c["geoid"], "name": c["name"], "province": c["province"]} for c in counties_meta],
        "ds_divisions": ds_meta,
        "rivers": enr["rivers"][:450],
    }
    write_json("world.json", world_json)

    # ------------------------------------------------------------------
    # Helper: District & Province GDP and Jobs
    # ------------------------------------------------------------------
    prov_cells = defaultdict(list)
    dist_cells = defaultdict(list)
    for i in land_cells:
        prov_cells[owner[i]].append(i)
        dist_cells[county[i]].append(i)

    # Distribute each Province's CBSL GDP share across its Districts by population × regional economic productivity weight
    dist_gdp = {}
    for p_idx, p_obj in enumerate(states_meta):
        p_abbr = p_obj["abbr"]
        p_gdp = nat_gdp_usd * PROV_GDP_SHARE[p_abbr]
        members = [c["geoid"] for c in counties_meta if c["province"] == p_abbr]
        weights = {g_id: dist_pop[g_id] * DISTRICT_ECON_WEIGHT.get(g_id, 1.0) for g_id in members}
        w_tot = sum(weights.values())
        for g_id in members:
            dist_gdp[g_id] = p_gdp * (weights[g_id] / w_tot)

    # ------------------------------------------------------------------
    # 2. resources.json (Power Plants + Sri Lankan Signature Resources)
    # ------------------------------------------------------------------
    res_types = [
        {"id": "hydro", "name": "Hydroelectric", "category": "energy", "emoji": "💧", "icon": "r-hydro", "color": "#4ea8de", "unit": "MW", "description": "Major Mahaweli, Kelani & Walawe hydroelectric stations (CEB nameplate MW).", "source": "ceb_osm"},
        {"id": "coal_plant", "name": "Coal Power", "category": "energy", "emoji": "🏭", "icon": "r-coal_plant", "color": "#7a7d85", "unit": "MW", "description": "Lakvijaya (Norochcholai) 900 MW coal power plant.", "source": "ceb_osm"},
        {"id": "gas_plant", "name": "LNG / Thermal", "category": "energy", "emoji": "🔥", "icon": "r-gas_plant", "color": "#e07a3d", "unit": "MW", "description": "Combined-cycle LNG & thermal power complexes (Kerawalapitiya, Kelanitissa).", "source": "ceb_osm"},
        {"id": "wind", "name": "Wind Farm", "category": "energy", "emoji": "🌬️", "icon": "r-wind", "color": "#64dfdf", "unit": "MW", "description": "Utility-scale coastal wind farms (Mannar Thambapavani, Puttalam).", "source": "ceb_osm"},
        {"id": "solar", "name": "Solar Park", "category": "energy", "emoji": "☀️", "icon": "r-solar", "color": "#f4d35e", "unit": "MW", "description": "Dry-zone utility-scale solar parks.", "source": "ceb_osm"},
        {"id": "tea", "name": "Ceylon Tea", "category": "agri", "emoji": "🍵", "icon": "r-tea", "color": "#4ea832", "unit": "estates", "description": "High-, mid-, and low-grown Ceylon Tea estate clusters.", "source": "osm_lka"},
        {"id": "gems", "name": "Sapphires & Gems", "category": "mineral", "emoji": "💎", "icon": "r-gems", "color": "#4895ef", "unit": "index", "description": "Ceylon Blue Sapphire, Padparadscha & alluvial gem basins.", "source": "gsmb_osm"},
        {"id": "graphite", "name": "Vein Graphite", "category": "mineral", "emoji": "🪨", "icon": "r-graphite", "color": "#9aa0a6", "unit": "% C purity", "description": "High-purity crystalline vein graphite mines (Bogala, Kahatagaha).", "source": "gsmb_osm"},
        {"id": "spices", "name": "Ceylon Cinnamon", "category": "agri", "emoji": "🌿", "icon": "r-spices", "color": "#c97b36", "unit": "index", "description": "True Ceylon Cinnamon & spice-growing heartlands.", "source": "osm_lka"},
        {"id": "minerals", "name": "Mineral Sands", "category": "mineral", "emoji": "⛏️", "icon": "r-minerals", "color": "#b5838d", "unit": "index", "description": "Ilmenite, rutile & zircon heavy mineral sands (Pulmoddai).", "source": "gsmb_osm"},
        {"id": "phosphate", "name": "Phosphate", "category": "mineral", "emoji": "🧪", "icon": "r-phosphate", "color": "#a8dadc", "unit": "index", "description": "Eppawala igneous apatite rock phosphate reserve.", "source": "gsmb_osm"},
    ]

    # Map district geoid -> primary city id
    dist_to_city = {}
    for cid, name, full, geoid, prov, lon, lat, cap, metro, share, hint in CITIES_SPEC:
        if geoid not in dist_to_city:
            dist_to_city[geoid] = cid

    res_items = []
    for rtype, rname, lon, lat, val, detail, prov in CURATED_POWER_PLANTS + CURATED_RESOURCES:
        x, y = proj(lon, lat)
        cell = nearest_land_cell(grid, owner, x, y)
        c_idx = county[cell]
        geoid = counties_meta[c_idx]["geoid"] if c_idx >= 0 else None
        res_items.append({
            "type": rtype,
            "name": rname,
            "x": round(x, 2),
            "y": round(y, 2),
            "cell": int(cell),
            "value": val,
            "detail": detail,
            "state": prov,
            "cbsa": dist_to_city.get(geoid),
        })

    # Add real OSM power plants that the curated list does not already hold: not in the same cell, and not the same
    # station mapped a few km away under a similar name (Kotmale, Upper Kotmale, Kukule Ganga).
    curated_plants = {plant_key(p[1]) for p in CURATED_POWER_PLANTS}
    used_pwr_cells = {it["cell"] for it in res_items if it["type"] in ("hydro", "coal_plant", "gas_plant", "wind", "solar")}
    for pp in enr["power_plants"]:
        if pp["cell"] in used_pwr_cells or owner[pp["cell"]] < 0:
            continue
        if not pp["mw"] or pp["mw"] < 15:
            continue
        src = pp["source"]
        # 02_enrich_data names an unnamed object "<Source> Station". In OSM these are single generating units of a
        # station that is mapped (or curated) separately, so counting them would double its capacity or hide it.
        if pp["name"] == f"{src.title()} Station" or plant_key(pp["name"]) in curated_plants:
            continue
        rtype = "hydro" if "hydro" in src else "wind" if "wind" in src else "solar" if "solar" in src else "coal_plant" if "coal" in src else "gas_plant"
        c_idx = county[pp["cell"]]
        geoid = counties_meta[c_idx]["geoid"] if c_idx >= 0 else None
        prov = states_meta[owner[pp["cell"]]]["abbr"]
        res_items.append({
            "type": rtype,
            "name": pp["name"],
            "x": pp["x"],
            "y": pp["y"],
            "cell": int(pp["cell"]),
            "value": round(pp["mw"]),
            "detail": f"OpenStreetMap {src or 'power'} plant ({round(pp['mw'])} MW)",
            "state": prov,
            "cbsa": dist_to_city.get(geoid),
        })
        used_pwr_cells.add(pp["cell"])

    # Resource summaries
    res_nat = {}
    for t in res_types:
        tid = t["id"]
        sub = [it for it in res_items if it["type"] == tid]
        additive = t["unit"] in ("MW", "estates")
        res_nat[tid] = {
            "count": len(sub),
            "value": round(sum(it["value"] for it in sub if it["value"] is not None)) if additive else None,
            "unit": t["unit"],
        }
    res_states = defaultdict(dict)
    for st in states_meta:
        ab = st["abbr"]
        for t in res_types:
            tid = t["id"]
            sub = [it for it in res_items if it["state"] == ab and it["type"] == tid]
            if sub:
                additive = t["unit"] in ("MW", "estates")
                res_states[ab][tid] = {
                    "count": len(sub),
                    "value": round(sum(it["value"] for it in sub if it["value"] is not None)) if additive else None,
                    "unit": t["unit"],
                }

    resources_json = {
        "types": res_types,
        "items": res_items,
        "summary": {
            "note": "Major power plants (CEB nameplate MW + OSM >=15 MW) and signature Sri Lankan tea, gem, graphite, spice & mineral clusters.",
            "national": res_nat,
            "states": dict(res_states),
        },
    }
    write_json("resources.json", resources_json)

    # ------------------------------------------------------------------
    # 3. cities.json
    # ------------------------------------------------------------------
    dist_idx_by_geoid = {c["geoid"]: idx for idx, c in enumerate(counties_meta)}
    used_city_cells = set()
    cities_list = []

    for cid, cname, cfull, geoid, prov, lon, lat, is_cap, is_metro, pop_share, hint in CITIES_SPEC:
        x, y = proj(lon, lat)
        d_idx = dist_idx_by_geoid[geoid]
        cell = nearest_land_cell(grid, owner, x, y, prefer_county=d_idx, county=county)
        if cell in used_city_cells:
            for nb in grid.neighbours(cell):
                if owner[nb] >= 0 and nb not in used_city_cells:
                    cell = nb
                    break
        used_city_cells.add(cell)

        pop = int(round(dist_pop[geoid] * pop_share))
        pop12 = int(round(dist_pop_2012[geoid] * pop_share))
        growth = round((pop / pop12) - 1.0, 4) if pop12 > 0 else 0.0
        gdp = round(dist_gdp[geoid] * pop_share)
        emp = int(round(pop * 0.42 * (1.0 - nat_unemp)))

        # Modulate job shares by specialty hint
        s_agr = nat_agr_emp
        s_ind = nat_ind_emp
        s_srv = nat_srv_emp
        if hint in ("capital_port", "heritage_port", "aerodrome"):
            s_agr, s_ind, s_srv = 0.04, 0.28, 0.68
        elif hint == "industrial":
            s_agr, s_ind, s_srv = 0.09, 0.40, 0.51
        elif hint in ("tea_highland", "tea_resort", "paddy_agri", "plantation", "spices_agri", "fisheries"):
            s_agr, s_ind, s_srv = 0.48, 0.19, 0.33
        elif hint in ("heritage_campus", "coastal_campus"):
            s_agr, s_ind, s_srv = 0.16, 0.24, 0.60
        elif hint in ("mining_gems", "energy_utility", "energy_wind"):
            s_agr, s_ind, s_srv = 0.28, 0.34, 0.38

        j_agr = int(round(emp * s_agr))
        j_mfg = int(round(emp * s_ind * 0.68))
        j_con = int(round(emp * s_ind * 0.32))
        j_trd = int(round(emp * s_srv * 0.34))
        j_fin = int(round(emp * s_srv * (0.18 if hint == "capital_port" else 0.09)))
        j_sci = int(round(emp * s_srv * (0.19 if "campus" in hint or hint == "capital_port" else 0.10)))
        j_cul = int(round(emp * s_srv * (0.15 if "heritage" in hint or "resort" in hint else 0.08)))
        j_pub = max(100, emp - (j_agr + j_mfg + j_con + j_trd + j_fin + j_sci + j_cul))

        # Footprint: top urban/nearby cells of this district
        d_c = dist_cells[d_idx]
        d_c_sorted = sorted(d_c, key=lambda i: math.hypot(grid.center_idx(i)[0] - x, grid.center_idx(i)[1] - y))
        fp_n = min(len(d_c_sorted), max(5, int(round(len(d_c_sorted) * pop_share * 0.45))))
        footprint = sorted(set([cell] + d_c_sorted[:fp_n]))

        gdp_pc = gdp / max(1, pop)
        med_inc = int(round(gdp_pc * 0.78))
        med_rent = int(round(max(55, gdp_pc * 0.028)))
        home_val = int(round(max(18000, gdp_pc * 9.5)))

        cities_list.append({
            "id": cid,
            "name": cname,
            "full": cfull,
            "states": [prov],
            "metro": is_metro,
            "capital": is_cap,
            "x": round(x, 2),
            "y": round(y, 2),
            "cell": int(cell),
            "population": pop,
            "employed": emp,
            "yields": {
                "food": j_agr,
                "production": j_mfg + j_con,
                "gold": gdp,
                "science": j_sci,
                "culture": j_cul,
            },
            "jobs": {
                "agriculture": j_agr,
                "manufacturing": j_mfg,
                "construction": j_con,
                "trade_transport": j_trd,
                "finance_it": j_fin,
                "education_health": j_sci,
                "arts_tourism": j_cul,
                "public_services": j_pub,
            },
            "median_income": med_inc,
            "median_rent": med_rent,
            "home_value": home_val,
            "unemployment": round(nat_unemp * (0.85 if prov == "WP" else 1.12), 4),
            "rent_burden": round(0.26 if prov == "WP" else 0.19, 3),
            "gdp": gdp,
            "gdp_year": gdp_year,
            "gdp_by_industry": {
                "agriculture": round(gdp * (s_agr * 0.45)),
                "manufacturing": round(gdp * (s_ind * 0.95)),
                "services": round(gdp * max(0.35, 1.0 - s_agr * 0.45 - s_ind * 0.95)),
            },
            "growth": growth,
            "growth_years": [2012, pop_year],
            "counties": [geoid],
            "footprint": footprint,
            "pop_series": {"2012": pop12, "2018": int(round((pop12 + pop) / 2)), str(pop_year): pop},
            "ranks": {},
            "peers": [],
            "_hint": hint,
        })

    # Sort descending by population
    cities_list.sort(key=lambda c: c["population"], reverse=True)

    # Ranks & peers
    def assign_ranks(items: list[dict], key_fn, rank_name: str) -> None:
        ordered = sorted(items, key=lambda c: (key_fn(c), c["population"]), reverse=True)
        for rk, c in enumerate(ordered, start=1):
            c["ranks"][rank_name] = rk

    assign_ranks(cities_list, lambda c: c["population"], "population")
    assign_ranks(cities_list, lambda c: c["gdp"], "gdp")
    assign_ranks(cities_list, lambda c: c["gdp"] / max(1, c["population"]), "gdp_per_capita")
    assign_ranks(cities_list, lambda c: c["growth"], "growth")
    for yk in ("food", "production", "gold", "science", "culture"):
        assign_ranks(cities_list, lambda c, k=yk: c["yields"][k], yk)

    for c in cities_list:
        peers = sorted(
            [o for o in cities_list if o["id"] != c["id"]],
            key=lambda o: abs(math.log(max(1, c["population"]) / max(1, o["population"]))),
        )
        c["peers"] = [o["id"] for o in peers[:5]]

    # Strip private _hint before writing cities.json
    city_hints = {c["id"]: c.pop("_hint") for c in cities_list}
    write_json("cities.json", cities_list)

    # ------------------------------------------------------------------
    # 4. states.json (9 Provinces)
    # ------------------------------------------------------------------
    mw_types = ["hydro", "coal_plant", "gas_plant", "wind", "solar"]
    states_list = []
    for p_idx, p_obj in enumerate(states_meta):
        ab = p_obj["abbr"]
        p_cities = [c for c in cities_list if ab in c["states"]]
        p_pop = sum(c["population"] for c in p_cities)
        p_pop12 = sum(c["pop_series"]["2012"] for c in p_cities)
        p_emp = sum(c["employed"] for c in p_cities)
        p_gdp = sum(c["gdp"] for c in p_cities)
        p_yields = {yk: sum(c["yields"][yk] for c in p_cities) for yk in ("food", "production", "gold", "science", "culture")}
        p_jobs = {jk: sum(c["jobs"][jk] for c in p_cities) for jk in p_cities[0]["jobs"]}

        # Label anchor from mean of province cells
        cells_p = prov_cells[p_idx]
        xs_p = [grid.center_idx(i)[0] for i in cells_p]
        ys_p = [grid.center_idx(i)[1] for i in cells_p]
        span = math.hypot(max(xs_p) - min(xs_p), max(ys_p) - min(ys_p))
        label = {"x": round(float(np.mean(xs_p)), 1), "y": round(float(np.mean(ys_p)), 1), "angle": 0, "size": round(max(7.0, min(14.0, span * 0.08)), 1)}

        # Land shares (0..1)
        land = {k: round(float(np.mean([pct[k][i] for i in cells_p])) / 100.0, 3) for k in pct}

        # Energy summary
        by_type = {t: 0 for t in mw_types}
        sites_cnt = {t: 0 for t in mw_types}
        for it in res_items:
            if it["state"] == ab and it["type"] in by_type:
                by_type[it["type"]] += round(it["value"] or 0)
                sites_cnt[it["type"]] += 1
        energy = {
            "unit": "MW",
            "total": sum(by_type.values()),
            "by_type": by_type,
            "sites": sites_cnt,
            "note": "Major CEB & OSM mapped power plants (>=15 MW); does not include small rooftop solar or mini-hydro.",
        }

        states_list.append({
            "fips": p_obj["fips"],
            "abbr": ab,
            "name": f"{p_obj['name']} Province",
            "population": p_pop,
            "employed": p_emp,
            "yields": p_yields,
            "jobs": p_jobs,
            "median_income": int(round((p_gdp / max(1, p_pop)) * 0.78)),
            "median_rent": int(round(max(55, (p_gdp / max(1, p_pop)) * 0.028))),
            "home_value": int(round(max(18000, (p_gdp / max(1, p_pop)) * 9.5))),
            "unemployment": round(float(np.mean([c["unemployment"] for c in p_cities])), 4),
            "rent_burden": round(float(np.mean([c["rent_burden"] for c in p_cities])), 3),
            "gdp": p_gdp,
            "gdp_year": gdp_year,
            "growth": round((p_pop / max(1, p_pop12)) - 1.0, 4),
            "growth_years": [2012, pop_year],
            "ranks": {},
            "label": label,
            "land": land,
            "energy": energy,
        })

    for yk in ("food", "production", "gold", "science", "culture"):
        ordered = sorted(states_list, key=lambda s: s["yields"][yk], reverse=True)
        for rk, s in enumerate(ordered, start=1):
            s["ranks"][yk] = rk
    write_json("states.json", states_list)

    # ------------------------------------------------------------------
    # 5. nation.json
    # ------------------------------------------------------------------
    nat_emp = sum(s["employed"] for s in states_list)
    nat_yields = {yk: sum(s["yields"][yk] for s in states_list) for yk in ("food", "production", "gold", "science", "culture")}
    nat_jobs = {jk: sum(s["jobs"][jk] for s in states_list) for jk in states_list[0]["jobs"]}
    nat_med_inc = int(round(sum(s["median_income"] * s["population"] for s in states_list) / max(1, nat_pop)))
    nat_med_rent = int(round(sum(s["median_rent"] * s["population"] for s in states_list) / max(1, nat_pop)))
    nat_home_val = int(round(sum(s["home_value"] * s["population"] for s in states_list) / max(1, nat_pop)))
    nat_rent_burden = round(sum(s["rent_burden"] * s["population"] for s in states_list) / max(1, nat_pop), 3)
    nation_json = {
        "vintage": f"World Bank {gdp_year} · DCS & CBSL Est.",
        "year": pop_year,
        "gdp_vintage": f"World Bank / CBSL Provincial GDP ({gdp_year})",
        "nation": {
            "name": "Sri Lanka",
            "population": nat_pop,
            "employed": nat_emp,
            "yields": nat_yields,
            "jobs": nat_jobs,
            "median_income": nat_med_inc,
            "median_rent": nat_med_rent,
            "home_value": nat_home_val,
            "unemployment": round(nat_unemp, 4),
            "rent_burden": nat_rent_burden,
            "gdp": round(nat_gdp_usd),
            "gdp_year": gdp_year,
            "growth": round((nat_pop / max(1, nat_pop_2012)) - 1.0, 4),
            "growth_years": [2012, pop_year],
            "gdp_by_industry": {
                "agriculture": round(nat_gdp_usd * nat_agr_gdp),
                "manufacturing": round(nat_gdp_usd * nat_ind_gdp),
                "services": round(nat_gdp_usd * nat_srv_gdp),
            },
        },
        "yields": [
            {"key": "food", "icon": "y-food", "emoji": "🌾", "label": "Food", "color": "#7fbf3f", "unit": "workers", "description": "Workers in paddy, Ceylon tea, spices, coconut, rubber & coastal fisheries."},
            {"key": "production", "icon": "y-prod", "emoji": "⚙️", "label": "Production", "color": "#d9822b", "unit": "workers", "description": "Workers in manufacturing, apparel, construction, power & gem/graphite mining."},
            {"key": "gold", "icon": "y-gold", "emoji": "🪙", "label": "Gold", "color": "#e8c448", "unit": "usd", "description": "Gross Domestic Product (current USD, World Bank calibrated with CBSL Provincial shares)."},
            {"key": "science", "icon": "y-sci", "emoji": "🔬", "label": "Science", "color": "#58a6ff", "unit": "workers", "description": "Higher education, IT/BPM hubs, engineering & healthcare professionals."},
            {"key": "culture", "icon": "y-cult", "emoji": "🎭", "label": "Culture", "color": "#c07ae8", "unit": "workers", "description": "Heritage, tourism, arts & hospitality workforce across ancient capitals and coasts."},
        ],
        "industries": {
            "agriculture": "Paddy, Tea, Spices & Fisheries",
            "manufacturing": "Apparel, Industry & Mining",
            "construction": "Construction & Civil Works",
            "trade_transport": "Ports, Logistics & Trade",
            "finance_it": "Finance, Banking & IT/BPM",
            "education_health": "Universities, Science & Health",
            "arts_tourism": "Tourism, Heritage & Culture",
            "public_services": "Public Administration & Services",
        },
    }
    write_json("nation.json", nation_json)

    # ------------------------------------------------------------------
    # 6. infrastructure.json
    # ------------------------------------------------------------------
    ports_out = []
    for pid, pname, ptype, rk, tons, lon, lat, prov, cbsa in CURATED_PORTS:
        x, y = proj(lon, lat)
        cell = nearest_land_cell(grid, owner, x, y)
        c_idx = county[cell]
        ports_out.append({
            "id": pid, "name": pname, "type": ptype, "rank": rk,
            "tons": tons, "domestic": round(tons * 0.12), "foreign": round(tons * 0.88),
            "imports": round(tons * 0.54), "exports": round(tons * 0.46), "year": 2023,
            "x": round(x, 2), "y": round(y, 2), "cell": int(cell),
            "county": counties_meta[c_idx]["geoid"] if c_idx >= 0 else None,
            "cbsa": cbsa, "state": prov,
        })

    airports_out = []
    for aid, aname, acity, hub, enp, enp_prev, cargo, lon, lat, prov, cbsa in CURATED_AIRPORTS:
        x, y = proj(lon, lat)
        cell = nearest_land_cell(grid, owner, x, y)
        c_idx = county[cell]
        airports_out.append({
            "id": aid, "name": aname, "city": acity, "hub": hub,
            "enplanements": enp, "enplanements_prev": enp_prev, "cargo_tons": cargo, "year": 2024,
            "x": round(x, 2), "y": round(y, 2), "cell": int(cell),
            "county": counties_meta[c_idx]["geoid"] if c_idx >= 0 else None,
            "cbsa": cbsa, "state": prov,
        })

    infra_json = {
        "version": 1,
        "vintage": {
            "roads": "OpenStreetMap Sri Lanka (Geofabrik)",
            "rail": "OpenStreetMap Sri Lanka Railways",
            "ports": "SLPA Principal Ports (est. throughput)",
            "airports": "AASL Sri Lanka Airports (2024)",
        },
        "sources": ["osm_pbf"],
        "rules": {
            "roads": "Expressways (E01–E04) and A-grade trunk/primary highways rasterized onto adjacent hex edges from OpenStreetMap.",
            "rail": "Sri Lanka Railways Main, Coastal, Northern, Up-Country & Eastern lines from OpenStreetMap.",
            "ports": "Six commercial & regional seaports operated by SLPA and HIPG.",
            "airports": "International and major domestic airports of Sri Lanka.",
        },
        "road_classes": [{"id": "interstate", "name": "Expressway (E-class)"}, {"id": "major", "name": "A-Grade Highway"}],
        "rail_tiers": [{"id": "main", "name": "Main / Coastal / Northern Line"}, {"id": "secondary", "name": "Up-Country / Branch Line"}],
        "hubs": {"L": "International Hub", "M": "Regional Hub", "S": "Secondary International", "N": "Domestic Airport"},
        "roads": enr["roads"],
        "rail": enr["rail"],
        "ports": ports_out,
        "airports": airports_out,
    }
    write_json("infrastructure.json", infra_json)

    # ------------------------------------------------------------------
    # 7. wonders.json
    # ------------------------------------------------------------------
    wonders_out = []
    for wid, wname, wshort, wkind, wrule, wrk, lon, lat, prov, metrics in CURATED_WONDERS:
        x, y = proj(lon, lat)
        cell = nearest_land_cell(grid, owner, x, y)
        c_idx = county[cell]
        geoid = counties_meta[c_idx]["geoid"] if c_idx >= 0 else None
        # Protected cells for large national parks
        p_cells = None
        if wrule == "national_park":
            area = metrics.get("area_km2", 50)
            rad_km = max(3.5, math.sqrt(area / math.pi))
            p_cells = [i for i in land_cells if math.hypot(grid.center_idx(i)[0] - x, grid.center_idx(i)[1] - y) <= rad_km]
            if cell not in p_cells:
                p_cells.append(cell)
        wonders_out.append({
            "id": wid, "name": wname, "short": wshort, "kind": wkind,
            "rule": wrule, "rank": wrk, "metrics": metrics,
            "x": round(x, 2), "y": round(y, 2), "cell": int(cell), "cells": p_cells,
            "county": geoid, "cbsa": dist_to_city.get(geoid), "state": prov,
            "curated": wrule == "landmark",
        })

    wonders_json = {
        "version": 1,
        "vintage": {
            "parks": "DWC Sri Lanka National Parks (2024)",
            "universities": "UGC Sri Lanka Public Universities (2024)",
            "landmarks": "UNESCO World Heritage & National Landmarks",
        },
        "sources": ["osm_pbf"],
        "rules": [
            {"id": "national_park", "kind": "natural", "kinds": ["natural", "recreation", "coastal", "monument"], "year": 2024, "text": "Major Sri Lankan National Parks and UNESCO Biosphere Reserves (Sinharaja, Yala, Wilpattu, Horton Plains, Udawalawe)."},
            {"id": "research_university", "kind": "university", "year": 2024, "text": "Leading national research universities (Peradeniya, Colombo, Moratuwa)."},
            {"id": "landmark", "kind": "landmark", "kinds": ["landmark", "monument"], "curated": True, "text": "UNESCO World Heritage sites and iconic Sri Lankan engineering landmarks (Sigiriya, Temple of the Tooth, Galle Fort, Ruwanwelisaya, Parakrama Samudra, Victoria Dam, Lotus Tower)."},
        ],
        "national": {"park_visits": 1670000, "park_visits_year": 2024, "r1_universities": 17},
        "wonders": wonders_out,
    }
    write_json("wonders.json", wonders_json)

    # ------------------------------------------------------------------
    # 8. lenses.json & counties.json
    # ------------------------------------------------------------------
    # Per-hex population density using real OSM building counts within each District
    hex_density = [None] * n_cells
    hex_income = [None] * n_cells
    hex_poverty = [None] * n_cells
    hex_growth = [None] * n_cells
    hex_bachelors = [None] * n_cells
    hex_broadband = [None] * n_cells
    hex_tea_paddy = [None] * n_cells
    hex_tourism = [None] * n_cells
    hex_disasters = [None] * n_cells
    hex_power = [None] * n_cells
    hex_transport = [None] * n_cells
    hex_elev = [None] * n_cells
    hex_faith = [None] * n_cells
    hex_faith_trad = [None] * n_cells
    hex_amenities = [None] * n_cells

    # Precompute power MW & transport link degree per cell
    cell_mw = defaultdict(float)
    for it in res_items:
        if it["type"] in mw_types and it["value"]:
            cell_mw[it["cell"]] += float(it["value"])
    road_deg = Counter()
    for a, b, cls_idx, _ in enr["roads"]:
        w_r = 2.0 if cls_idx == 0 else 1.0
        road_deg[a] += w_r
        road_deg[b] += w_r
    for a, b, _ in enr["rail"]:
        road_deg[a] += 1.2
        road_deg[b] += 1.2

    # River cells (for flood risk)
    river_cells = set()
    for rv in enr["rivers"]:
        pts = rv["pts"]
        for k in range(0, len(pts) - 1, 2):
            c = grid.cell_at(pts[k], pts[k + 1])
            if c >= 0:
                river_cells.add(c)

    # Smooth power MW & tourism over 2-hex radius for readable lens choropleth
    def smooth_grid(src_vals: dict[int, float], radius_hops: int = 2) -> dict[int, float]:
        out_m = defaultdict(float)
        for c0, val in src_vals.items():
            out_m[c0] += val
            ring = {c0}
            seen = {c0}
            for hop in range(1, radius_hops + 1):
                nxt = set()
                decay = 0.5 ** hop
                for u in ring:
                    for v in grid.neighbours(u):
                        if v not in seen and owner[v] >= 0:
                            seen.add(v)
                            nxt.add(v)
                            out_m[v] += val * decay
                ring = nxt
        return out_m

    mw_smooth = smooth_grid(cell_mw, radius_hops=3)
    tour_raw = {i: enr["tourism_cnt"][i] + enr["heritage_cnt"][i] * 2.0 for i in land_cells if enr["tourism_cnt"][i] or enr["heritage_cnt"][i]}
    tour_smooth = smooth_grid(tour_raw, radius_hops=2)
    trans_smooth = smooth_grid(dict(road_deg), radius_hops=1)

    # Dominant faith tradition mapping (0=Buddhist, 1=Hindu, 2=Muslim, 3=Christian)
    REL_ID = {"buddhist": 0, "hindu": 1, "muslim": 2, "christian": 3}
    PROV_DEFAULT_REL = {"WP": 0, "CP": 0, "SP": 0, "NW": 0, "NC": 0, "UV": 0, "SG": 0, "NP": 1, "EP": 2}
    HEX_AREA_KM2 = 3 * math.sqrt(3) / 2 * (grid.radius ** 2)

    # Compute per-hex values
    for d_idx, c_meta in enumerate(counties_meta):
        geoid = c_meta["geoid"]
        cells_d = dist_cells[d_idx]
        pop_d = dist_pop[geoid]
        pop12_d = dist_pop_2012[geoid]
        gdp_pc = dist_gdp[geoid] / max(1, pop_d)
        _, _, pov_d, grad_d, net_d, ls_prone = DISTRICT_STATS[geoid]
        gr_d = (pop_d / max(1, pop12_d)) - 1.0

        # Distribute district population across hexes proportional to (OSM buildings + 12)
        b_weights = [enr["buildings"][i] + 12.0 for i in cells_d]
        b_tot = sum(b_weights)

        for i, bw in zip(cells_d, b_weights):
            cell_pop = pop_d * (bw / b_tot)
            hex_density[i] = round(cell_pop / HEX_AREA_KM2, 1)
            # Modulate GDP/capita gently by urbanity
            urb_f = 0.85 + 0.35 * (pct["developed"][i] / 100.0)
            hex_income[i] = int(round(gdp_pc * urb_f))
            hex_poverty[i] = round(pov_d, 4)
            hex_growth[i] = round(gr_d, 4)
            hex_bachelors[i] = round(grad_d + (0.04 if enr["uni_cnt"][i] > 0 else 0.0), 4)
            hex_broadband[i] = round(net_d, 4)
            hex_tea_paddy[i] = round((pct["crop"][i] + pct["pasture"][i]) / 100.0, 3)
            hex_tourism[i] = round(tour_smooth.get(i, 0.0), 1)
            hex_power[i] = round(mw_smooth.get(i, 0.0), 1)
            hex_transport[i] = round(trans_smooth.get(i, 0.0), 1)
            hex_elev[i] = int(elev[i])
            hex_faith[i] = round(enr["worship_cnt"][i] * (100.0 / HEX_AREA_KM2), 1)

            rel_str = enr["dominant_rel"][i]
            if rel_str in REL_ID:
                hex_faith_trad[i] = REL_ID[rel_str]
            else:
                hex_faith_trad[i] = PROV_DEFAULT_REL[c_meta["province"]]

            # Flood & Landslide risk index (0..100) from real DEM slope + river proximity + NBRO landslide district
            nb_e = [elev[nb] for nb in grid.neighbours(i) if owner[nb] >= 0]
            slope = (max(nb_e) - min(nb_e)) if nb_e else 0
            ls_score = (35 if ls_prone else 8) + min(45, slope * 0.08)
            fl_score = (35 if i in river_cells else 0) + (20 if elev[i] < 25 and c_meta["province"] in ("WP", "SP", "SG", "EP") else 5)
            hex_disasters[i] = int(round(min(100, max(5, ls_score * 0.55 + fl_score * 0.55))))

            # Wellbeing/Amenities index (100 = average)
            amen = 100.0 + (net_d - 0.50) * 35.0 - (pov_d - 0.12) * 80.0 + min(10.0, trans_smooth.get(i, 0.0) * 1.5)
            hex_amenities[i] = round(amen, 1)

    def pct_domain(vals: list, lo: float = 2, hi: float = 98) -> list[float]:
        nums = [v for v in vals if v is not None]
        if not nums:
            return [0, 1]
        a, b = float(np.percentile(nums, lo)), float(np.percentile(nums, hi))
        if b <= a:
            b = a + 1.0
        return [round(a, 3), round(b, 3)]

    lenses_json = {
        "vintage": "Sri Lanka Open Data (OSM, Copernicus DEM, World Bank, DCS/CBSL Est.)",
        "groups": [
            {"id": "people", "name": "People"},
            {"id": "prosperity", "name": "Economy & Gold"},
            {"id": "knowledge", "name": "Knowledge"},
            {"id": "energy", "name": "Power & Transport"},
            {"id": "hazards", "name": "Hazards"},
            {"id": "faith", "name": "Faith"},
            {"id": "land", "name": "Land & Crops"},
        ],
        "lenses": [
            {
                "id": "density", "group": "people", "name": "Population", "icon": "l-people", "emoji": "👥",
                "unit": "people / km²", "format": "int", "scale": "log", "domain": [20, 4500],
                "ramp": ["#1a2b42", "#2c5e8a", "#58a4b0", "#c9d678", "#f4a261", "#d62828"],
                "higher_is": "neutral", "source": "osm_pbf",
                "description": "Estimated population density per km²: DCS district population spatially disaggregated by real OpenStreetMap building density.",
                "values": hex_density,
                "note": "District totals from DCS/World Bank; sub-district hex weights use OSM building counts.",
            },
            {
                "id": "income", "group": "prosperity", "name": "GDP / Gold", "icon": "l-income", "emoji": "🪙",
                "unit": "USD / capita", "format": "usd", "scale": "linear", "domain": pct_domain(hex_income),
                "ramp": ["#2b2d42", "#4a5759", "#7cb518", "#e9c46a", "#f4a261"],
                "higher_is": "good", "source": "worldbank_lka",
                "description": "Estimated GDP per capita (USD) combining World Bank national GDP with CBSL Provincial GDP shares.",
                "values": hex_income,
                "note": "Provincial CBSL shares apportioned to districts & urban hexes (estimate ≈).",
            },
            {
                "id": "tea_paddy", "group": "land", "name": "Tea & Paddy", "icon": "l-crop", "emoji": "🍵",
                "unit": "share of land", "format": "pct", "scale": "linear", "domain": [0.1, 0.75],
                "ramp": ["#263238", "#4d6b53", "#74a53d", "#b5c952", "#e9d86b"],
                "higher_is": "neutral", "source": "osm_pbf",
                "description": "Combined share of Paddy cropland and Ceylon Tea / plantation estates per hex.",
                "values": hex_tea_paddy,
            },
            {
                "id": "power_grid", "group": "energy", "name": "Power Grid", "icon": "l-energy", "emoji": "⚡",
                "unit": "MW proximity", "format": "float", "scale": "log", "domain": [1, 450],
                "ramp": ["#1b263b", "#2d4f73", "#3a86ff", "#8ecae6", "#ffb703", "#fb8500"],
                "higher_is": "good", "source": "ceb_osm",
                "description": "Generation capacity footprint (MW) around Sri Lanka's hydro, coal, LNG/thermal, wind & solar stations.",
                "values": hex_power,
            },
            {
                "id": "bachelors", "group": "knowledge", "name": "Higher Ed & Science", "icon": "l-grad", "emoji": "🎓",
                "unit": "share of adults", "format": "pct", "scale": "linear", "domain": pct_domain(hex_bachelors),
                "ramp": ["#1d2b44", "#2e4e7e", "#4885b8", "#74c0fc", "#d0ebff"],
                "higher_is": "good", "source": "dcs_est",
                "description": "Estimated share of adults with tertiary/degree qualifications, boosted at UGC university campuses.",
                "values": hex_bachelors,
            },
            {
                "id": "tourism", "group": "prosperity", "name": "Tourism & Parks", "icon": "l-culture", "emoji": "🏛️",
                "unit": "POI density", "format": "float", "scale": "log", "domain": [1, 40],
                "ramp": ["#1f2430", "#4a3f6b", "#8358a8", "#c77dff", "#ffbe0b"],
                "higher_is": "good", "source": "osm_pbf",
                "description": "Density of real OpenStreetMap tourism attractions, heritage monuments, viewpoints & hotels.",
                "values": hex_tourism,
            },
            {
                "id": "disasters", "group": "hazards", "name": "Flood & Landslide", "icon": "l-disasters", "emoji": "🌊",
                "unit": "risk index", "format": "int", "scale": "linear", "domain": [10, 85],
                "ramp": ["#264653", "#2a9d8f", "#e9c46a", "#f4a261", "#e76f51", "#b5173d"],
                "higher_is": "bad", "source": "copernicus_dem",
                "description": "Composite flood & landslide hazard index from Copernicus DEM slope, major river proximity & NBRO landslide-prone districts.",
                "values": hex_disasters,
                "note": "Geospatial hazard proxy combining DEM relief, river basins & NBRO district lists.",
            },
            {
                "id": "transport", "group": "energy", "name": "Transport Links", "icon": "l-road", "emoji": "🛣️",
                "unit": "link score", "format": "float", "scale": "linear", "domain": [0, 12],
                "ramp": ["#1c2533", "#344e6c", "#527999", "#84a9c0", "#e9c46a", "#f4a261"],
                "higher_is": "good", "source": "osm_pbf",
                "description": "Connectivity score from real OpenStreetMap Expressways (E01–E04), A-grade highways & Sri Lanka Railways.",
                "values": hex_transport,
            },
            {
                "id": "elevation", "group": "land", "name": "Elevation (DEM)", "icon": "l-land", "emoji": "⛰️",
                "unit": "metres", "format": "int", "scale": "linear", "domain": [0, 1900],
                "ramp": ["#2d6a4f", "#52b788", "#d8f3dc", "#e9c46a", "#bc6c25", "#6c584c", "#e5e5e5"],
                "higher_is": "neutral", "source": "copernicus_dem",
                "description": "Real Copernicus DEM 90m elevation at each hex center, contrasting the Central Highlands with coastal plains.",
                "values": hex_elev,
            },
            {
                "id": "poverty", "group": "prosperity", "name": "Poverty Est.", "icon": "l-poverty", "emoji": "📉",
                "unit": "share of residents", "format": "pct", "scale": "linear", "domain": pct_domain(hex_poverty),
                "ramp": ["#2a9d8f", "#8ab17d", "#e9c46a", "#f4a261", "#e76f51"],
                "higher_is": "bad", "source": "dcs_est",
                "description": "Estimated district poverty headcount index (DCS HIES baseline).",
                "values": hex_poverty,
            },
            {
                "id": "growth", "group": "people", "name": "Pop. Growth", "icon": "l-growth", "emoji": "📈",
                "unit": f"2012–{pop_year} change", "format": "pct", "scale": "linear", "domain": [0.02, 0.16],
                "ramp": ["#457b9d", "#a8dadc", "#f1faee", "#f4a261", "#e76f51"],
                "higher_is": "neutral", "source": "dcs_est",
                "description": f"Estimated district population growth from 2012 Census to {pop_year}.",
                "values": hex_growth,
            },
            {
                "id": "broadband", "group": "knowledge", "name": "Internet Access", "icon": "l-net", "emoji": "📡",
                "unit": "share of residents", "format": "pct", "scale": "linear", "domain": pct_domain(hex_broadband),
                "ramp": ["#1d3557", "#457b9d", "#74c0fc", "#a8dadc", "#e9c46a"],
                "higher_is": "good", "source": "worldbank_lka",
                "description": "Estimated internet penetration by district calibrated to World Bank LKA national indicator.",
                "values": hex_broadband,
            },
            {
                "id": "amenities", "group": "people", "name": "Wellbeing Index", "icon": "l-amenities", "emoji": "🎭",
                "unit": "index (100 = avg)", "format": "float", "scale": "linear", "domain": [82, 118],
                "ramp": ["#b56576", "#e56b6f", "#eaac8b", "#90be6d", "#43aa8b"],
                "higher_is": "good", "source": "dcs_est",
                "description": "Composite district wellbeing & infrastructure access index (100 = Sri Lanka average).",
                "values": hex_amenities,
                "note": "Composite proxy of connectivity, internet access & low poverty.",
            },
            {
                "id": "faith", "group": "faith", "name": "Places of Worship", "icon": "l-faith", "emoji": "🛕",
                "unit": "sites per 100 km²", "format": "float", "scale": "log", "domain": [1, 120],
                "ramp": ["#1e2230", "#4a3b69", "#8c5a9c", "#d4956a", "#f4d35e"],
                "higher_is": "neutral", "source": "osm_pbf",
                "description": "Density of mapped OpenStreetMap places of worship (temples, kovils, mosques, churches) per 100 km².",
                "values": hex_faith,
                "note": "Counts mapped OSM places of worship; mapping completeness varies by region.",
            },
            {
                "id": "faith_tradition", "group": "faith", "name": "Dominant Tradition", "icon": "l-faith-tradition", "emoji": "☸️",
                "unit": "tradition", "format": "category", "scale": "linear", "domain": [0, 3],
                "categories": [
                    {"id": "buddhist", "name": "Buddhist", "color": "#e9b44c", "description": "Theravada Buddhist temples (Viharas)"},
                    {"id": "hindu", "name": "Hindu", "color": "#e06d53", "description": "Hindu temples (Kovils)"},
                    {"id": "muslim", "name": "Muslim", "color": "#3caea3", "description": "Mosques (Masjids)"},
                    {"id": "christian", "name": "Christian", "color": "#5b8fd9", "description": "Catholic & Protestant churches"},
                ],
                "ramp": ["#e9b44c", "#e06d53", "#3caea3", "#5b8fd9"],
                "higher_is": "neutral", "source": "osm_pbf",
                "description": "Most frequently mapped faith tradition in each hex from OSM place_of_worship tags (with provincial fallback where unmapped).",
                "values": hex_faith_trad,
                "note": "Based on OSM religion=* tags where mapped; provincial majority fallback elsewhere.",
            },
        ],
    }
    write_json("lenses.json", lenses_json)

    # counties.json (25 Districts, column-oriented for Explorer & Advisors)
    county_fields = [
        {"key": "geoid", "label": "Code", "format": "text", "unit": "", "higher_is": "neutral", "source": "gadm_lka_1", "description": "Sri Lanka District code"},
        {"key": "name", "label": "District", "format": "text", "unit": "", "higher_is": "neutral", "source": "gadm_lka_1", "description": "District name"},
        {"key": "state", "label": "Province", "format": "text", "unit": "", "higher_is": "neutral", "source": "gadm_lka_1", "description": "Province abbreviation"},
        {"key": "population", "label": "Population", "format": "int", "unit": "people", "higher_is": "neutral", "source": "dcs_est", "description": "Estimated 2024 population"},
        {"key": "land_km2", "label": "Land Area", "format": "km2", "unit": "km²", "higher_is": "neutral", "source": "gadm_lka_1", "description": "District land area (km²)"},
        {"key": "density", "label": "Density", "format": "float", "unit": "people / km²", "higher_is": "neutral", "source": "dcs_est", "description": "Population per km²"},
        {"key": "income", "label": "GDP / Capita", "format": "usd", "unit": "USD", "higher_is": "good", "source": "worldbank_lka", "description": "Estimated GDP per capita (USD)"},
        {"key": "home_value", "label": "Median Property", "format": "usd", "unit": "USD", "higher_is": "neutral", "source": "dcs_est", "description": "Estimated property value proxy"},
        {"key": "poverty", "label": "Poverty", "format": "pct", "unit": "share", "higher_is": "bad", "source": "dcs_est", "description": "Estimated poverty headcount"},
        {"key": "median_age", "label": "Median Age", "format": "float", "unit": "years", "higher_is": "neutral", "source": "dcs_est", "description": "Estimated median age"},
        {"key": "foreign_born", "label": "Tourism POIs", "format": "float", "unit": "index", "higher_is": "good", "source": "osm_pbf", "description": "Tourism & heritage POI density"},
        {"key": "bachelors", "label": "Higher Ed", "format": "pct", "unit": "share", "higher_is": "good", "source": "dcs_est", "description": "Estimated tertiary education share"},
        {"key": "broadband", "label": "Internet", "format": "pct", "unit": "share", "higher_is": "good", "source": "worldbank_lka", "description": "Estimated internet access"},
        {"key": "commute", "label": "Power MW", "format": "float", "unit": "MW", "higher_is": "good", "source": "ceb_osm", "description": "Mapped power generation capacity (MW)"},
        {"key": "homeownership", "label": "Tea & Paddy", "format": "pct", "unit": "share", "higher_is": "neutral", "source": "osm_pbf", "description": "Tea & paddy agricultural land share"},
        {"key": "uninsured", "label": "Elevation", "format": "int", "unit": "m", "higher_is": "neutral", "source": "copernicus_dem", "description": "Mean district elevation (m)"},
        {"key": "forest", "label": "Forest", "format": "pct", "unit": "share", "higher_is": "neutral", "source": "osm_pbf", "description": "Forest cover share"},
        {"key": "crop", "label": "Paddy/Crop", "format": "pct", "unit": "share", "higher_is": "neutral", "source": "osm_pbf", "description": "Paddy & cropland share"},
        {"key": "pasture", "label": "Tea/Estates", "format": "pct", "unit": "share", "higher_is": "neutral", "source": "osm_pbf", "description": "Tea & plantation estate share"},
        {"key": "developed", "label": "Urban", "format": "pct", "unit": "share", "higher_is": "neutral", "source": "osm_pbf", "description": "Urban/built-up share"},
        {"key": "cbsa", "label": "Anchor City", "format": "text", "unit": "", "higher_is": "neutral", "source": "osm_pbf", "description": "Primary city ID"},
        {"key": "cell", "label": "Cell", "format": "int", "unit": "", "higher_is": "neutral", "source": "gadm_lka_1", "description": "Representative hex cell"},
        {"key": "faith", "label": "Worship Density", "format": "float", "unit": "sites / 100 km²", "higher_is": "neutral", "source": "osm_pbf", "description": "OSM places of worship per 100 km²"},
        {"key": "faith_tradition", "label": "Top Tradition", "format": "text", "unit": "", "higher_is": "neutral", "source": "osm_pbf", "description": "Dominant mapped faith tradition"},
        {"key": "amenities", "label": "Wellbeing", "format": "float", "unit": "index", "higher_is": "good", "source": "dcs_est", "description": "Composite wellbeing index (100 = avg)"},
        {"key": "mhlth", "label": "Flood Risk", "format": "pct", "unit": "index", "higher_is": "bad", "source": "copernicus_dem", "description": "Normalized flood/landslide hazard score"},
        {"key": "loneliness", "label": "Transport", "format": "float", "unit": "score", "higher_is": "good", "source": "osm_pbf", "description": "Mean road/rail connectivity score"},
        {"key": "disasters", "label": "Hazard Index", "format": "int", "unit": "index", "higher_is": "bad", "source": "copernicus_dem", "description": "Flood & landslide risk index (0–100)"},
        {"key": "veterans", "label": "Heritage Sites", "format": "int", "unit": "sites", "higher_is": "good", "source": "osm_pbf", "description": "Mapped OSM heritage & historic sites"},
        {"key": "veterans_pct", "label": "Urban Share", "format": "pct", "unit": "share", "higher_is": "neutral", "source": "osm_pbf", "description": "Urbanized land share"},
        {"key": "armed_forces", "label": "Mil. Bases", "format": "int", "unit": "bases", "higher_is": "neutral", "source": "osm_pbf", "description": "Mapped defense installations"},
        {"key": "armed_forces_pct", "label": "Mil. Share", "format": "pct", "unit": "share", "higher_is": "neutral", "source": "osm_pbf", "description": "Share of national installations"},
    ]
    TRAD_NAMES = ["buddhist", "hindu", "muslim", "christian"]
    county_rows = []
    for d_idx, c_meta in enumerate(counties_meta):
        geoid = c_meta["geoid"]
        cells_d = dist_cells[d_idx]
        pop_d = dist_pop[geoid]
        area_d = c_meta["land_km2"]
        gdp_pc = int(round(dist_gdp[geoid] / max(1, pop_d)))
        _, _, pov_d, grad_d, net_d, _ = DISTRICT_STATS[geoid]
        mw_d = round(sum(it["value"] for it in res_items if it["type"] in mw_types and county[it["cell"]] == d_idx and it["value"]), 1)
        f_sh = round(float(np.mean([pct["forest"][i] for i in cells_d])) / 100.0, 3)
        c_sh = round(float(np.mean([pct["crop"][i] for i in cells_d])) / 100.0, 3)
        p_sh = round(float(np.mean([pct["pasture"][i] for i in cells_d])) / 100.0, 3)
        u_sh = round(float(np.mean([pct["developed"][i] for i in cells_d])) / 100.0, 3)
        mean_elev = int(round(float(np.mean([elev[i] for i in cells_d]))))
        mean_faith = round(float(np.mean([hex_faith[i] for i in cells_d])), 1)
        top_trad = Counter([hex_faith_trad[i] for i in cells_d]).most_common(1)[0][0]
        mean_amen = round(float(np.mean([hex_amenities[i] for i in cells_d])), 1)
        mean_haz = int(round(float(np.mean([hex_disasters[i] for i in cells_d]))))
        mean_tour = round(float(np.mean([hex_tourism[i] for i in cells_d])), 1)
        mean_trans = round(float(np.mean([hex_transport[i] for i in cells_d])), 1)
        herit_cnt = int(sum(enr["heritage_cnt"][i] for i in cells_d))
        mil_cnt = sum(1 for m in CURATED_MILITARY if county[nearest_land_cell(grid, owner, *proj(m[5], m[6]))] == d_idx)

        county_rows.append([
            geoid, c_meta["name"], c_meta["province"], pop_d, area_d, round(pop_d / max(1.0, area_d), 1),
            gdp_pc, int(round(max(18000, gdp_pc * 9.5))), pov_d, 33.4, mean_tour, grad_d, net_d,
            mw_d, round(c_sh + p_sh, 3), mean_elev, f_sh, c_sh, p_sh, u_sh,
            dist_to_city.get(geoid), c_meta["cell"],
            mean_faith, TRAD_NAMES[top_trad], mean_amen, round(mean_haz / 100.0, 3), mean_trans,
            mean_haz, herit_cnt, u_sh, mil_cnt, round(mil_cnt / max(1, len(CURATED_MILITARY)), 4),
        ])

    counties_json = {
        "vintage": "Sri Lanka 25 Districts (2024)",
        "fields": county_fields,
        "columns": [f["key"] for f in county_fields],
        "rows": county_rows,
    }
    write_json("counties.json", counties_json)

    # ------------------------------------------------------------------
    # 9. trade.json (Inter-Provincial Corridors along real OSM road/rail graph)
    # ------------------------------------------------------------------
    road_map = {(a, b): cls_idx for a, b, cls_idx, _ in enr["roads"]}
    rail_map = {(a, b): tier for a, b, tier in enr["rail"]}
    city_by_id = {c["id"]: c for c in cities_list}

    zone_ids = ["WP", "CP", "SP", "NW", "SG", "EP", "NC", "UV", "NP"]
    zone_anchor_city = {
        "WP": "LK-CMB", "CP": "LK-KDY", "SP": "LK-GAL", "NW": "LK-KUR",
        "SG": "LK-RAT", "EP": "LK-TRC", "NC": "LK-ANP", "UV": "LK-BAD", "NP": "LK-JAF",
    }
    corridors = [
        ("WP", "CP", 6800.0, "tea_apparel", "truck", 0.72, 0.24),
        ("WP", "SP", 5900.0, "port_logistics", "truck", 0.78, 0.16),
        ("WP", "NW", 5400.0, "agri_industry", "truck", 0.76, 0.18),
        ("WP", "SG", 3900.0, "gems_rubber", "truck", 0.85, 0.05),
        ("WP", "NC", 3400.0, "paddy_rice", "truck", 0.68, 0.28),
        ("WP", "EP", 3100.0, "energy_port", "truck", 0.66, 0.22),
        ("WP", "UV", 2600.0, "tea_produce", "truck", 0.70, 0.25),
        ("WP", "NP", 2400.0, "northern_trade", "rail", 0.52, 0.42),
        ("CP", "UV", 1450.0, "highland_tea", "truck", 0.75, 0.22),
        ("SP", "EP", 1180.0, "coastal_freight", "water", 0.55, 0.05),
    ]

    routes_out = []
    zone_partners = defaultdict(list)
    for rk, (za, zb, val_m, comm, top_m, s_truck, s_rail) in enumerate(corridors, start=1):
        ca = city_by_id[zone_anchor_city[za]]
        cb = city_by_id[zone_anchor_city[zb]]
        path = shortest_hex_path(grid, owner, road_map, rail_map, ca["cell"], cb["cell"])
        dist_km = round(math.hypot(ca["x"] - cb["x"], ca["y"] - cb["y"]))
        s_water = max(0.0, round(1.0 - s_truck - s_rail, 3))
        routes_out.append({
            "a": za, "b": zb, "rank": rk, "value_musd": val_m,
            "tons_k": round(val_m * 0.48, 1), "tmiles_m": round(val_m * 0.48 * dist_km / 1000, 1),  # tons_k × km → million ton-km
            "modes": {"truck": s_truck, "rail": s_rail, "water": s_water, "air": 0.0, "multiple": 0.0, "pipeline": 0.0, "other": 0.0},
            "top_mode": top_m, "top_commodity": comm, "dist_km": dist_km, "path": path,
        })
        zone_partners[za].append([zb, val_m, top_m])
        zone_partners[zb].append([za, val_m, top_m])

    # Each zone's foreign trade is the national total split by its share of inter-provincial freight, so zones add up.
    national_musd = {"domestic": 36500.0, "import": 18841.4, "export": 12772.0}  # trade: CBSL merchandise totals, 2024
    freight_all = sum(p[1] for ps in zone_partners.values() for p in ps)
    zones_out = []
    for z in zone_ids:
        c = city_by_id[zone_anchor_city[z]]
        z_cities = [ci["id"] for ci in cities_list if z in ci["states"]]
        tot_out = round(sum(p[1] for p in zone_partners[z]), 1)
        zones_out.append({
            "id": z, "faf": [z], "name": f"{next(s['name'] for s in states_meta if s['abbr'] == z)} Province",
            "short": next(s["name"] for s in states_meta if s["abbr"] == z),
            "kind": "metro", "states": [z], "cities": z_cities,
            "counties": sum(1 for cm in counties_meta if cm["province"] == z),
            "anchor": {"cell": c["cell"], "x": c["x"], "y": c["y"], "city": c["id"]},
            "partners": sorted(zone_partners[z], key=lambda p: p[1], reverse=True)[:5],
            "totals_musd": {"within": round(tot_out * 0.65, 1), "other_zones": tot_out, **{k: round(national_musd[k] * tot_out / freight_all, 1) for k in ("import", "export")}},
        })

    trade_json = {
        "version": 1, "vintage": "Sri Lanka Inter-Provincial Corridor Model (2024)", "year": 2024,
        "sources": ["osm_pbf", "worldbank_lka", "dcs_est"],
        "rule": "Top 10 inter-provincial economic & freight corridors routed along real OpenStreetMap expressways, A-grade highways & Sri Lanka Railways.",
        "path_note": "Paths follow real OSM road/rail hex links; corridor dollar values are gravity estimates calibrated to CBSL Provincial GDP.",
        "units": {"value_musd": "million USD (est.)", "tons_k": "thousand metric tons (est.)", "tmiles_m": "million ton-km"},
        "modes": [
            {"id": "truck", "name": "Highway / Expressway"}, {"id": "rail", "name": "Sri Lanka Railways"},
            {"id": "water", "name": "Coastal Shipping"}, {"id": "air", "name": "Air Cargo"},
            {"id": "multiple", "name": "Multimodal"}, {"id": "pipeline", "name": "Pipeline"}, {"id": "other", "name": "Other"},
        ],
        "commodities": {
            "tea_apparel": "Ceylon Tea, Apparel & Consumer Goods",
            "port_logistics": "Container Freight & Southern Expressway Trade",
            "agri_industry": "Coconut, Poultry, Apparel & Industrial Cargo",
            "gems_rubber": "Rubber, Tea, Gems & Construction Materials",
            "paddy_rice": "Paddy, Rice & Dry-Zone Produce",
            "energy_port": "Fuel, Grain & Trincomalee Port Cargo",
            "tea_produce": "Up-Country Vegetables & Uva Tea",
            "northern_trade": "Northern Line Rail & Agricultural Trade",
            "highland_tea": "Highland Tea & Tourism Flows",
            "coastal_freight": "Eastern & Southern Coastal Shipping",
        },
        "national_musd": national_musd,
        "zones": zones_out,
        "routes": routes_out,
    }
    write_json("trade.json", trade_json)

    # ------------------------------------------------------------------
    # 10. citizens.json (City View)
    # ------------------------------------------------------------------
    nat_wf_sh = {"executive": 0.08, "engineer": 0.07, "scholar": 0.08, "healer": 0.05, "service": 0.22, "clerk": 0.11, "farmer": 0.24, "builder": 0.08, "maker": 0.07}
    nat_age_sh = {"child": 0.24, "young": 0.26, "midlife": 0.34, "elder": 0.16}
    nat_com_sh = {"drove_alone": 0.22, "carpool": 0.14, "transit": 0.38, "walk": 0.16, "other": 0.05, "home": 0.05}
    nat_edu_sh = {"less_than_hs": 0.26, "high_school": 0.38, "some_college": 0.26, "bachelors": 0.07, "graduate": 0.03}
    nat_nat_sh = {"born_in_state": 0.86, "other_state": 0.12, "native_abroad": 0.01, "foreign_born": 0.01}

    def build_citizen_row(pop: int, emp: int, wf_sh: dict, age_sh: dict, com_sh: dict, edu_sh: dict, nat_sh: dict, reliable: bool = True, is_nat: bool = False) -> dict:
        def pack(total: int, sh: dict, n_figs: int | None = None) -> dict:
            s_tot = sum(sh.values())
            norm = {k: round(v / s_tot, 3) for k, v in sh.items()}
            counts = {k: int(round(total * norm[k])) for k in sh}
            out = {"total": total, "counts": counts, "shares": norm}
            if n_figs is not None:
                out["figures"] = largest_remainder(norm, n_figs)
            return out

        wf = pack(emp, wf_sh, 20)
        ag = pack(pop, age_sh, 10)
        ag["median"] = 33.4
        cm = pack(emp, com_sh, 10)
        ed = pack(int(pop * 0.66), edu_sh)
        ed["bachelors_plus"] = round(ed["shares"]["bachelors"] + ed["shares"]["graduate"], 3)
        nt = pack(pop, nat_sh)
        nt["foreign_born"] = nt["shares"]["foreign_born"]
        nt["born_in_state"] = nt["shares"]["born_in_state"]

        specs = []
        if not is_nat:
            for k, v in wf["shares"].items():
                nv = nat_wf_sh[k]
                if max(v, nv) >= 0.02 and v / nv >= 1.35:
                    specs.append({"row": "workforce", "key": k, "share": v, "national": nv, "ratio": round(v / nv, 2)})
            specs.sort(key=lambda s: s["ratio"], reverse=True)
            specs = specs[:4]
        row = {"workforce": wf, "age": ag, "commute": cm, "education": ed, "nativity": nt, "specialists": specs}
        if not is_nat:
            row["reliable"] = reliable
        return row

    cit_cities = {}
    for c in cities_list:
        hint = city_hints[c["id"]]
        wf = dict(nat_wf_sh)
        com = dict(nat_com_sh)
        edu = dict(nat_edu_sh)
        if hint == "capital_port":
            wf.update({"executive": 0.16, "engineer": 0.15, "scholar": 0.11, "farmer": 0.03, "service": 0.25, "clerk": 0.15, "maker": 0.06})
            com.update({"transit": 0.46, "drove_alone": 0.28, "home": 0.09})
            edu.update({"bachelors": 0.14, "graduate": 0.06, "less_than_hs": 0.14})
        elif hint in ("heritage_campus", "coastal_campus"):
            wf.update({"scholar": 0.17, "engineer": 0.10, "service": 0.26, "farmer": 0.14})
            edu.update({"bachelors": 0.11, "graduate": 0.05})
        elif hint in ("tea_highland", "tea_resort", "paddy_agri", "plantation", "spices_agri", "fisheries"):
            wf.update({"farmer": 0.44, "service": 0.18, "engineer": 0.04, "executive": 0.04})
            com.update({"walk": 0.30, "transit": 0.36, "drove_alone": 0.14})
        elif hint == "industrial":
            wf.update({"maker": 0.20, "builder": 0.13, "engineer": 0.09, "farmer": 0.08})
        cit_cities[c["id"]] = build_citizen_row(c["population"], c["employed"], wf, nat_age_sh, com, edu, nat_nat_sh, reliable=c["metro"])

    citizens_json = {
        "version": 1, "vintage": "Sri Lanka Labor Force Estimates (2024)", "year": 2024, "sources": ["worldbank_lka"],
        "figures": {"workforce": 20, "age": 10, "commute": 10},
        "rows": {
            "workforce": "Employed workers by occupation group (est.)",
            "age": "Resident population by age bracket",
            "commute": "Daily commute mode (bus/rail, vehicle, walk)",
            "education": "Adults 25+ by educational attainment",
            "nativity": "Birthplace & internal migration",
        },
        "groups": {
            "workforce": [
                {"key": "executive", "label": "Managers & executives", "icon": "c-executive", "lines": "ISCO 1"},
                {"key": "engineer", "label": "Engineers & IT", "icon": "c-engineer", "lines": "ISCO 21/25"},
                {"key": "scholar", "label": "Educators & scholars", "icon": "c-scholar", "lines": "ISCO 23"},
                {"key": "healer", "label": "Health workers", "icon": "c-healer", "lines": "ISCO 22"},
                {"key": "service", "label": "Trade & hospitality", "icon": "c-service", "lines": "ISCO 5"},
                {"key": "clerk", "label": "Office & clerical", "icon": "c-clerk", "lines": "ISCO 4"},
                {"key": "farmer", "label": "Tea, paddy & fisheries", "icon": "c-farmer", "lines": "ISCO 6"},
                {"key": "builder", "label": "Construction & trades", "icon": "c-builder", "lines": "ISCO 7"},
                {"key": "maker", "label": "Apparel & factory", "icon": "c-maker", "lines": "ISCO 8"},
            ],
            "age": [
                {"key": "child", "label": "Under 15", "icon": "c-child", "lines": "0–14"},
                {"key": "young", "label": "Young adults", "icon": "c-young", "lines": "15–34"},
                {"key": "midlife", "label": "Midlife", "icon": "c-midlife", "lines": "35–59"},
                {"key": "elder", "label": "Seniors 60+", "icon": "c-elder", "lines": "60+"},
            ],
            "commute": [
                {"key": "drove_alone", "label": "Motorbike / Car", "icon": "c-car", "lines": "Private"},
                {"key": "carpool", "label": "Three-wheeler / Van", "icon": "c-carpool", "lines": "Shared"},
                {"key": "transit", "label": "Bus & Train", "icon": "c-transit", "lines": "Public"},
                {"key": "walk", "label": "Walk / Cycle", "icon": "c-walk", "lines": "Active"},
                {"key": "other", "label": "Other", "icon": "c-other", "lines": "Other"},
                {"key": "home", "label": "Work from home", "icon": "c-home", "lines": "Remote"},
            ],
            "education": [
                {"key": "less_than_hs", "label": "Primary / Lower Sec.", "icon": "c-edu", "lines": "< O/L"},
                {"key": "high_school", "label": "GCE O/L", "icon": "c-edu", "lines": "O/L"},
                {"key": "some_college", "label": "GCE A/L & Diploma", "icon": "c-edu", "lines": "A/L"},
                {"key": "bachelors", "label": "Bachelor's degree", "icon": "c-edu", "lines": "Degree"},
                {"key": "graduate", "label": "Postgraduate", "icon": "c-edu", "lines": "Postgrad"},
            ],
            "nativity": [
                {"key": "born_in_state", "label": "Born in province", "icon": "c-home", "lines": "Local"},
                {"key": "other_state", "label": "Other province", "icon": "c-move", "lines": "Internal"},
                {"key": "native_abroad", "label": "Returning diaspora", "icon": "c-globe", "lines": "Diaspora"},
                {"key": "foreign_born", "label": "Foreign residents", "icon": "c-globe", "lines": "Foreign"},
            ],
        },
        "rule": {"specialist_high": 1.35, "specialist_low": 0.67, "min_share": 0.02, "max_high": 4, "max_low": 2, "text": "Specialists highlight occupations >= 1.35x the Sri Lanka national share."},
        "national": build_citizen_row(nat_pop, nat_emp, nat_wf_sh, nat_age_sh, nat_com_sh, nat_edu_sh, nat_nat_sh, is_nat=True),
        "cities": cit_cities,
    }
    write_json("citizens.json", citizens_json)

    # ------------------------------------------------------------------
    # 11. districts.json (City View & Advisors specializations)
    # ------------------------------------------------------------------
    dist_catalog = [
        {"id": "campus", "name": "Campus", "icon": "d-campus", "color": "#4a7bd0", "naics": ["6113", "5415"], "own": [1, 5], "sub": {"6113": "Universities", "5415": "IT & BPM"}, "badge": {"id": "scientific", "label": "Knowledge city", "labels": {"6113": "University city", "5415": "Tech hub"}}, "description": "Universities, research institutes & IT/BPM hubs.", "caveat": None},
        {"id": "commercial_hub", "name": "Commercial hub", "icon": "d-commercial", "color": "#d4a63a", "naics": ["52"], "own": [5], "sub": {"522": "Banking & Finance"}, "badge": {"id": "commercial", "label": "Finance city", "labels": {}}, "description": "Banking, insurance & commercial headquarters.", "caveat": None},
        {"id": "industrial_zone", "name": "Industrial zone", "icon": "d-industrial", "color": "#c97438", "naics": ["31-33", "212"], "own": [5], "sub": {"315": "Apparel & Textiles", "212": "Gems & Graphite"}, "badge": {"id": "industrial", "label": "Industrial hub", "labels": {"315": "Apparel hub", "212": "Gem & mineral city"}}, "description": "Free Trade Zones, apparel manufacturing & mining.", "caveat": None},
        {"id": "harbor", "name": "Harbor", "icon": "d-harbor", "color": "#3a8fb7", "naics": ["483", "4883"], "own": [1, 5], "sub": {"4883": "Deep-Sea Port"}, "badge": {"id": "maritime", "label": "Port city", "labels": {}}, "description": "Deep-sea transshipment & commercial seaports.", "caveat": None},
        {"id": "theater_square", "name": "Heritage square", "icon": "d-theater", "color": "#a85ec9", "naics": ["711", "712"], "own": [1, 5], "sub": {"712": "UNESCO Heritage"}, "badge": {"id": "cultural", "label": "Heritage city", "labels": {}}, "description": "Ancient capitals, UNESCO sites & cultural centers.", "caveat": None},
        {"id": "entertainment_complex", "name": "Tourism & Resort", "icon": "d-entertainment", "color": "#d95b8b", "naics": ["721"], "own": [5], "sub": {"721": "Hospitality & Eco-Tourism"}, "badge": {"id": "entertainment", "label": "Resort city", "labels": {}}, "description": "Coastal beaches, highland tea retreats & wildlife safaris.", "caveat": None},
        {"id": "aerodrome", "name": "Aerodrome", "icon": "d-aerodrome", "color": "#6495ed", "naics": ["481"], "own": [1, 5], "sub": {"481": "International Aviation"}, "badge": {"id": "aviation", "label": "Air hub", "labels": {}}, "description": "International aviation gateways & cargo terminals.", "caveat": None},
        {"id": "government_plaza", "name": "Government plaza", "icon": "d-government", "color": "#7b8a99", "naics": ["921"], "own": [1], "sub": {"921": "National Capital"}, "badge": {"id": "governmental", "label": "Capital city", "labels": {}}, "description": "Parliament, ministries & provincial councils.", "caveat": None},
        {"id": "aqueduct", "name": "Power & Irrigation", "icon": "d-aqueduct", "color": "#45b7aa", "naics": ["22"], "own": [1, 5], "sub": {"2211": "Hydro / Wind / Coal Power"}, "badge": {"id": "utility", "label": "Energy hub", "labels": {}}, "description": "Major hydro dams, wind farms & power complexes.", "caveat": None},
    ]

    HINT_TO_DISTRICTS = {
        "capital_port": [("harbor", 3.4, "4883", "Port city"), ("commercial_hub", 2.9, "522", "Finance city"), ("campus", 2.1, "5415", "Tech hub"), ("government_plaza", 2.6, "921", "Capital city")],
        "industrial": [("industrial_zone", 2.8, "315", "Apparel hub"), ("commercial_hub", 1.5, "522", "Finance city")],
        "aerodrome": [("aerodrome", 4.5, "481", "Air hub"), ("industrial_zone", 2.2, "315", "Apparel hub")],
        "heritage_campus": [("theater_square", 3.2, "712", "Heritage city"), ("campus", 2.6, "6113", "University city")],
        "heritage_port": [("theater_square", 3.1, "712", "Heritage city"), ("harbor", 2.2, "4883", "Port city"), ("entertainment_complex", 2.4, "721", "Resort city")],
        "heritage_paddy": [("theater_square", 3.5, "712", "Heritage city")],
        "mining_gems": [("industrial_zone", 3.4, "212", "Gem & mineral city")],
        "port_logistics": [("harbor", 3.8, "4883", "Port city"), ("aerodrome", 2.1, "481", "Air hub")],
        "naval_port": [("harbor", 3.6, "4883", "Port city"), ("entertainment_complex", 1.9, "721", "Resort city")],
        "tea_resort": [("entertainment_complex", 3.1, "721", "Resort city"), ("aqueduct", 2.5, "2211", "Energy hub")],
        "tea_highland": [("aqueduct", 2.2, "2211", "Energy hub"), ("entertainment_complex", 1.8, "721", "Resort city")],
        "energy_utility": [("aqueduct", 4.2, "2211", "Energy hub")],
        "energy_wind": [("aqueduct", 3.8, "2211", "Energy hub")],
        "coastal_campus": [("campus", 2.1, "6113", "University city"), ("entertainment_complex", 1.9, "721", "Resort city")],
    }

    dist_cities_out = {}
    dist_counties_out = {}
    for c in cities_list:
        hint = city_hints[c["id"]]
        spec_list = HINT_TO_DISTRICTS.get(hint, [("industrial_zone", 1.4, "315", "Regional hub")])
        d_objs = []
        city_avg_pay = int(round((c["gdp"] / max(1, c["population"])) * 0.62))
        for did, lq, sub, lbl in spec_list:
            d_emp = int(round(c["employed"] * min(0.28, 0.05 * lq)))
            d_objs.append({
                "id": did, "lq": lq, "emp": d_emp, "share": round(d_emp / max(1, c["employed"]), 3),
                "avg_pay": city_avg_pay, "sub": sub, "sub_lq": round(lq * 1.15, 2), "sub_emp": int(d_emp * 0.65),
                "sub_lower_bound": False, "via": "broad", "strength": int(round(d_emp * (1 - 1 / lq))),
                "suppressed": 0, "lower_bound": False,
            })
        top_d = d_objs[0]
        top_lbl = "Capital city" if c["capital"] else spec_list[0][3]
        cat_match = next(x for x in dist_catalog if x["id"] == top_d["id"])
        dist_cities_out[c["id"]] = {
            "emp": c["employed"], "avg_pay": city_avg_pay, "counties": [1, 1],
            "top": [{"naics": top_d["sub"], "emp": top_d["emp"], "lq": top_d["lq"], "avg_pay": city_avg_pay, "oty_pct": 0.025, "suppressed": 0, "lower_bound": False}],
            "districts": d_objs,
            "badge": {"id": cat_match["badge"]["id"], "label": top_lbl, "district": top_d["id"], "basis": "osm_cbsl", "text": f"{cat_match['name']}: {top_d['lq']:.1f}× national specialization"},
        }
        geoid = c["counties"][0]
        if geoid not in dist_counties_out:
            dist_counties_out[geoid] = {"emp": c["employed"], "districts": [[d["id"], d["lq"], d["emp"]] for d in d_objs]}

    districts_json = {
        "version": 1, "vintage": "Sri Lanka City Specializations (2024)", "year": 2024, "sources": ["osm_pbf", "worldbank_lka"],
        "rule": {"min_lq": 1.25, "min_jobs": 1000, "min_share": 0.01, "specialty_lq": 3.0, "specialty_jobs": 5000, "specialty_share": 0.005, "max_per_city": 5, "harbor_needs_water": True, "badge_lq": 6.0, "badge_share": 0.03, "college_share": 0.15, "text": "District plaques reflect real Sri Lankan ports, airports, universities, UNESCO heritage, power stations & industrial zones.", "county_note": "Modeled at District level from OSM infrastructure & CBSL sector baselines."},
        "catalog": dist_catalog,
        "industries": {
            "6113": {"title": "National Universities & Higher Ed", "us_emp": 120000},
            "5415": {"title": "IT, Software & BPM Services", "us_emp": 145000},
            "522": {"title": "Banking & Financial Services", "us_emp": 180000},
            "315": {"title": "Apparel, Textiles & Manufacturing", "us_emp": 650000},
            "212": {"title": "Gemstones & Graphite Mining", "us_emp": 95000},
            "4883": {"title": "Maritime Ports & Transshipment", "us_emp": 85000},
            "712": {"title": "UNESCO Heritage & Cultural Sites", "us_emp": 110000},
            "721": {"title": "Tourism & Hospitality", "us_emp": 320000},
            "481": {"title": "Aviation & Air Cargo", "us_emp": 45000},
            "921": {"title": "Public Administration", "us_emp": 480000},
            "2211": {"title": "Power Generation & Irrigation", "us_emp": 65000},
        },
        "national": {"emp": nat_emp, "avg_pay": int(round((nat_gdp_usd / max(1, nat_pop)) * 0.62))},
        "cities": dist_cities_out,
        "counties": dist_counties_out,
    }
    write_json("districts.json", districts_json)

    # ------------------------------------------------------------------
    # 12. military.json
    # ------------------------------------------------------------------
    mil_insts = []
    for mid, mname, comp, tier, area, lon, lat, prov, cbsa in CURATED_MILITARY:
        x, y = proj(lon, lat)
        cell = nearest_land_cell(grid, owner, x, y)
        c_idx = county[cell]
        mil_insts.append({
            "id": mid, "name": mname, "component": comp, "joint": False, "status": "act",
            "tier": tier, "curated": True, "area_km2": area, "cells": None,
            "x": round(x, 2), "y": round(y, 2), "cell": int(cell),
            "county": counties_meta[c_idx]["geoid"] if c_idx >= 0 else None,
            "cbsa": cbsa, "state": prov, "state_filed": prov,
        })

    # Illustrative provincial distribution of Sri Lanka Armed Forces (sums exactly to national 240,000 active / 15,000 civilian)
    MIL_PROV_SHARES = {
        "WP": 0.24, "NP": 0.20, "EP": 0.18, "NC": 0.12,
        "SP": 0.08, "UV": 0.06, "CP": 0.05, "NW": 0.04, "SG": 0.03,
    }
    mil_states = {}
    for st in states_meta:
        ab = st["abbr"]
        sh = MIL_PROV_SHARES[ab]
        act_army = int(round(160000 * sh))
        act_navy = int(round(50000 * sh))
        act_af = int(round(30000 * sh))
        act_tot = act_army + act_navy + act_af
        civ_tot = int(round(15000 * sh))
        mil_states[ab] = {
            "personnel": {
                "active": {"army": act_army, "navy": act_navy, "marines": 0, "air_force": act_af, "space_force": 0, "coast_guard": 0, "total": act_tot},
                "guard_reserve": {"total": 0},
                "civilian": {"total": civ_tot},
                "total": act_tot + civ_tot,
            },
            "spending": None,
        }

    military_json = {
        "version": 1,
        "vintage": {"installations": "OpenStreetMap & Public Defense Directories (2024)", "personnel": "Public Estimates", "spending": "N/A", "acs": "N/A"},
        "sources": ["osm_pbf"],
        "rule": "Major Sri Lanka Army, Navy & Air Force bases mapped from public geospatial sources.",
        "rules": {"tier": "Major regional HQ / dockyard / air base vs. secondary training base.", "ranges": "None mapped.", "encampment": "Cities hosting a major defense HQ or naval dockyard.", "installations": "Curated active bases.", "names": "Official Sri Lanka Armed Forces names."},
        "flagships": ["SLNS Dockyard Trincomalee", "SLAF Base Katunayake", "Panagoda Army Cantonment"],
        "caveats": "Base-level personnel figures are not officially published; provincial figures are illustrative estimates.",
        "components": [{"id": "army", "name": "Sri Lanka Army", "codes": ["sla"]}, {"id": "navy", "name": "Sri Lanka Navy", "codes": ["sln"]}, {"id": "air_force", "name": "Sri Lanka Air Force", "codes": ["slaf"]}],
        "installations": mil_insts,
        "ranges": [],
        "states": mil_states,
        "national": {"personnel": {"active": {"army": 160000, "navy": 50000, "air_force": 30000, "total": 240000}, "total": 255000}, "personnel_scope": "Sri Lanka Armed Forces (public est.)", "spending": None, "veterans": None, "armed_forces_resident": 240000, "acs_scope": "Sri Lanka"},
        "cities": {
            "LK-TRC": {"tier": "fortress", "armed_forces": 22000, "share": 0.06, "naval": True, "installations": ["sl-trinco-navy", "sl-chinabay-af"], "installation_count": 2},
            "LK-JAF": {"tier": "garrison", "armed_forces": 18000, "share": 0.04, "naval": False, "installations": ["sl-palaly-army"], "installation_count": 1},
            "LK-NEG": {"tier": "garrison", "armed_forces": 12000, "share": 0.025, "naval": False, "installations": ["sl-katunayake-af"], "installation_count": 1},
        },
    }
    write_json("military.json", military_json)

    # ------------------------------------------------------------------
    # 13. disasters.json (Flood, Landslide, Drought & Cyclone Hazard Ledger)
    # ------------------------------------------------------------------
    dis_rows = []
    dis_states = defaultdict(lambda: {"total": 0, "statewide": 0, "by_type": {"hurricane": 0, "flood": 0, "fire": 0, "severe_storm": 0, "winter": 0, "other": 0}})
    for d_idx, c_meta in enumerate(counties_meta):
        geoid = c_meta["geoid"]
        prov = c_meta["province"]
        _, _, _, _, _, ls_prone = DISTRICT_STATS[geoid]
        mean_haz = int(round(float(np.mean([hex_disasters[i] for i in dist_cells[d_idx]]))))
        fl = max(1, round(mean_haz / 10))
        ls = max(0, round(mean_haz / 14)) if ls_prone else 0
        cyc = 3 if prov in ("EP", "NP", "SP") else 1
        drg = 4 if prov in ("NC", "NP", "EP", "NW", "UV") else 1
        tot = fl + ls + cyc + drg
        dis_rows.append([geoid, tot, cyc, fl, drg, ls, 0, 0, "2024-06-02"])
        st_d = dis_states[prov]
        st_d["total"] += tot
        st_d["by_type"]["hurricane"] += cyc
        st_d["by_type"]["flood"] += fl
        st_d["by_type"]["fire"] += drg
        st_d["by_type"]["severe_storm"] += ls

    disasters_json = {
        "version": 1, "sources": ["copernicus_dem"],
        "vintage": {"fema": "Sri Lanka Monsoon Flood & NBRO Landslide Hazard Profile (2024)", "noaa": "Major Hydro-Meteorological Events (2000–2024)"},
        "fema": {
            "window": ["2000-01-01", "2024-12-31"], "as_of": "2024-12-31",
            "rule": "Composite district hazard counts derived from NBRO landslide-prone designations, river-basin flood exposure & Copernicus DEM relief.",
            "types": [
                {"id": "hurricane", "name": "Cyclones & Depressions", "incident_types": ["Cyclone"]},
                {"id": "flood", "name": "Monsoon Floods", "incident_types": ["Flood"]},
                {"id": "fire", "name": "Dry-Zone Drought", "incident_types": ["Drought"]},
                {"id": "severe_storm", "name": "Landslides & Slope Failure", "incident_types": ["Landslide"]},
                {"id": "winter", "name": "Coastal Erosion", "incident_types": ["Erosion"]},
                {"id": "other", "name": "Other Hazards", "incident_types": []},
            ],
            "counties": {"columns": ["geoid", "total", "hurricane", "flood", "fire", "severe_storm", "winter", "other", "last_date"], "rows": dis_rows},
            "states": dict(dis_states),
            "recent_days": 365,
            "recent": [
                {"disaster": 202406, "type": "flood", "incident_type": "Southwest Monsoon Floods", "title": "Kelani, Kalu & Gin Basin Floods (June 2024)", "date": "2024-06-02", "state": "WP", "counties": ["11", "12", "13", "91", "31", "32"], "statewide": False, "areas": 6},
                {"disaster": 202311, "type": "severe_storm", "incident_type": "Landslide Warning", "title": "Central Highlands & Uva Slope Advisories", "date": "2023-11-18", "state": "CP", "counties": ["21", "23", "81", "91", "92"], "statewide": False, "areas": 5},
            ],
        },
        "noaa": {
            "years": [2000, 2024], "final": True, "unit": "USD (est.)", "rule": "Major historical Sri Lanka hydro-meteorological events.",
            "types": [{"id": "drought", "name": "Drought"}, {"id": "flooding", "name": "Monsoon Flooding"}, {"id": "tropical_cyclone", "name": "Bay of Bengal Cyclone"}],
            "states": {},
            "national": {
                "events": 28, "cost_usd": 4.2e9, "deaths": 1250,
                "by_year": [{"year": 2016, "events": 2, "cost_usd": 6.5e8}, {"year": 2017, "events": 2, "cost_usd": 7.8e8}, {"year": 2024, "events": 2, "cost_usd": 2.4e8}],
                "costliest": [
                    {"name": "Southwest Monsoon Floods & Landslides (May 2017)", "type": "Monsoon Flooding", "begin": "2017-05-25", "cost_usd": 7.8e8, "deaths": 213},
                    {"name": "Cyclone Roanu & Kelani Floods (May 2016)", "type": "Cyclone & Flood", "begin": "2016-05-15", "cost_usd": 6.5e8, "deaths": 104},
                ],
            },
        },
    }
    write_json("disasters.json", disasters_json)

    # ------------------------------------------------------------------
    # 14. sources.json (Almanac Bibliography)
    # ------------------------------------------------------------------
    sources_out = [
        {
            "id": "gadm_lka_1",
            "title": "GADM v4.1 Administrative Boundaries (Sri Lanka)",
            "publisher": "GADM (University of California, Davis)",
            "homepage": "https://gadm.org/",
            "license": "Free for academic and non-commercial use",
            "description": "Official-aligned polygons for Sri Lanka's 25 Districts (Level 1) and 323 DS Divisions (Level 2), aggregated to the 9 Provinces.",
            "used_for": "Landmask, Province borders, District & DS Division lookup",
            "vintage": "GADM 4.1",
            "files": [manifest[k] for k in ("gadm_lka_0", "gadm_lka_1", "gadm_lka_2") if k in manifest],
        },
        {
            "id": "osm_pbf",
            "title": "OpenStreetMap Sri Lanka Extract",
            "publisher": "OpenStreetMap Contributors via Geofabrik",
            "homepage": "https://download.geofabrik.de/asia/sri-lanka.html",
            "license": "ODbL 1.0",
            "description": "Full Sri Lanka OSM vector extract: Expressways (E01–E04), A-grade highways, Sri Lanka Railways, major rivers (Mahaweli, Kelani, Kalu, Walawe), buildings, landuse, power plants, ports, airports, universities, parks & places of worship.",
            "used_for": "Terrain land-cover signals, rivers, roads, rail, POIs, building-weighted population density & faith lens",
            "vintage": manifest.get("osm_pbf", {}).get("retrieved", "2026"),
            "files": [manifest["osm_pbf"]] if "osm_pbf" in manifest else [],
        },
        {
            "id": "copernicus_dem",
            "title": "Copernicus DEM GLO-90 via Open-Meteo Elevation API",
            "publisher": "European Space Agency / Open-Meteo",
            "homepage": "https://open-meteo.com/en/docs/elevation-api",
            "license": "Copernicus Open Access / CC BY 4.0",
            "description": "90-metre digital elevation model sampled at every Sri Lanka land hex center (4,069 hexes).",
            "used_for": "Elevation, hill-shading, Central Highlands relief classification & landslide slope hazard",
            "vintage": "Copernicus GLO-90",
            "files": [],
        },
        {
            "id": "worldbank_lka",
            "title": "World Bank Open Data Indicators (Sri Lanka)",
            "publisher": "The World Bank Group",
            "homepage": "https://data.worldbank.org/country/sri-lanka",
            "license": "CC BY 4.0",
            "description": "National GDP (current USD), total population, sector GDP & ILO employment shares, unemployment & internet penetration.",
            "used_for": "National top bar, GDP/Gold calibration & workforce baselines",
            "vintage": str(gdp_year),
            "files": [manifest["worldbank_lka"]] if "worldbank_lka" in manifest else [],
        },
        {
            "id": "dcs_est",
            "title": "DCS & CBSL Published Sub-National Baselines (Marked Estimates ≈)",
            "publisher": "Department of Census and Statistics / Central Bank of Sri Lanka",
            "homepage": "https://www.statistics.gov.lk/",
            "license": "Public statistical reference",
            "description": "Published District population baselines (2012 Census + 2024 mid-year estimates) and CBSL Provincial GDP shares used where machine-readable APIs are unavailable. See DATA_GAPS.md.",
            "used_for": "District populations, Provincial GDP shares, poverty & education lenses",
            "vintage": "2012–2024",
            "files": [],
        },
        {
            "id": "ceb_osm",
            "title": "CEB Power Generation & GSMB Mineral Reference",
            "publisher": "Ceylon Electricity Board / GSMB / OpenStreetMap",
            "homepage": "https://ceb.lk/",
            "license": "Public statistical reference + ODbL",
            "description": "Published nameplate capacities (MW) for major Sri Lankan hydro, coal, LNG/thermal, wind & solar stations paired with OSM coordinates, plus signature Ceylon Tea, gem, graphite, spice & mineral sand regions.",
            "used_for": "Resources layer, Power Grid lens & Province Energy summaries",
            "vintage": "2024",
            "files": [],
        },
    ]
    write_json("sources.json", sources_out)
    print("=== Done! All 15 LankaCiv JSON bundles written to ./web/data/ ===")


if __name__ == "__main__":
    main()
