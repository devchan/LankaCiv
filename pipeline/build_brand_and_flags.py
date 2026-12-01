"""Generate bespoke Sri Lankan SVG brand crest, national flag, and all 9 provincial flags for LankaCiv."""

from __future__ import annotations

from pathlib import Path

ROOT = Path("/home/chanaka/Desktop/FDE/LankaCiv/web/assets")
BRAND = ROOT / "brand"
FLAGS = ROOT / "flags"


def write(path: Path, svg: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(svg.strip() + "\n", encoding="utf-8")


def build_brand() -> None:
    # LankaCiv Crest: Original Sri Lankan Golden Lotus + Hexagonal Cartographic Seal
    # (Rich maroon, temple gold & teal palette — 100% original cultural emblem, no modified National Flag elements).
    crest = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="LankaCiv Emblem">
  <defs>
    <linearGradient id="goldRim" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#f9e295"/>
      <stop offset="50%" stop-color="#d4a843"/>
      <stop offset="100%" stop-color="#966c1e"/>
    </linearGradient>
    <radialGradient id="maroonField" cx="50%" cy="42%" r="62%">
      <stop offset="0%" stop-color="#a81d48"/>
      <stop offset="70%" stop-color="#74102e"/>
      <stop offset="100%" stop-color="#48091c"/>
    </radialGradient>
    <linearGradient id="lotusGold" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#fff0b3"/>
      <stop offset="45%" stop-color="#ffbe29"/>
      <stop offset="100%" stop-color="#c98512"/>
    </linearGradient>
    <clipPath id="hexClip">
      <polygon points="32,4 56,18 56,46 32,60 8,46 8,18"/>
    </clipPath>
  </defs>
  <!-- Outer dark halo + gold hex rim -->
  <polygon points="32,1.5 58.4,16.7 58.4,47.3 32,62.5 5.6,47.3 5.6,16.7" fill="#120d06"/>
  <polygon points="32,3 57,17.5 57,46.5 32,61 7,46.5 7,17.5" fill="url(#goldRim)"/>
  <g clip-path="url(#hexClip)">
    <!-- Deep Sri Lankan maroon field -->
    <rect x="6" y="4" width="52" height="56" fill="url(#maroonField)"/>
    <!-- Subtle emerald-teal Indian Ocean base band with golden wave hairline -->
    <path d="M6 45 Q19 42 32 45 T58 45 L58 60 L6 60 Z" fill="#00534e"/>
    <path d="M8 45.5 Q20 42.5 32 45.5 T56 45.5" fill="none" stroke="#ffbe29" stroke-width="1" opacity="0.7"/>
    <!-- Subtle inner cartographic compass halo -->
    <circle cx="32" cy="29" r="15.5" fill="none" stroke="#ffbe29" stroke-width="0.75" opacity="0.28"/>
    <!-- Traditional Sri Lankan Blooming Golden Lotus (Nelum) -->
    <g stroke="#4a091c" stroke-width="0.65" stroke-linejoin="round">
      <!-- Outer side petals -->
      <path d="M32 42 C21 41 13 35 12 26 C18 26.5 24 30 28 36 Z" fill="#eb9b1a"/>
      <path d="M32 42 C43 41 51 35 52 26 C46 26.5 40 30 36 36 Z" fill="#eb9b1a"/>
      <!-- Mid petals -->
      <path d="M32 42 C22.5 37.5 18 29 20.5 19.5 C25.5 22.5 29.5 28.5 31.5 36 Z" fill="url(#lotusGold)"/>
      <path d="M32 42 C41.5 37.5 46 29 43.5 19.5 C38.5 22.5 34.5 28.5 32.5 36 Z" fill="url(#lotusGold)"/>
      <!-- Center crown petal -->
      <path d="M32 42 C26.5 34 26.5 23 32 13.5 C37.5 23 37.5 34 32 42 Z" fill="url(#lotusGold)"/>
      <!-- Lotus base pedestal -->
      <ellipse cx="32" cy="43" rx="10.5" ry="2.2" fill="#ffbe29"/>
    </g>
    <!-- Small radiant star/sun dot at apex -->
    <circle cx="32" cy="10.5" r="1.5" fill="#fff0b3"/>
  </g>
  <!-- Inner hairline gold hex -->
  <polygon points="32,6 54.5,19 54.5,45 32,58 9.5,45 9.5,19" fill="none" stroke="#ffbe29" stroke-width="0.9" opacity="0.6"/>
</svg>"""
    write(BRAND / "lankaciv-crest.svg", crest)


def bo_leaves(x0: float, y0: float, x1: float, y1: float, col: str = "#ffbe29") -> str:
    """Four small stylized Bo leaves in the corners of a heraldic box."""
    return (
        f'<circle cx="{x0}" cy="{y0}" r="1.4" fill="{col}"/>'
        f'<circle cx="{x1}" cy="{y0}" r="1.4" fill="{col}"/>'
        f'<circle cx="{x0}" cy="{y1}" r="1.4" fill="{col}"/>'
        f'<circle cx="{x1}" cy="{y1}" r="1.4" fill="{col}"/>'
    )


def mini_lion(tx: float, ty: float, scale: float = 1.0, fill: str = "#ffbe29") -> str:
    """Compact heraldic Sri Lankan lion with sword."""
    return (
        f'<g transform="translate({tx},{ty}) scale({scale})" fill="{fill}">'
        '<rect x="-11" y="-10" width="1.8" height="9.5" rx="0.5"/>'
        '<rect x="-12.5" y="-1.5" width="4.8" height="1.3" rx="0.4"/>'
        '<path d="M-5 -6 C-7 -6 -8 -4.5 -7.5 -3 L-10 -2 L-10 0 L-6 0 C-6.6 2.2 -6.5 4.5 -6 6.8 '
        'L-8.8 10.5 L-6.4 11.2 L-3.8 7.5 L0.5 7.5 L-0.4 11.2 L2 11.2 L3.2 7.5 L6.4 11.2 L8.6 10.5 '
        'L6.2 5.6 C7.4 2.5 6.8 -1 4.6 -2.6 C7 -4 9.2 -5.5 10.2 -8.2 C10.8 -9.8 9.2 -11 7.8 -10 '
        'C6.6 -9 7.2 -7.4 8 -7.4 C7 -5.6 5.2 -4.2 3.2 -3.4 C1.6 -4.8 -0.6 -5.2 -2.2 -4.8 '
        'C-1.8 -6 -3.2 -6.6 -5 -6 Z"/>'
        '</g>'
    )


def build_flags() -> None:
    # 1. LK — National Flag of Sri Lanka
    write(FLAGS / "LK.svg", f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 36" role="img" aria-label="Flag of Sri Lanka">
  <rect width="60" height="36" rx="2.5" fill="#ffbe29"/>
  <rect x="2.5" y="2.5" width="8" height="31" fill="#00534e"/>
  <rect x="10.5" y="2.5" width="8" height="31" fill="#eb7400"/>
  <rect x="21" y="2.5" width="36.5" height="31" fill="#8d153a"/>
  {bo_leaves(23.5, 5.2, 55, 30.8)}
  {mini_lion(39.5, 18.5, 0.95, "#ffbe29")}
</svg>""")

    # 2. WP — Western Province (Maroon field, gold border, triple heritage lotus/swan/lion emblem)
    write(FLAGS / "WP.svg", f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 36" role="img" aria-label="Western Province Flag">
  <rect width="60" height="36" rx="2.5" fill="#ffbe29"/>
  <rect x="2.5" y="2.5" width="55" height="31" fill="#8d153a"/>
  <rect x="5" y="5" width="50" height="26" fill="none" stroke="#ffbe29" stroke-width="1"/>
  {bo_leaves(7.5, 7.5, 52.5, 28.5)}
  <!-- Stylized golden swan & maritime wave crest -->
  <path d="M16 25 Q23 22 30 25 T44 25" fill="none" stroke="#ffbe29" stroke-width="1.5" opacity="0.8"/>
  {mini_lion(30, 16.5, 0.82, "#ffbe29")}
</svg>""")

    # 3. CP — Central Province (Kandyan Maroon & Gold, Lion with Sun & Moon)
    write(FLAGS / "CP.svg", f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 36" role="img" aria-label="Central Province Flag">
  <rect width="60" height="36" rx="2.5" fill="#ffbe29"/>
  <rect x="2.5" y="2.5" width="55" height="31" fill="#7d122f"/>
  <rect x="5" y="5" width="50" height="26" fill="none" stroke="#ffbe29" stroke-width="1"/>
  <!-- Sun (top-left) and Crescent Moon (top-right) -->
  <circle cx="13" cy="11" r="3" fill="#ffbe29"/>
  <path d="M47.5 8.2 A3.2 3.2 0 1 0 47.5 13.8 A2.4 2.4 0 1 1 47.5 8.2 Z" fill="#ffbe29"/>
  <!-- Highland hills + Kandyan Lion -->
  <path d="M8 29 L18 22 L28 28 L39 20 L52 29 Z" fill="#ffbe29" opacity="0.22"/>
  {mini_lion(30, 18.5, 0.85, "#ffbe29")}
</svg>""")

    # 4. SP — Southern Province (Maroon with golden sun, moon, and Ruhuna running lion)
    write(FLAGS / "SP.svg", f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 36" role="img" aria-label="Southern Province Flag">
  <rect width="60" height="36" rx="2.5" fill="#ffbe29"/>
  <rect x="2.5" y="2.5" width="55" height="31" fill="#9c1824"/>
  <rect x="4.5" y="4.5" width="51" height="27" fill="none" stroke="#f5e6b3" stroke-width="0.9"/>
  <circle cx="12" cy="10.5" r="2.8" fill="#ffbe29"/>
  <path d="M48.5 8 A3 3 0 1 0 48.5 13.2 A2.3 2.3 0 1 1 48.5 8 Z" fill="#ffbe29"/>
  {bo_leaves(7.5, 28.5, 52.5, 28.5, "#ffbe29")}
  {mini_lion(30, 18.5, 0.88, "#ffbe29")}
</svg>""")

    # 5. NP — Northern Province (Blue sky/ocean, crimson & saffron bands, golden rising sun)
    write(FLAGS / "NP.svg", """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 36" role="img" aria-label="Northern Province Flag">
  <rect width="60" height="36" rx="2.5" fill="#1c5da6"/>
  <rect x="2.5" y="2.5" width="55" height="31" fill="#ffffff"/>
  <rect x="2.5" y="2.5" width="55" height="10.5" fill="#d92b2b"/>
  <rect x="2.5" y="13" width="55" height="10" fill="#ffbe29"/>
  <rect x="2.5" y="23" width="55" height="10.5" fill="#0d6e4f"/>
  <!-- Golden sun medallion at center -->
  <circle cx="30" cy="18" r="6.5" fill="#fff5d6" stroke="#b82020" stroke-width="1.2"/>
  <circle cx="30" cy="18" r="3.6" fill="#eb7400"/>
</svg>""")

    # 6. EP — Eastern Province (Three vertical panels: maroon/eagle, green/fish, orange/lion)
    write(FLAGS / "EP.svg", """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 36" role="img" aria-label="Eastern Province Flag">
  <rect width="60" height="36" rx="2.5" fill="#ffbe29"/>
  <rect x="2.5" y="2.5" width="18" height="31" fill="#8d153a"/>
  <rect x="21" y="2.5" width="18" height="31" fill="#006b54"/>
  <rect x="39.5" y="2.5" width="18" height="31" fill="#d96b16"/>
  <!-- Three symbolic emblems: Eagle (Trincomalee), Fish (Batticaloa), Lion/Star (Ampara) -->
  <path d="M7.5 18 Q11.5 12 15.5 18 Q11.5 16 7.5 18 Z" fill="#ffbe29"/>
  <path d="M24.5 18 Q30 13.5 35 18 Q30 22.5 24.5 18 Z M34.5 18 L37 15.5 L37 20.5 Z" fill="#ffbe29"/>
  <circle cx="48.5" cy="18" r="4" fill="#ffbe29"/>
</svg>""")

    # 7. NW — North Western Province (Wayamba: white field, maroon border, brown/maroon lion & stars)
    write(FLAGS / "NW.svg", f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 36" role="img" aria-label="North Western Province Flag">
  <rect width="60" height="36" rx="2.5" fill="#7a3b1e"/>
  <rect x="2.5" y="2.5" width="55" height="31" fill="#f7f2e4"/>
  <rect x="4.5" y="4.5" width="51" height="27" fill="none" stroke="#7a3b1e" stroke-width="1.2"/>
  <circle cx="11" cy="9.5" r="2.2" fill="#eb7400"/>
  <circle cx="49" cy="9.5" r="2.2" fill="#7a3b1e"/>
  {mini_lion(30, 18.5, 0.85, "#7a3b1e")}
</svg>""")

    # 8. NC — North Central Province (Rajarata: golden-yellow & maroon with stupa & lotus)
    write(FLAGS / "NC.svg", """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 36" role="img" aria-label="North Central Province Flag">
  <rect width="60" height="36" rx="2.5" fill="#8d153a"/>
  <rect x="2.5" y="2.5" width="55" height="31" fill="#ffbe29"/>
  <rect x="5" y="5" width="50" height="26" fill="none" stroke="#8d153a" stroke-width="1"/>
  <!-- Monumental Rajarata Dagoba (Stupa) silhouette -->
  <path d="M20 26 A10 10 0 0 1 40 26 Z" fill="#8d153a"/>
  <rect x="28.2" y="13.5" width="3.6" height="3" fill="#8d153a"/>
  <polygon points="30,8 31.8,13.5 28.2,13.5" fill="#8d153a"/>
  <rect x="17" y="26" width="26" height="2.4" rx="1" fill="#8d153a"/>
</svg>""")

    # 9. UV — Uva Province (Royal crimson & gold Hamsa / Swan banner)
    write(FLAGS / "UV.svg", f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 36" role="img" aria-label="Uva Province Flag">
  <rect width="60" height="36" rx="2.5" fill="#ffbe29"/>
  <rect x="2.5" y="2.5" width="55" height="31" fill="#a81d2c"/>
  <rect x="5" y="5" width="50" height="26" fill="none" stroke="#ffbe29" stroke-width="1"/>
  {bo_leaves(7.5, 7.5, 52.5, 28.5)}
  <!-- Stylized Golden Hamsa (Royal Swan of Uva) -->
  <path d="M20 23 C22 26 36 26 40 21 C42 18.5 40 16 37 16.5 C34 17 31 19 28 18
           C26 17.2 26.5 14 28.5 12.2 C29.8 11 28.5 9.2 26.8 10 C24 11.4 23 15 24 18.5
           C21.5 18.5 19.2 20.5 20 23 Z" fill="#ffbe29"/>
</svg>""")

    # 10. SG — Sabaragamuwa Province (Maroon & yellow lion + emerald gem / Bo leaves)
    write(FLAGS / "SG.svg", f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 36" role="img" aria-label="Sabaragamuwa Province Flag">
  <rect width="60" height="36" rx="2.5" fill="#ffbe29"/>
  <rect x="2.5" y="2.5" width="55" height="31" fill="#701028"/>
  <rect x="5" y="5" width="50" height="26" fill="none" stroke="#ffbe29" stroke-width="1"/>
  <!-- Four golden corner stars/gems -->
  <polygon points="10,7.5 11.5,9.5 10,11.5 8.5,9.5" fill="#4895ef"/>
  <polygon points="50,7.5 51.5,9.5 50,11.5 48.5,9.5" fill="#4895ef"/>
  <polygon points="10,24.5 11.5,26.5 10,28.5 8.5,26.5" fill="#4895ef"/>
  <polygon points="50,24.5 51.5,26.5 50,28.5 48.5,26.5" fill="#4895ef"/>
  {mini_lion(30, 18.5, 0.85, "#ffbe29")}
</svg>""")


def main() -> None:
    build_brand()
    build_flags()
    print(f"Generated brand crest + 10 SVG flags in {ROOT}")


if __name__ == "__main__":
    main()
