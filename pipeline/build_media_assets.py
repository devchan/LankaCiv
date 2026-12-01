"""Process generated 4X illustrations and fetch Wikimedia Commons Sri Lanka media into optimized WebP/PNG assets."""

from __future__ import annotations

import glob
import io
import json
import time
from pathlib import Path

import requests
from PIL import Image, ImageEnhance, ImageOps

BRAIN_DIR = Path("/home/chanaka/.gemini/antigravity-cli/brain/19c55941-044b-45a3-96fb-ae02480f3280")
ASSETS = Path("/home/chanaka/Desktop/FDE/LankaCiv/web/assets")
WONDERS_DIR = ASSETS / "wonders"
CITIES_DIR = ASSETS / "cities"
BRAND_DIR = ASSETS / "brand"

HEADERS = {"User-Agent": "LankaCiv/1.0 (https://github.com/chanakadesilva; educational open-data map)"}

# Generated 4X illustrations in BRAIN_DIR: prefix -> (target_dir, filename_without_ext, fmt, size)
GENERATED_MAP = {
    "og_lankaciv": (BRAND_DIR, "og-lankaciv", "PNG", (1200, 630)),
    "lk_sigiriya": (WONDERS_DIR, "lk-sigiriya", "WEBP", (800, 450)),
    "lk_dalada": (WONDERS_DIR, "lk-dalada", "WEBP", (800, 450)),
    "lk_galle_fort": (WONDERS_DIR, "lk-galle-fort", "WEBP", (800, 450)),
    "lk_sinharaja": (WONDERS_DIR, "lk-sinharaja", "WEBP", (800, 450)),
    "lk_yala": (WONDERS_DIR, "lk-yala", "WEBP", (800, 450)),
    "lk_wilpattu": (WONDERS_DIR, "lk-wilpattu", "WEBP", (800, 450)),
    "lk_horton": (WONDERS_DIR, "lk-horton", "WEBP", (800, 450)),
    "lk_udawalawe": (WONDERS_DIR, "lk-udawalawe", "WEBP", (800, 450)),
    "colombo": (CITIES_DIR, "colombo", "WEBP", (800, 450)),
    "kandy": (CITIES_DIR, "kandy", "WEBP", (800, 450)),
    "galle": (CITIES_DIR, "galle", "WEBP", (800, 450)),
    "jaffna": (CITIES_DIR, "jaffna", "WEBP", (800, 450)),
}

# Remaining wonders & cities fetched from Wikipedia / Wikimedia Commons (CC-BY-SA / Public Domain)
WIKI_FALLBACK = {
    (WONDERS_DIR, "lk-ruwanwelisaya"): "Ruwanwelisaya",
    (WONDERS_DIR, "lk-parakrama"): "Parakrama_Samudra",
    (WONDERS_DIR, "lk-victoria-dam"): "Victoria_Dam,_Sri_Lanka",
    (WONDERS_DIR, "lk-lotus-tower"): "Lotus_Tower",
    (WONDERS_DIR, "lk-peradeniya"): "University_of_Peradeniya",
    (WONDERS_DIR, "lk-colombo-uni"): "University_of_Colombo",
    (WONDERS_DIR, "lk-moratuwa"): "University_of_Moratuwa",
    (CITIES_DIR, "anuradhapura"): "Anuradhapura",
    (CITIES_DIR, "trincomalee"): "Trincomalee",
    (CITIES_DIR, "nuwara-eliya"): "Nuwara_Eliya",
    (CITIES_DIR, "negombo"): "Negombo",
}


def save_fitted(img: Image.Image, out_path: Path, fmt: str, size: tuple[int, int], warm_grade: bool = False) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im = ImageOps.fit(img.convert("RGB"), size, method=Image.Resampling.LANCZOS)
    if warm_grade:
        im = ImageEnhance.Color(im).enhance(1.12)
        im = ImageEnhance.Contrast(im).enhance(1.06)
    if fmt == "PNG":
        im.save(out_path, format="PNG", optimize=True)
    else:
        im.save(out_path, format="WEBP", quality=82, method=6)


def fetch_wiki_image(title: str) -> tuple[Image.Image | None, str | None]:
    url = "https://en.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "titles": title,
        "prop": "pageimages",
        "pithumbsize": 1000,
        "format": "json",
        "redirects": 1,
    }
    r = requests.get(url, params=params, headers=HEADERS, timeout=20)
    r.raise_for_status()
    pages = r.json().get("query", {}).get("pages", {})
    for page in pages.values():
        src = page.get("thumbnail", {}).get("source")
        if src:
            ir = requests.get(src, headers=HEADERS, timeout=30)
            ir.raise_for_status()
            return Image.open(io.BytesIO(ir.content)), src
    return None, None


def main() -> None:
    WONDERS_DIR.mkdir(parents=True, exist_ok=True)
    CITIES_DIR.mkdir(parents=True, exist_ok=True)
    BRAND_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Process generated 4X illustrations
    gen_count = 0
    for prefix, (target_dir, stem, fmt, size) in GENERATED_MAP.items():
        matches = sorted(glob.glob(str(BRAIN_DIR / f"{prefix}_*.jpg")))
        if not matches:
            print(f"[MISS] No generated image for {prefix}")
            continue
        ext = "png" if fmt == "PNG" else "webp"
        out_path = target_dir / f"{stem}.{ext}"
        with Image.open(matches[-1]) as img:
            save_fitted(img, out_path, fmt, size, warm_grade=False)
        gen_count += 1
        print(f"[GEN ] {out_path.relative_to(ASSETS)} ({out_path.stat().st_size // 1024} KB)")

    # 2. Fetch Wikimedia Commons photography for remaining wonders & cities
    wiki_credits = []
    for (target_dir, stem), wiki_title in WIKI_FALLBACK.items():
        out_path = target_dir / f"{stem}.webp"
        if out_path.exists() and out_path.stat().st_size > 5000:
            print(f"[SKIP] {out_path.relative_to(ASSETS)} already exists")
            continue
        try:
            img, src_url = fetch_wiki_image(wiki_title)
            if img is None:
                print(f"[WARN] No Wikipedia image found for {wiki_title}")
                continue
            save_fitted(img, out_path, "WEBP", (800, 450), warm_grade=True)
            wiki_credits.append({"id": stem, "title": wiki_title, "url": src_url})
            print(f"[WIKI] {out_path.relative_to(ASSETS)} ({out_path.stat().st_size // 1024} KB) <- {wiki_title}")
            time.sleep(0.35)
        except Exception as exc:
            print(f"[ERR ] {wiki_title}: {exc}")

    print(f"\nDone: {gen_count} generated 4X illustrations + {len(wiki_credits)} Wikimedia Commons Sri Lanka images.")


if __name__ == "__main__":
    main()
