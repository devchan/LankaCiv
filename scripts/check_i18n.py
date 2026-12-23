#!/usr/bin/env python3
"""Validate EN / SI / TA i18n bundles for key parity, placeholders, and entity ID coverage."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "web" / "data"
I18N_DIR = DATA_DIR / "i18n"
LOCALES = ("en", "si", "ta")
PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z0-9_]+)\}")


def flatten(obj: dict, prefix: str = "") -> dict[str, object]:
    out: dict[str, object] = {}
    for k, v in obj.items():
        path = f"{prefix}.{k}" if prefix else str(k)
        if isinstance(v, dict):
            out.update(flatten(v, path))
        else:
            out[path] = v
    return out


def main() -> int:
    bundles: dict[str, dict] = {}
    flat: dict[str, dict[str, object]] = {}

    for loc in LOCALES:
        p = I18N_DIR / f"{loc}.json"
        if not p.exists():
            print(f"ERROR: missing {p}", file=sys.stderr)
            return 1
        bundles[loc] = json.loads(p.read_text(encoding="utf-8"))
        flat[loc] = flatten(bundles[loc])

    errors: list[str] = []
    en_keys = set(flat["en"].keys())

    for loc in ("si", "ta"):
        loc_keys = set(flat[loc].keys())
        missing = sorted(en_keys - loc_keys)
        extra = sorted(loc_keys - en_keys)
        if missing:
            errors.append(f"[{loc}] missing {len(missing)} keys: {missing[:10]}")
        if extra:
            errors.append(f"[{loc}] extra {len(extra)} keys: {extra[:10]}")

        for k in sorted(en_keys & loc_keys):
            ev = flat["en"][k]
            lv = flat[loc][k]
            if not isinstance(lv, str) or not lv.strip():
                # Allow empty terrainWater.0.rule
                if k.endswith("terrainWater.0.rule") and lv == "":
                    continue
                errors.append(f"[{loc}] empty or non-string value at {k}")
                continue
            if isinstance(ev, str):
                ep = sorted(PLACEHOLDER_RE.findall(ev))
                lp = sorted(PLACEHOLDER_RE.findall(lv))
                if ep != lp:
                    errors.append(f"[{loc}] placeholder mismatch at {k}: expected {ep}, got {lp}")

    # Verify entity coverage against web/data/*.json
    cities = json.loads((DATA_DIR / "cities.json").read_text(encoding="utf-8"))
    states = json.loads((DATA_DIR / "states.json").read_text(encoding="utf-8"))
    world = json.loads((DATA_DIR / "world.json").read_text(encoding="utf-8"))
    wonders = json.loads((DATA_DIR / "wonders.json").read_text(encoding="utf-8"))["wonders"]
    lenses_doc = json.loads((DATA_DIR / "lenses.json").read_text(encoding="utf-8"))
    resources = json.loads((DATA_DIR / "resources.json").read_text(encoding="utf-8"))["types"]
    districts = json.loads((DATA_DIR / "districts.json").read_text(encoding="utf-8"))["catalog"]
    nation = json.loads((DATA_DIR / "nation.json").read_text(encoding="utf-8"))
    sources = json.loads((DATA_DIR / "sources.json").read_text(encoding="utf-8"))

    required_entities = {
        "city": [str(c["id"]) for c in cities],
        "state": [str(s["fips"]) for s in states] + [str(s["abbr"]) for s in states],
        "county": [str(c["geoid"]) for c in world.get("counties", [])],
        "wonder": [str(w["id"]) for w in wonders],
        "lensGroup": [str(g["id"]) for g in lenses_doc.get("groups", [])],
        "lens": [str(l["id"]) for l in lenses_doc.get("lenses", [])],
        "resource": [str(r["id"]) for r in resources],
        "district": [str(d["id"]) for d in districts],
        "yield": [str(y["key"]) for y in nation.get("yields", [])],
        "industry": list(nation.get("industries", {}).keys()),
        "source": [str(s["id"]) for s in sources],
    }

    for loc in LOCALES:
        ents = bundles[loc].get("entities", {})
        for kind, ids in required_entities.items():
            table = ents.get(kind, {})
            for eid in ids:
                if eid not in table:
                    errors.append(f"[{loc}] missing entity {kind}.{eid}")

    # Phrases are keyed by their English text (see tPhrase in web/js/i18n.js): cover what the data files and code show.
    counties = json.loads((DATA_DIR / "counties.json").read_text(encoding="utf-8"))
    required_phrases = {c["full"] for c in cities if c.get("full")}
    required_phrases |= {l["note"] for l in lenses_doc["lenses"] if l.get("note")}
    hidden_fields = {"cbsa", "geoid", "cell"}  # never shown as Explorer columns
    for f in counties["fields"]:
        if f["key"] not in hidden_fields:
            required_phrases |= {f[k] for k in ("label", "unit", "description") if f.get(k)}
    js = "\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "web" / "js").rglob("*.js")))
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    required_phrases |= set(re.findall(r'\btPhrase\("((?:[^"\\]|\\.)+)"', js))
    required_phrases |= set(re.findall(r'\bcaption: "([^"]+)"', (ROOT / "web" / "js" / "media.js").read_text(encoding="utf-8")))
    for phrase in sorted(required_phrases - set(bundles["en"].get("phrases", {}))):
        errors.append(f"missing phrase {phrase!r}")

    # Every UI key the code or the page names must exist.
    used = set(re.findall(r'\b(?:t|tr)\(\s*"([a-zA-Z]+\.[\w.]+)"', js)) | set(re.findall(r'data-i18n[\w-]*="([\w.]+)"', html))
    for key in sorted(used - set(bundles["en"]["ui"])):
        errors.append(f"UI key {key!r} is used but not defined")

    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        return 1

    print(
        f"PASS: EN/SI/TA parity OK ({len(en_keys)} keys each; "
        + ", ".join(f"{k}={len(set(v))}" for k, v in required_entities.items())
        + ")"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
