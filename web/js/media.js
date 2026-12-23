// Sri Lankan authentic logos, provincial flags, and 4X-illustrated Wonder & City media registry.
import { esc } from "./format.js";
import { t, tEntity, tPhrase } from "./i18n.js";

export const BRAND_CREST = "assets/brand/lankaciv-crest.svg";
export const NATIONAL_FLAG = "assets/flags/LK.svg";

const FLAG_FILES = {
  LK: "LK.svg",
  WP: "WP.png",
  CP: "CP.png",
  SP: "SP.png",
  NP: "NP.svg",
  EP: "EP.png",
  NW: "NW.svg",
  NC: "NC.png",
  UV: "UV.svg",
  SG: "SG.png",
};

export const WONDER_IDS = new Set([
  "lk-sigiriya", "lk-dalada", "lk-galle-fort", "lk-ruwanwelisaya", "lk-parakrama",
  "lk-victoria-dam", "lk-lotus-tower", "lk-sinharaja", "lk-yala", "lk-wilpattu",
  "lk-horton", "lk-udawalawe", "lk-peradeniya", "lk-colombo-uni", "lk-moratuwa",
]);

const CITY_MEDIA_BY_NAME = {
  colombo: { file: "colombo.webp", caption: "Commercial Capital & Indian Ocean Hub" },
  kandy: { file: "kandy.webp", caption: "Royal Hill Capital & Sacred City" },
  galle: { file: "galle.webp", caption: "Historic Fortified Southern Seaport" },
  jaffna: { file: "jaffna.webp", caption: "Northern Peninsula Cultural Heart" },
  anuradhapura: { file: "anuradhapura.webp", caption: "Ancient Sacred Capital of Rajarata" },
  trincomalee: { file: "trincomalee.webp", caption: "Eastern Deep-Water Natural Harbour" },
  "nuwara eliya": { file: "nuwara-eliya.webp", caption: "Central Highlands Ceylon Tea Country" },
  negombo: { file: "negombo.webp", caption: "Western Coastal Lagoon & Maritime Gateway" },
};

const PROVINCE_HERO_CITY = {
  WP: { file: "colombo.webp", caption: "Western Province · Colombo & Kelani Basin" },
  CP: { file: "kandy.webp", caption: "Central Province · Kandy & Central Highlands" },
  SP: { file: "galle.webp", caption: "Southern Province · Galle Fort & Ruhuna Coast" },
  NP: { file: "jaffna.webp", caption: "Northern Province · Jaffna Peninsula" },
  EP: { file: "trincomalee.webp", caption: "Eastern Province · Trincomalee Bay" },
  NC: { file: "anuradhapura.webp", caption: "North Central Province · Ancient Rajarata" },
  NW: { file: "negombo.webp", caption: "North Western Province · Wayamba Coast & Coconut Triangle" },
  UV: { file: "nuwara-eliya.webp", caption: "Uva Province · Eastern Highlands & Tea Estates" },
  SG: { file: "kandy.webp", caption: "Sabaragamuwa Province · Gem Valleys & Rainforests" },
};

/** Returns an <img> tag for an official unmodified Sri Lankan Province flag (or national flag for 'LK'). */
export function flagImg(abbr, { cls = "lk-flag", alt = "" } = {}) {
  const code = String(abbr || "").toUpperCase();
  const file = FLAG_FILES[code];
  if (!file) return "";
  const label = alt || (code === "LK" ? t("panel.flagOfSriLanka") : t("panel.flagOf", { name: tEntity("state", code, code) }));
  return `<img class="${cls}" src="assets/flags/${file}" alt="${esc(label)}" loading="lazy">`;
}

/** Returns { src, caption } for a Wonder id, or null if none exists. */
export function wonderMedia(id) {
  if (!WONDER_IDS.has(id)) return null;
  return { src: `assets/wonders/${id}.webp` };
}

/** Returns { src, caption } for a City object, falling back to its Province hero art if needed. */
export function cityMedia(city) {
  const key = String(city?.name || "").trim().toLowerCase();
  if (CITY_MEDIA_BY_NAME[key]) {
    const m = CITY_MEDIA_BY_NAME[key];
    return { src: `assets/cities/${m.file}`, caption: m.caption };
  }
  const prov = Array.isArray(city?.states) ? city.states[0] : null;
  if (prov && PROVINCE_HERO_CITY[prov]) {
    const m = PROVINCE_HERO_CITY[prov];
    return { src: `assets/cities/${m.file}`, caption: m.caption };
  }
  return null;
}

/** Returns { src, caption } for a Province abbreviation. */
export function provinceMedia(abbr) {
  const code = String(abbr || "").toUpperCase();
  const m = PROVINCE_HERO_CITY[code];
  return m ? { src: `assets/cities/${m.file}`, caption: m.caption } : null;
}

/** Renders a styled 4X hero banner for City / Province panels. */
export function heroBannerHtml(media, { flag = "", badge = "" } = {}) {
  if (!media?.src) return "";
  return `<div class="lk-hero">
    <img class="lk-hero-img" src="${esc(media.src)}" alt="${esc(tPhrase(media.caption || ""))}" loading="lazy">
    <div class="lk-hero-scrim" aria-hidden="true"></div>
    ${flag ? `<div class="lk-hero-flag">${flag}</div>` : ""}
    ${badge ? `<div class="lk-hero-badge">${esc(badge)}</div>` : ""}
    ${media.caption ? `<div class="lk-hero-cap">${esc(tPhrase(media.caption))}</div>` : ""}
  </div>`;
}
