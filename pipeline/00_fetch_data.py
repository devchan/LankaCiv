"""Step 2: Fetch real open datasets for Sri Lanka into ./raw_data.

Downloads and verifies:
  1. GADM 4.1 Administrative Boundaries for Sri Lanka (LKA levels 0, 1, 2)
  2. OpenStreetMap Sri Lanka extract from Geofabrik (sri-lanka-latest.osm.pbf)
  3. World Bank Open Data API macro indicators for Sri Lanka (LKA)

Writes ./raw_data/manifest.json with SHA-256 checksums, sizes, URLs, and timestamps.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "raw_data"
RAW_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": "LankaCiv/0.1 (open-data educational map)"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, dest: Path, required: bool = True) -> dict | None:
    if dest.exists() and dest.stat().st_size > 0:
        print(f"  [cached] {dest.name} ({dest.stat().st_size / 1e6:.2f} MB)")
        return {
            "file": dest.name,
            "url": url,
            "bytes": dest.stat().st_size,
            "sha256": sha256_file(dest),
            "retrieved": datetime.fromtimestamp(dest.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%d"),
        }

    print(f"  [fetch]  {url} -> {dest.name} ...")
    tmp = dest.with_suffix(dest.suffix + ".part")
    try:
        with requests.get(url, headers=HEADERS, stream=True, timeout=120) as r:
            if r.status_code != 200:
                msg = f"HTTP {r.status_code} for {url}"
                if required:
                    raise RuntimeError(msg)
                print(f"  [skip]   {msg}")
                return None
            with tmp.open("wb") as f:
                for chunk in r.iter_content(chunk_size=1 << 18):
                    if chunk:
                        f.write(chunk)
        if tmp.stat().st_size == 0:
            tmp.unlink(missing_ok=True)
            raise RuntimeError(f"Empty download from {url}")
        tmp.replace(dest)
        size = dest.stat().st_size
        print(f"  [ok]     {dest.name} ({size / 1e6:.2f} MB)")
        return {
            "file": dest.name,
            "url": url,
            "bytes": size,
            "sha256": sha256_file(dest),
            "retrieved": datetime.now(tz=timezone.utc).strftime("%Y-%m-%d"),
        }
    except Exception as exc:
        tmp.unlink(missing_ok=True)
        if required:
            raise
        print(f"  [warn]   Optional download failed ({url}): {exc}")
        return None


def fetch_worldbank_indicators(dest: Path) -> dict:
    indicators = {
        "SP.POP.TOTL": "Total population",
        "NY.GDP.MKTP.CD": "GDP (current US$)",
        "NY.GDP.PCAP.CD": "GDP per capita (current US$)",
        "NV.AGR.TOTL.ZS": "Agriculture, forestry, and fishing, value added (% of GDP)",
        "NV.IND.TOTL.ZS": "Industry (including construction), value added (% of GDP)",
        "NV.SRV.TOTL.ZS": "Services, value added (% of GDP)",
        "SL.UEM.TOTL.ZS": "Unemployment, total (% of total labor force)",
        "SL.AGR.EMPL.ZS": "Employment in agriculture (% of total employment)",
        "SL.IND.EMPL.ZS": "Employment in industry (% of total employment)",
        "SL.SRV.EMPL.ZS": "Employment in services (% of total employment)",
        "EG.ELC.ACCS.ZS": "Access to electricity (% of population)",
        "IT.NET.USER.ZS": "Individuals using the Internet (% of population)",
    }
    url_base = "https://api.worldbank.org/v2/country/LKA/indicator/{code}?format=json&per_page=15"
    out = {"country": "LKA", "retrieved": datetime.now(tz=timezone.utc).strftime("%Y-%m-%d"), "indicators": {}}
    for code, label in indicators.items():
        url = url_base.format(code=code)
        series = {}
        latest_val, latest_yr = None, None
        for attempt in range(3):
            try:
                r = requests.get(url, headers=HEADERS, timeout=20)
                r.raise_for_status()
                payload = r.json()
                if isinstance(payload, list) and len(payload) > 1 and payload[1]:
                    for row in payload[1]:
                        if row.get("value") is not None:
                            yr = str(row["date"])
                            series[yr] = row["value"]
                            if latest_yr is None or int(yr) > int(latest_yr):
                                latest_yr, latest_val = yr, row["value"]
                break
            except Exception as exc:
                if attempt == 2:
                    print(f"  [warn]   World Bank {code} failed: {exc}")
        out["indicators"][code] = {
            "label": label,
            "latest_year": int(latest_yr) if latest_yr else None,
            "latest_value": latest_val,
            "series": series,
        }
    dest.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"  [ok]     {dest.name} ({len(indicators)} World Bank indicators)")
    return {
        "file": dest.name,
        "url": "https://api.worldbank.org/v2/country/LKA/indicator/",
        "bytes": dest.stat().st_size,
        "sha256": sha256_file(dest),
        "retrieved": out["retrieved"],
    }


def main() -> None:
    print("=== Fetching real open datasets for Sri Lanka ===")
    manifest: dict[str, dict] = {}

    # 1. GADM 4.1 Administrative Boundaries
    gadm_base = "https://geodata.ucdavis.edu/gadm/gadm4.1/json"
    for lvl, req in [(0, False), (1, True), (2, True), (3, False)]:
        fname = f"gadm41_LKA_{lvl}.json"
        rec = download(f"{gadm_base}/{fname}", RAW_DIR / fname, required=req)
        if rec:
            # Validate JSON
            data = json.loads((RAW_DIR / fname).read_text(encoding="utf-8"))
            feats = data.get("features", [])
            print(f"    -> verified {fname}: {len(feats)} features")
            manifest[f"gadm_lka_{lvl}"] = rec

    # 2. Geofabrik OpenStreetMap Sri Lanka PBF
    pbf_url = "https://download.geofabrik.de/asia/sri-lanka-latest.osm.pbf"
    rec = download(pbf_url, RAW_DIR / "sri-lanka-latest.osm.pbf", required=True)
    if rec:
        manifest["osm_pbf"] = rec

    # 3. World Bank Open Data API for Sri Lanka
    wb_path = RAW_DIR / "worldbank_lka.json"
    manifest["worldbank_lka"] = fetch_worldbank_indicators(wb_path)

    (RAW_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"=== Done! Manifest written to {RAW_DIR / 'manifest.json'} ===")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
