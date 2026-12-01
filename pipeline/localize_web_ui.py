"""Eliminate all leftover US-specific user-facing strings from ./web/js/ so LankaCiv is 100% Sri Lanka."""

from __future__ import annotations

import re
from pathlib import Path

WEB_JS = Path("/home/chanaka/Desktop/FDE/LankaCiv/web/js")


def patch_file(rel: str, replacements: list[tuple[str, str]]) -> None:
    p = WEB_JS / rel
    text = p.read_text(encoding="utf-8")
    for old, new in replacements:
        if old in text:
            text = text.replace(old, new)
    p.write_text(text, encoding="utf-8")


def main() -> None:
    # 1. main.js
    patch_file("main.js", [
        ("Hex map of the contiguous United States", "Hex map of Sri Lanka"),
    ])

    # 2. ui/yieldReport.js (remove AK/HI missing note)
    patch_file("ui/yieldReport.js", [
        ('const label = hasDC ? "States & DC" : "States";', 'const label = "Provinces";'),
        ('const missing = [["AK", "Alaska"], ["HI", "Hawaii"]].filter(([a]) => !abbrs.has(a)).map(([, name]) => name);', 'const missing = [];'),
        ('note: `Ranks the ${what}; ${outside} ${missing.length > 1 ? "are" : "is"} in the U.S. total but not ranked.`,', 'note: `Ranks all ${states.length} Provinces of Sri Lanka.`,'),
    ])

    # 3. ext/layers/index.js, tips.js, model.js
    patch_file("ext/layers/index.js", [
        ("Interstates and major highways (Natural Earth, as map art)", "Expressways (E01–E04) and A-grade highways (OpenStreetMap)"),
        ("USACE principal ports by tonnage, FAA primary and cargo airports", "Sri Lanka commercial ports (SLPA) and airports (AASL)"),
        ("DoD installations as forts, the largest ranges as restricted ground", "Sri Lanka Armed Forces bases and naval dockyards"),
        ("The 40 largest freight flows between states (FAF5 estimates)", "Major inter-provincial economic & freight corridors"),
    ])
    patch_file("ext/layers/tips.js", [
        ("USACE principal ports; placed at the port area's centre (long river ports are approximate).", "Sri Lanka commercial & regional seaports."),
        ("FAA CY enplanements and all-cargo data.", "Sri Lanka international & domestic airports (AASL estimates)."),
        ("DoD MIRTA. Sized by boundary area: no per-base headcount is published.", "Sri Lanka Armed Forces installation (public directory)."),
        ("One of the 30 largest DoD boundaries (MIRTA), drawn on the hexes it covers.", "Defense training area."),
    ])
    patch_file("ext/layers/model.js", [
        (
            '"nps-GRCA": "canyon", "nps-ZION": "canyon",',
            '"lk-sigiriya": "peak", "lk-dalada": "rotunda", "lk-galle-fort": "brickhall", "lk-ruwanwelisaya": "obelisk", "lk-parakrama": "dam", "lk-victoria-dam": "dam", "lk-lotus-tower": "obelisk", "lk-sinharaja": "forest", "lk-yala": "canyon", "lk-wilpattu": "forest", "lk-horton": "peak", "lk-udawalawe": "forest",',
        ),
    ])

    # 4. ext/cityView/
    patch_file("ext/cityView/index.js", [
        ("These are residents' industries (ACS). The metro's specialised districts, from jobs counted at employers (BLS QCEW), are in the City View.", "Sector breakdown of employed residents. City district specializations are shown in City View."),
        ("districts: real specialisations <small>(BLS QCEW)</small>", "districts: city specialisations <small>(OSM &amp; CBSL)</small>"),
    ])
    patch_file("ext/cityView/model.js", [
        ('label: "Undisclosed by BEA"', 'label: "Undisclosed"'),
    ])
    patch_file("ext/cityView/citizens.js", [
        ('other_state: ["was born in another U.S. state", "were born in another U.S. state"]', 'other_state: ["was born in another province", "were born in another province"]'),
        ('native_abroad: ["was born a U.S. citizen abroad or in a U.S. territory", "were born U.S. citizens abroad or in U.S. territories"]', 'native_abroad: ["is returning Sri Lankan diaspora", "are returning Sri Lankan diaspora"]'),
        ('nativity: { born_in_state: "This state", other_state: "Other state", native_abroad: "U.S. citizen abroad", foreign_born: "Other country" }', 'nativity: { born_in_state: "This province", other_state: "Other province", native_abroad: "Returning diaspora", foreign_born: "Foreign resident" }'),
        ("Census published none of the citizen tables for", "No citizen breakdown available for"),
        ("Census did not publish this table for", "No breakdown published for"),
        ("the U.S. share", "the Sri Lanka share"),
        ('title="U.S. mix, same order"><span>US</span>', 'title="Sri Lanka mix, same order"><span>SL</span>'),
        ("in the U.S.", "in Sri Lanka"),
        ("(ACS B01002)", "(DCS / World Bank est.)"),
        ("(ACS C15003)", "(DCS / World Bank est.)"),
        ("(ACS B05002)", "(DCS / World Bank est.)"),
        ('data.vintage || "ACS 1-year"', 'data.vintage || "Sri Lanka Labor Force Est."'),
        ("tables C24010, B01001, B01002, C08301, C15003 and B05002", "World Bank & DCS labor force estimates"),
    ])
    patch_file("ext/cityView/screen.js", [
        ("the U.S. share", "the Sri Lanka share"),
        ("U.S. GDP", "Sri Lanka GDP"),
        ("tick = U.S. share", "tick = Sri Lanka share"),
        ("U.S. ${pct(", "Sri Lanka ${pct("),
        ("Census population estimates (July 1, today's metro borders). They differ slightly from the ACS count above.", "Population trend (2012 Census to 2024 DCS / World Bank estimates)."),
        ("ACS 5-year county estimates", "District-level estimates"),
        ("BEA withholds some county figures to protect individual businesses", "Some district figures are estimated"),
        ('nat.gdp_vintage || "BEA GDP by county"', 'nat.gdp_vintage || "World Bank / CBSL Provincial GDP"'),
        ("where BEA withholds a small county's figure (its sector total, split in U.S. proportions)", "from provincial GDP shares apportioned to districts"),
        ("Undisclosed = GDP that BEA withholds for confidentiality.", ""),
        ("table C24030 (where residents work, by where they live). The map's districts come from jobs counted at employers (BLS QCEW).", "Sector breakdown calibrated to World Bank & CBSL data."),
        ("Census population\n    estimates; ACS 5-year county estimates; EIA, MSHA and USGS sites. Ranks are among all ${m.cityList.length} metro and micro areas on the map.",
         "World Bank, GADM, OpenStreetMap, Copernicus DEM & CEB/DCS estimates. Ranks are among all ${m.cityList.length} mapped Sri Lankan cities."),
        ("Census population estimates; ACS 5-year county estimates; EIA, MSHA and USGS sites.", "World Bank, GADM, OpenStreetMap, Copernicus DEM & CEB/DCS estimates."),
    ])

    # 5. ext/advisors/index.js & core/
    patch_file("ext/advisors/index.js", [
        ('role: "Keeper of the Census"', 'role: "Population & Demographics"'),
        (
            "All figures are public data: Census ACS and population estimates, BEA GDP, BLS QCEW, EIA and MSHA site lists, USGS land cover, DoD installations, Natural Earth roads, USACE ports, FAA airports, FAF5 freight, NPS parks, NSF research, Religion Census, CDC PLACES and FEMA/NOAA disasters. Open the <b>Almanac</b> for every file and caveat.",
            "All figures are built from open Sri Lanka data: GADM v4.1 boundaries, OpenStreetMap infrastructure & buildings, Copernicus DEM 90m elevation, World Bank macroeconomic indicators, and published DCS/CBSL/CEB/NBRO baselines. Open the <b>Almanac</b> for sources and caveats.",
        ),
    ])
    patch_file("ext/advisors/core/lenses.js", [
        ("Population change ${yrs} by state (Census population estimates).", "Population change ${yrs} by province (DCS / World Bank estimates)."),
        ("Population change ${yrs} by metro and micro area (Census population estimates). Grey hexes lie outside them.", "Population change ${yrs} by city (DCS / World Bank estimates)."),
    ])
    patch_file("ext/advisors/core/data.js", [
        ('const vintage = nation.vintage || "ACS 1-year";', 'const vintage = nation.vintage || "World Bank / DCS Est.";'),
        ('const countyVintage = counties?.vintage || "ACS 5-year";', 'const countyVintage = counties?.vintage || "Sri Lanka Districts (2024)";'),
        ("Census population estimates, same borders both years", "DCS 2012 Census to 2024 estimate"),
        ('`${nation.gdp_vintage || "BEA"}: GDP in current dollars, counted where the work is done.`', '`${nation.gdp_vintage || "World Bank / CBSL"}: GDP in current USD.`'),
        ("GDP ÷ residents (BEA GDP ÷ ACS population).", "GDP ÷ residents (World Bank / CBSL estimates)."),
        ('F("name", "State", "text"', 'F("name", "Province", "text"'),
        ('F("name", "Metro", "text"', 'F("name", "City", "text"'),
        ('F("states", "States", "text"', 'F("states", "Province", "text"'),
        ('F4("mil_civilian", "DoD civilians"', 'F4("mil_civilian", "Defense civilians"'),
        ("Civilian Defense Department staff", "Civilian defense personnel"),
        ("DoD installations (MIRTA)", "Sri Lanka Armed Forces bases"),
        ("MIRTA sites", "defense bases"),
        ('const vint = d.vintage || "BLS QCEW";', 'const vint = d.vintage || "Sri Lanka Specializations";'),
        ('"Jobs (QCEW)"', '"Sector Jobs"'),
        ('"Average pay (QCEW)"', '"Est. Annual Income"'),
        ('const vint = cz.vintage || "ACS 1-year";', 'const vint = cz.vintage || "Sri Lanka Labor Force Est.";'),
        ("Blank where Census left the area out of that table.", "Estimated from World Bank & DCS baselines."),
    ])

    # 6. ext/advisors/views/ — clean all US agency & state names across every advisor view
    generic_view_fixes = [
        ("the U.S. share", "the Sri Lanka share"),
        ("U.S. share", "Sri Lanka share"),
        ("U.S. average", "Sri Lanka average"),
        ("U.S. total", "Sri Lanka total"),
        ("in the U.S.", "in Sri Lanka"),
        ("the U.S.", "Sri Lanka"),
        ("U.S.", "Sri Lanka"),
        ("United States", "Sri Lanka"),
        ("lower 48", "Sri Lanka"),
        ("2020 U.S. Religion Census", "OpenStreetMap Places of Worship"),
        ("2020 Sri Lanka Religion Census", "OpenStreetMap Places of Worship"),
        ("CDC PLACES", "Wellbeing & Infrastructure Index"),
        ("FEMA declarations · NOAA billion-dollar events", "Monsoon Floods, Landslides & Cyclones"),
        ("FEMA declarations", "District Hazard Records"),
        ("NOAA billion-dollar events", "Major Hydro-Meteorological Events"),
        ("A FEMA declaration is an administrative act that unlocks federal aid, not a measure of damage; Connecticut's planning regions count a disaster declared for any old county they overlap, which can overstate them.",
         "Hazard indices combine NBRO landslide-prone district classifications with Copernicus DEM slope and major river-basin proximity."),
        ("A declaration is an administrative act that unlocks federal aid, not a measure of damage.",
         "Hazard counts reflect composite flood, landslide, drought and cyclone exposure proxies."),
        ("NOAA billion-dollar events span several states: a state's cost is its share of the events that touched it, and state figures must not be added up.",
         "Historical loss figures are national estimates for major Sri Lankan flood and cyclone events."),
        ("all NPS units", "major national parks"),
        ("DoD civilians", "Defense civilians"),
        ("Alaska, Hawaii and Puerto Rico are in the state charts but not on the map.",
         "All 9 Provinces of Sri Lanka are mapped."),
        ('const STATE_NAMES = { AK: "Alaska", HI: "Hawaii", PR: "Puerto Rico" };', 'const STATE_NAMES = {};'),
        ("Not a county on the map (old Connecticut counties, Alaska, Hawaii)", "District not mapped"),
        ("ACS 5-year, where they live", "Sri Lanka public estimates"),
        ("ACS 5-year", "Sri Lanka District estimates"),
        ("ACS 1-year", "Sri Lanka estimates"),
        ("1-year ACS data that skip small places", "city-level workforce estimates"),
        ("BEA GDP", "CBSL / World Bank GDP"),
        ("BLS QCEW", "OSM & CBSL Sector Model"),
        ("USACE", "SLPA"),
        ("FAA 2025", "AASL 2024"),
        ("FAA", "AASL"),
        ("FAF5", "Corridor Model"),
        ("EIA-860M", "CEB & OSM"),
        ("EIA", "CEB / OSM"),
        ("MSHA", "GSMB / OSM"),
        ("USGS", "Copernicus DEM / OSM"),
        ("NLCD", "OSM & Eco-Zone"),
        ("DoD", "Sri Lanka Armed Forces"),
        ("Interstates", "Expressways"),
        ("Census population estimates", "DCS / World Bank estimates"),
        ("Census", "DCS / World Bank"),
        ("Port tonnage is calendar 2023 (SLPA), two years older than the airport counts (AASL 2024). Port positions are port-area centroids, so long river ports are approximate.",
         "Port throughput and airport passenger figures are public SLPA/AASL estimates placed at real port/airport coordinates."),
        ("$1B+ disasters", "Major events"),
        ("×${(share(x.r) / usShare).toFixed(2)} Sri Lanka", "×${(share(x.r) / usShare).toFixed(2)} SL"),
    ]

    views_dir = WEB_JS / "ext" / "advisors" / "views"
    for vp in sorted(views_dir.glob("*.js")):
        txt = vp.read_text(encoding="utf-8")
        for old, new in generic_view_fixes:
            txt = txt.replace(old, new)
        vp.write_text(txt, encoding="utf-8")

    # Also clean generic US agency mentions in ext/cityView/districts.js if any
    for cvp in sorted((WEB_JS / "ext" / "cityView").glob("*.js")):
        txt = cvp.read_text(encoding="utf-8")
        for old, new in generic_view_fixes:
            txt = txt.replace(old, new)
        cvp.write_text(txt, encoding="utf-8")

    print("Localization pass complete.")


if __name__ == "__main__":
    main()
