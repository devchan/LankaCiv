// Lightweight static-site localization engine for LankaCiv (en / si / ta).
// Loads external JSON bundles from data/i18n/{en,si,ta}.json so web/data/*.json schemas stay untouched.

export const LOCALES = [
  { code: "en", label: "EN", native: "English" },
  { code: "si", label: "සිං", native: "සිංහල" },
  { code: "ta", label: "தமி", native: "தமிழ்" },
];

const VALID_LOCALES = new Set(LOCALES.map((l) => l.code));
const LANG_KEY = "lankaciv.lang";

const bundles = Object.create(null);
const listeners = new Set();

function normalizeLocale(code) {
  const c = String(code || "").trim().toLowerCase();
  return VALID_LOCALES.has(c) ? c : "en";
}

let currentLocale = (() => {
  try {
    return normalizeLocale(localStorage.getItem(LANG_KEY) || "en");
  } catch {
    return "en";
  }
})();

export const getLocale = () => currentLocale;

export const getLocaleInfo = (code = currentLocale) =>
  LOCALES.find((l) => l.code === normalizeLocale(code)) || LOCALES[0];

export function nextLocale(code = currentLocale) {
  const idx = LOCALES.findIndex((l) => l.code === normalizeLocale(code));
  return LOCALES[(idx + 1) % LOCALES.length].code;
}

async function fetchBundle(code) {
  const c = normalizeLocale(code);
  if (bundles[c]) return bundles[c];
  try {
    const res = await fetch(`data/i18n/${c}.json`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    bundles[c] = data;
    return data;
  } catch (err) {
    console.warn(`i18n: failed to load data/i18n/${c}.json`, err);
    return null;
  }
}

function syncDocumentMeta() {
  if (typeof document === "undefined") return;
  document.documentElement.lang = currentLocale;
  const title = bundles[currentLocale]?.meta?.docTitle || bundles.en?.meta?.docTitle;
  if (title) document.title = title;
}

export async function initI18n(initialLocale = null) {
  if (initialLocale && VALID_LOCALES.has(String(initialLocale).toLowerCase())) {
    currentLocale = normalizeLocale(initialLocale);
  }
  await Promise.all(LOCALES.map((l) => fetchBundle(l.code)));
  syncDocumentMeta();
  applyStaticDom();
  return currentLocale;
}

export async function setLocale(code, { persist = true } = {}) {
  const next = normalizeLocale(code);
  if (!bundles[next]) await fetchBundle(next);
  const changed = next !== currentLocale;
  currentLocale = next;
  if (persist) {
    try { localStorage.setItem(LANG_KEY, next); } catch {}
  }
  syncDocumentMeta();
  applyStaticDom();
  if (changed) {
    for (const fn of listeners) {
      try { fn(next); } catch (err) { console.error("i18n listener error", err); }
    }
  }
  return next;
}

export function onLocaleChange(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

function interpolate(str, vars) {
  if (!vars || typeof str !== "string") return str;
  return str.replace(/\{([a-zA-Z0-9_]+)\}/g, (m, k) => (vars[k] != null ? String(vars[k]) : m));
}

export function t(key, vars = null, fallback = null) {
  const raw =
    bundles[currentLocale]?.ui?.[key] ??
    bundles.en?.ui?.[key] ??
    fallback ??
    key;
  return interpolate(raw, vars);
}

/**
 * Translate text that lives in the data files or in field definitions (column labels, units, lens notes, city
 * subtitles…). Bundles key these by the English text itself, so an unknown phrase simply stays English.
 */
export function tPhrase(text, vars = null) {
  return interpolate(bundles[currentLocale]?.phrases?.[text] ?? text, vars);
}

export function tMeta(key, fallback = "") {
  return bundles[currentLocale]?.meta?.[key] ?? bundles.en?.meta?.[key] ?? fallback;
}

export function tEntity(kind, id, fallback = null) {
  const k = String(id ?? "");
  const cur = bundles[currentLocale]?.entities?.[kind]?.[k];
  if (typeof cur === "string") return cur;
  if (cur && typeof cur === "object" && typeof cur.name === "string") return cur.name;
  const en = bundles.en?.entities?.[kind]?.[k];
  if (typeof en === "string") return en;
  if (en && typeof en === "object" && typeof en.name === "string") return en.name;
  return fallback ?? k;
}

export function tEntityField(kind, id, field, fallback = "") {
  const k = String(id ?? "");
  const cur = bundles[currentLocale]?.entities?.[kind]?.[k];
  if (cur && typeof cur === "object" && cur[field] != null) return cur[field];
  const en = bundles.en?.entities?.[kind]?.[k];
  if (en && typeof en === "object" && en[field] != null) return en[field];
  return fallback;
}

export function getAllEntityNames(kind, id, extraFallback = null) {
  const k = String(id ?? "");
  const out = new Set();
  if (extraFallback) out.add(String(extraFallback));
  for (const l of LOCALES) {
    const val = bundles[l.code]?.entities?.[kind]?.[k];
    if (typeof val === "string" && val) out.add(val);
    else if (val && typeof val === "object" && typeof val.name === "string" && val.name) out.add(val.name);
  }
  return [...out];
}

export function applyStaticDom(root = typeof document !== "undefined" ? document : null) {
  if (!root) return;
  for (const el of root.querySelectorAll("[data-i18n]")) {
    const key = el.getAttribute("data-i18n");
    if (key) el.textContent = t(key, null, el.textContent);
  }
  for (const el of root.querySelectorAll("[data-i18n-title]")) {
    const key = el.getAttribute("data-i18n-title");
    if (key) el.setAttribute("title", t(key, null, el.getAttribute("title") || ""));
  }
  for (const el of root.querySelectorAll("[data-i18n-aria]")) {
    const key = el.getAttribute("data-i18n-aria");
    if (key) el.setAttribute("aria-label", t(key, null, el.getAttribute("aria-label") || ""));
  }
  for (const el of root.querySelectorAll("[data-i18n-placeholder]")) {
    const key = el.getAttribute("data-i18n-placeholder");
    if (key) el.setAttribute("placeholder", t(key, null, el.getAttribute("placeholder") || ""));
  }
}
