import { tMeta } from "./i18n.js";

export const LKR_PER_USD = 300;
const CURR_KEY = "lankaciv.currency";
let currentCurrency = (() => {
  try { return localStorage.getItem(CURR_KEY) === "LKR" ? "LKR" : "USD"; } catch { return "USD"; }
})();
const currListeners = new Set();

export const getCurrency = () => currentCurrency;
export const currencyPrefix = () => (currentCurrency === "LKR" ? tMeta("currencyLkr", "Rs.") : tMeta("currencyUsd", "US$"));
export const convertUsd = (n) => (n == null ? null : currentCurrency === "LKR" ? n * LKR_PER_USD : n);

export function setCurrency(code) {
  const next = code === "LKR" ? "LKR" : "USD";
  if (next === currentCurrency) return;
  currentCurrency = next;
  try { localStorage.setItem(CURR_KEY, next); } catch {}
  for (const fn of currListeners) fn(next);
}

export function onCurrencyChange(fn) {
  currListeners.add(fn);
  return () => currListeners.delete(fn);
}

export function compact(n) {
  if (n == null || Number.isNaN(n)) return "–";
  const a = Math.abs(n);
  if (a >= 1e12) return (n / 1e12).toFixed(a >= 1e13 ? 1 : 2) + "T";
  if (a >= 1e9) return (n / 1e9).toFixed(a >= 1e11 ? 0 : 1) + "B";
  if (a >= 1e6) return (n / 1e6).toFixed(a >= 1e8 ? 0 : 1) + "M";
  if (a >= 1e3) return (n / 1e3).toFixed(a >= 1e5 ? 0 : 1).replace(/\.0$/, "") + "K";
  return String(Math.round(n));
}

export const money = (n) => (n == null ? "–" : currencyPrefix() + compact(convertUsd(n)));
export const dollars = (n) => (n == null ? "–" : currencyPrefix() + Math.round(convertUsd(n)).toLocaleString("en-US"));
export const int = (n) => (n == null ? "–" : Math.round(n).toLocaleString("en-US"));
export const pct = (x, d = 1) => (x == null ? "–" : (x * 100).toFixed(d) + "%");

export function yieldValue(y, v) {
  return y.unit === "usd" ? money(v) : compact(v);
}

export function popShort(n) {
  if (n >= 1e7) return Math.round(n / 1e6) + "M";
  if (n >= 1e6) return (n / 1e6).toFixed(1) + "M";
  return Math.round(n / 1e3) + "K";
}

export const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
