// Top-bar search over cities, provinces, and DS divisions: prefix matches first, then word-prefix, then substring; ties by population.
import { esc, popShort } from "../format.js";
import { t, tEntity, getAllEntityNames, onLocaleChange, tPhrase } from "../i18n.js";
import { icon } from "../ui/icon.js";

const norm = (s) =>
  String(s || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .normalize("NFC")
    .toLowerCase()
    .replace(/[^\p{L}\p{M}\p{N}]+/gu, " ")
    .trim();
const MAX = 8;

/**
 * opts: {cities, states (list of {fips?, name, abbr, population?}), dsDivisions?, onPick({kind:'city'|'state'|'ds', ...})}
 */
export function initSearch(opts) {
  const input = document.getElementById("search-input");
  const box = document.getElementById("search-results");
  if (!input || !box) return { focus() {}, close() {}, get isOpen() { return false; } };
  // The full placeholder only fits the wide search box; narrower ones say just "Search".
  const narrow = matchMedia("(max-width: 1120px)");
  const setPlaceholder = () => {
    input.placeholder = narrow.matches ? t("topbar.searchPlaceholderShort") : t("topbar.searchPlaceholder");
  };
  setPlaceholder();
  narrow.addEventListener?.("change", setPlaceholder);

  const entries = [];
  for (const c of opts.cities || []) {
    const names = getAllEntityNames("city", c.id, c.name).map(norm).filter(Boolean);
    entries.push({
      kind: "city", city: c, id: c.id, name: c.name, names,
      full: norm([c.full, ...getAllEntityNames("city", c.id, c.name)].filter(Boolean).join(" ")),
      pop: c.population || 0,
      get sub() { return tPhrase(c.full || ""); },
      get label() { return tEntity("city", c.id, c.name); },
    });
  }
  (opts.states || []).forEach((s, index) => {
    if (!s) return;
    const key = s.fips || s.abbr || "";
    const names = getAllEntityNames("state", key, s.name).map(norm).filter(Boolean);
    entries.push({
      kind: "state", index, key, name: s.name, names,
      full: norm([s.abbr, ...getAllEntityNames("state", key, s.name)].filter(Boolean).join(" ")),
      abbr: (s.abbr || "").toLowerCase(),
      pop: s.population || 0,
      get sub() { return t("search.provinceSub"); },
      get label() { return tEntity("state", key, s.name); },
    });
  });
  (opts.dsDivisions || []).forEach((ds) => {
    if (!ds || ds.cell == null || ds.cell < 0) return;
    const regionNames = [
      ...getAllEntityNames("county", ds.district || "", ds.districtName || ""),
      ...getAllEntityNames("state", ds.province || "", ds.province || ""),
    ];
    entries.push({
      kind: "ds", cell: ds.cell, name: ds.name, names: [norm(ds.name)],
      full: norm([ds.name, ds.districtName, ds.province, ...regionNames].filter(Boolean).join(" ")),
      pop: 1,
      get sub() {
        const reg = ds.district ? tEntity("county", ds.district, ds.districtName || ds.province || "") : (ds.districtName || ds.province || "");
        return t("search.dsSub", { region: reg });
      },
      label: ds.name,
    });
  });

  let results = [];
  let sel = -1;

  function score(e, q) {
    if (e.abbr && e.abbr === q) return 0;
    let best = Infinity;
    for (const n of e.names) {
      if (n === q) return 0;
      if (n.startsWith(q)) best = Math.min(best, 1);
      else if ((" " + n).includes(" " + q)) best = Math.min(best, 2);
      else if (n.includes(q)) best = Math.min(best, 4);
    }
    if (best < 3) return best;
    if ((" " + e.full).includes(" " + q)) return 3;
    if (best <= 4) return best;
    if (e.full.includes(q)) return 5;
    return -1;
  }

  function query(q) {
    q = norm(q);
    if (!q) return [];
    const out = [];
    for (const e of entries) {
      const s = score(e, q);
      if (s >= 0) out.push([s, e]);
    }
    out.sort((a, b) => a[0] - b[0] || b[1].pop - a[1].pop);
    return out.slice(0, MAX).map((x) => x[1]);
  }

  function position() {
    const r = input.getBoundingClientRect();
    const width = Math.min(Math.max(r.width, 320), window.innerWidth - 16);
    box.style.top = r.bottom + 6 + "px";
    box.style.left = Math.max(8, Math.min(window.innerWidth - width - 8, r.left)) + "px";
    box.style.width = width + "px";
  }

  function render() {
    if (!results.length) {
      box.innerHTML = input.value.trim() ? `<div class="sr-empty">${esc(t("search.empty", { query: input.value.trim() }))}</div>` : "";
      box.hidden = !input.value.trim();
      input.setAttribute("aria-expanded", String(!box.hidden));
      input.removeAttribute("aria-activedescendant");
      if (!box.hidden) position();
      return;
    }
    box.innerHTML = results
      .map((e, i) => `<div class="sr-item ${i === sel ? "sel" : ""}" role="option" id="sr-${i}" aria-selected="${i === sel}" data-i="${i}">
        <span class="sr-ic">${e.kind === "state" ? icon("terrain", "🗺️", { size: 16 }) : e.kind === "ds" ? icon("l-land", "📍", { size: 16 }) : icon("pop", "🏙️", { size: 16 })}</span>
        <span class="sr-main"><b>${esc(e.label)}</b><span class="sr-sub">${esc(e.sub)}</span></span>
        <span class="sr-pop">${e.pop > 1 ? popShort(e.pop) : ""}</span></div>`)
      .join("");
    box.hidden = false;
    input.setAttribute("aria-expanded", "true");
    if (sel >= 0) input.setAttribute("aria-activedescendant", `sr-${sel}`);
    else input.removeAttribute("aria-activedescendant");
    position();
  }

  function choose(i) {
    const e = results[i];
    if (!e) return;
    close();
    input.value = "";
    input.blur();
    opts.onPick(
      e.kind === "city" ? { kind: "city", city: e.city }
        : e.kind === "ds" ? { kind: "ds", cell: e.cell, label: e.label }
        : { kind: "state", index: e.index }
    );
  }

  function close() {
    box.hidden = true;
    results = [];
    sel = -1;
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
  }

  input.addEventListener("input", () => {
    results = query(input.value);
    sel = results.length ? 0 : -1;
    render();
  });
  input.addEventListener("focus", () => {
    if (input.value.trim()) {
      results = query(input.value);
      sel = results.length ? 0 : -1;
      render();
    }
  });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!results.length) return;
      sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + results.length) % results.length;
      render();
      box.querySelector(".sel")?.scrollIntoView({ block: "nearest" });
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (results.length) choose(Math.max(0, sel));
    } else if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      if (!box.hidden && input.value) { input.value = ""; close(); }
      else { close(); input.blur(); }
    }
  });
  input.addEventListener("blur", () => setTimeout(() => {
    if (document.activeElement !== input) close();
  }, 150));
  box.addEventListener("pointerdown", (e) => e.preventDefault()); // keep focus in the input
  box.addEventListener("click", (e) => {
    const it = e.target.closest(".sr-item");
    if (it) choose(+it.dataset.i);
  });
  box.addEventListener("pointermove", (e) => {
    const it = e.target.closest(".sr-item");
    if (it && +it.dataset.i !== sel) {
      sel = +it.dataset.i;
      box.querySelectorAll(".sr-item").forEach((x, i) => {
        x.classList.toggle("sel", i === sel);
        x.setAttribute("aria-selected", String(i === sel));
      });
    }
  });
  window.addEventListener("resize", () => !box.hidden && position());
  onLocaleChange(() => {
    setPlaceholder();
    if (!box.hidden) render();
  });

  return {
    focus() {
      input.focus();
      input.select();
    },
    close() {
      close();
      input.blur();
    },
    query,
    get isOpen() { return document.activeElement === input || !box.hidden; },
  };
}
