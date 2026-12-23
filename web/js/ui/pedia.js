// The Almanac: what every number means and exactly where it comes from.
import { resolveTables, terrainName } from "../terrain.js";
import { esc } from "../format.js";
import { t, tEntity, tEntityField, onLocaleChange } from "../i18n.js";
import { parseHex, luminance } from "../color.js";
import { BRAND_CREST, flagImg } from "../media.js";
import { icon, glyph } from "./icon.js";

const COVER_ICON = { forest_deciduous: "l-forest", forest_evergreen: "l-forest", forest_mixed: "l-forest", cropland: "l-farmland", pasture: "l-farmland", urban: "l-developed" };
// Glyph colour that reads on a resource medallion (dark on light faces such as nuclear yellow or silver).
const inkOn = (hex) => {
  try { return /^#[0-9a-f]{6}$/i.test(hex || "") && luminance(parseHex(hex)) > 0.4 ? "#1c1710" : "#f8f0d8"; } catch { return "#f8f0d8"; }
};

export function initPedia(data) {
  const modal = document.getElementById("pedia");
  const card = modal.querySelector(".modal-card");
  const nav = document.getElementById("pedia-nav");
  const body = document.getElementById("pedia-body");
  const srcName = (id) => tEntityField("source", id, "title", data.sources?.find((s) => s.id === id)?.title || id || "");
  let restoreFocus = null;
  let currentPage = "About this map";

  const h2 = (ic, fb, text) => `<h2>${icon(ic, fb, { size: 24 })}<span>${esc(text)}</span></h2>`;

  const PAGE_KEYS = [
    ["About this map", "pedia.tabAbout"],
    ["Yields", "pedia.tabYields"],
    ["Provinces", "pedia.tabProvinces"],
    ["Terrain", "pedia.tabTerrain"],
    ["Lenses", "pedia.tabLenses"],
    ["Resources", "pedia.tabResources"],
    ["Wonders & Media", "pedia.tabWonders"],
    ["Sources", "pedia.tabSources"],
  ];

  const pages = {
    "About this map": () => `
      <div class="lk-pedia-banner">
        <img class="lk-pedia-crest" src="${BRAND_CREST}" alt="LankaCiv Emblem" width="52" height="52">
        <div class="lk-pedia-banner-copy">
          <div class="lk-pedia-kicker">${flagImg("LK", { cls: "lk-flag lk-flag-xs" })} ${esc(t("pedia.republic"))}</div>
          <h2>${esc(t("pedia.almanacTitle"))}</h2>
        </div>
      </div>
      <p>${t("pedia.aboutIntro")}</p>
      <h4>${esc(t("pedia.howBuilt"))}</h4>
      <p>${t("pedia.howBuiltText", { cols: data.world.grid.cols, rows: data.world.grid.rows, km: data.world.grid.radius * 2 })}</p>
      <p>${t("pedia.citiesText")}</p>
      <h4>${esc(t("pedia.controlsHeading"))}</h4>
      <p>${esc(t("pedia.controlsText"))}</p>
      <p>${t("pedia.shareText")}</p>
      <p class="muted">${esc(t("pedia.disclaimer"))}</p>`,
    Yields: () => `
      ${h2("y-production", "⚙️", t("pedia.tabYields"))}
      <p>${t("pedia.yieldsIntro")}</p>
      <table>${data.nation.yields.map((y) => {
        const yName = tEntityField("yield", y.key, "name", y.label);
        const yDesc = tEntityField("yield", y.key, "description", y.description);
        return `<tr><td class="ic" style="color:${esc(y.color)}">${glyph(y, 26)}</td><td><b style="color:${esc(y.color)}">${esc(yName)}${y.key === "gold" ? ` ${esc(t("yieldReport.gdpTag"))}` : ""}</b><br>${esc(yDesc)}</td></tr>`;
      }).join("")}</table>
      <h4>${esc(t("pedia.caveatsHeading"))}</h4>
      <p>${esc(t("pedia.caveatsText"))}</p>`,
    Provinces: () => {
      const gdp = data.nation.gdp_vintage ? t("panel.gdpSuffix", { gdpVintage: esc(data.nation.gdp_vintage) }) : "";
      return `
      ${h2("terrain", "🗺️", t("pedia.tabProvinces"))}
      <p>${esc(t("pedia.provincesIntro", { dsCount: data.world.ds_divisions?.length || 323, vintage: data.nation.vintage, gdp }))}</p>
      <div class="lk-prov-grid">${(data.states || data.world.states || []).map((s) => {
        const nm = tEntity("state", s.fips || s.abbr, s.name);
        return `
        <div class="lk-prov-card">
          ${flagImg(s.abbr, { cls: "lk-flag lk-flag-md", alt: t("panel.flagOf", { name: nm }) })}
          <div><b>${esc(nm)}</b><span class="muted">${esc(s.abbr)}</span></div>
        </div>`;
      }).join("")}
      </div>
      <p>${t("pedia.ranksExplain")}</p>
      ${data.states ? "" : `<p class="muted">${esc(t("pedia.noStates"))}</p>`}`;
    },
    Terrain: () => {
      const tb = data.w?.tables || resolveTables(data.world.tables);
      const hasCover = Array.isArray(data.world.cover);
      const row = (kind) => (x) => {
        const nm = terrainName(kind, x.id, x.name);
        const rule = kind === "cover" ? (x.rule || "") : tEntityField(kind === "water" ? "terrainWater" : "terrainRelief", x.id, "rule", x.rule || "");
        return `<tr><td class="nm">${x.color ? `<span class="swatch" style="background:${esc(x.color)}"></span>` : ""}${
          COVER_ICON[x.key] ? icon(COVER_ICON[x.key], "", { size: 15 }) + " " : ""}<b>${esc(nm)}</b></td><td>${esc(rule)}</td></tr>`;
      };
      return `
      ${h2("terrain", "🗺️", t("pedia.tabTerrain"))}
      <p>${esc(t("pedia.terrainIntro"))}</p>
      <h4>${icon("l-forest", "🌲", { size: 16 })} ${esc(t("pedia.landCover"))}</h4>
      ${hasCover
        ? `<p>${esc(t("pedia.landCoverIntro"))}</p>
           <table>${tb.cover.filter((x) => x.id > 0).map(row("cover")).join("")}</table>`
        : `<p class="muted">${esc(t("pedia.noCover"))}</p>`}
      <h4>${esc(t("pedia.relief"))}</h4>
      <table>${tb.relief.map(row("relief")).join("")}</table>
      <h4>${icon("r-hydro", "💧", { size: 16 })} ${esc(t("pedia.water"))}</h4>
      <table>${tb.water.filter((x) => x.id > 0).map(row("water")).join("")}</table>`;
    },
    Lenses: () => `
      ${h2("layers", "▤", t("pedia.tabLenses"))}
      <p>${esc(t("pedia.lensesIntro", { vintage: data.lenses.vintage }))}</p>
      <p>${esc(t("pedia.lensesLegendHint"))}</p>
      ${(data.lenses.groups || [{ id: null, name: "" }]).map((g) => {
        const ls = data.lenses.lenses.filter((l) => !g.id || l.group === g.id);
        if (!ls.length) return "";
        const gName = g.id ? tEntity("lensGroup", g.id, g.name) : "";
        return `${gName ? `<h3 class="grp">${icon(`g-${g.id}`, "", { size: 16 })} ${esc(gName)}</h3>` : ""}${ls.map((l) => {
          const nm = tEntityField("lens", l.id, "name", l.name);
          const desc = tEntityField("lens", l.id, "description", l.description);
          const unit = tEntityField("lens", l.id, "unit", l.unit || "");
          const dir = l.higher_is === "good" ? t("pedia.higherBetter") : l.higher_is === "bad" ? t("pedia.higherWorse") : "";
          const src = l.source ? " · " + srcName(l.source) : "";
          return `
          <div class="lens-entry"><div class="le-ic">${glyph(l, 26)}</div><div>
          <h4>${esc(nm)}</h4><p>${esc(desc)}<br>
          <i class="le-ramp" style="background:linear-gradient(90deg, ${(l.ramp || []).map(esc).join(",")})"></i>
          <span class="muted">${esc(t("pedia.scaleLine", { scale: l.scale, min: l.domain[0].toLocaleString(), max: l.domain[1].toLocaleString(), unit, dir, src }))}</span></p></div></div>`;
        }).join("")}`;
      }).join("")}`,
    Resources: () => {
      const r = data.resources;
      if (!r?.types?.length) return `${h2("resources", "⛏️", t("pedia.tabResources"))}<p class="muted">${esc(t("pedia.resourcesNone"))}</p>`;
      const count = new Map();
      for (const it of r.items || []) count.set(it.type, (count.get(it.type) || 0) + 1);
      const cats = [...new Set(r.types.map((tp) => tp.category || "other"))];
      const catLabel = (c) => ({ energy: t("pedia.catEnergy"), mineral: t("pedia.catMineral"), agri: t("pedia.catAgri") }[c] || c);
      return `
      ${h2("resources", "⛏️", t("pedia.tabResources"))}
      <p>${t("pedia.resourcesIntro")}</p>
      ${cats.map((c) => `<h4>${esc(catLabel(c))}</h4><table class="res-table">
        <tr><th></th><th>${esc(t("pedia.colType"))}</th><th>${esc(t("pedia.colWhat"))}</th><th>${esc(t("pedia.colSites"))}</th></tr>
        ${r.types.filter((tp) => (tp.category || "other") === c).map((tp) => {
          const rName = tEntityField("resource", tp.id, "name", tp.name);
          const rUnit = tEntityField("resource", tp.id, "unit", tp.unit || "");
          const rDesc = tEntityField("resource", tp.id, "description", tp.description || "");
          return `<tr>
          <td class="ic"><span class="res-ic" style="background:${esc(tp.color || "#24384f")};color:${inkOn(tp.color)}">${glyph(tp, 20)}</span></td>
          <td class="nm"><b>${esc(rName)}</b>${rUnit ? `<br><span class="muted">${esc(t("pedia.valueIn", { unit: rUnit }))}</span>` : ""}</td>
          <td>${esc(rDesc)}<br><span class="muted">${esc(t("pedia.sourceLabel", { name: srcName(tp.source) }))}</span></td>
          <td class="num">${count.get(tp.id) || 0}</td></tr>`;
        }).join("")}</table>`).join("")}`;
    },
    "Wonders & Media": () => {
      const showcase = [
        ["lk-sigiriya", "Sigiriya Lion Rock Fortress", "CP", "UNESCO #202 · 5th-century royal citadel"],
        ["lk-dalada", "Temple of the Sacred Tooth Relic", "CP", "UNESCO #450 · Sri Dalada Maligawa, Kandy"],
        ["lk-galle-fort", "Galle Dutch Fort", "SP", "UNESCO #451 · 16th–17th c. fortified coastal town"],
        ["lk-ruwanwelisaya", "Ruwanwelisaya Great Stupa", "NC", "UNESCO #200 · 140 BCE stupa, Anuradhapura"],
        ["lk-parakrama", "Parakrama Samudra", "NC", "UNESCO #201 · 12th-century royal reservoir"],
        ["lk-victoria-dam", "Victoria Hydroelectric Dam", "CP", "210 MW Mahaweli double-curvature arch dam"],
        ["lk-lotus-tower", "Colombo Lotus Tower", "WP", "351.5 m · Tallest structure in South Asia"],
        ["lk-sinharaja", "Sinharaja Forest Reserve", "SG", "UNESCO Biosphere Tropical Rainforest"],
        ["lk-yala", "Yala National Park", "SP", "979 km² · Coastal dry-zone & leopard sanctuary"],
        ["lk-wilpattu", "Wilpattu National Park", "NW", "1,317 km² · Natural villu lakes & forest"],
        ["lk-horton", "Horton Plains National Park", "CP", "Central Highlands UNESCO cloud forest"],
        ["lk-udawalawe", "Udawalawe National Park", "SG", "308 km² · Elephant sanctuary & reservoir"],
        ["lk-peradeniya", "University of Peradeniya", "CP", "Flagship national research university"],
        ["lk-colombo-uni", "University of Colombo", "WP", "Oldest Sri Lankan higher education institution"],
        ["lk-moratuwa", "University of Moratuwa", "WP", "National engineering & technology university"],
      ];
      return `
      ${h2("w-landmark", "🏛️", t("pedia.wondersTitle"))}
      <p>${t("pedia.wondersIntro")}</p>
      <div class="lk-wonder-gallery">${showcase.map(([id, title, prov, sub]) => {
        const wName = tEntityField("wonder", id, "name", title);
        const wSub = tEntityField("wonder", id, "sub", sub);
        return `
        <figure class="lk-wcard">
          <img src="assets/wonders/${id}.webp" alt="${esc(wName)}" loading="lazy">
          <figcaption>
            <div class="lk-wcard-top">${flagImg(prov, { cls: "lk-flag lk-flag-xs" })}<b>${esc(wName)}</b></div>
            <span class="muted">${esc(wSub)}</span>
          </figcaption>
        </figure>`;
      }).join("")}
      </div>`;
    },
    Sources: () => `
      ${h2("pedia", "📖", t("pedia.tabSources"))}
      ${data.sources.map((s) => {
        const sTitle = tEntityField("source", s.id, "title", s.title);
        const sDesc = tEntityField("source", s.id, "description", s.description);
        return `
        <h4>${esc(sTitle)}</h4>
        <p>${esc(sDesc)}<br>
        <span class="muted">${esc(s.publisher)} · ${esc(s.license)}${s.vintage ? " · " + esc(s.vintage) : ""} ·
        <a href="${esc(s.homepage)}" target="_blank" rel="noopener">${esc(t("pedia.homepage"))}</a></span></p>
        ${(s.files || []).length ? `<table>${s.files.map((f) => `<tr><td><code>${esc(f.url)}</code></td><td class="muted" style="white-space:nowrap">${esc((f.retrieved || "").slice(0, 10))}<br>${((f.bytes || 0) / 1e6).toFixed(1)} MB</td></tr>`).join("")}</table>` : ""}
        ${(s.credits || []).length ? `<table>${s.credits.map((c) => `<tr><td><b>${esc(c.subject)}</b><br><span class="muted">${esc(c.artist)}</span></td><td style="white-space:nowrap"><a href="${esc(c.source_url)}" target="_blank" rel="noopener">${esc(c.license)}</a></td></tr>`).join("")}</table>` : ""}`;
      }).join("")}`,
  };

  function renderNav() {
    nav.innerHTML = `<div class="hd">${esc(t("pedia.heading"))}</div>` + PAGE_KEYS.map(([id, key]) => `<button data-page="${esc(id)}">${esc(t(key))}</button>`).join("");
  }

  const show = (name) => {
    if (!pages[name]) name = "About this map";
    currentPage = name;
    body.innerHTML = pages[name]();
    body.scrollTop = 0;
    nav.querySelectorAll("button").forEach((b) => {
      const on = b.dataset.page === name;
      b.classList.toggle("active", on);
      b.setAttribute("aria-current", on ? "page" : "false");
    });
  };
  renderNav();
  nav.onclick = (e) => {
    const b = e.target.closest("button[data-page]");
    if (b) show(b.dataset.page);
  };
  onLocaleChange(() => {
    renderNav();
    if (!modal.hidden) show(currentPage);
  });
  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restoreFocus && document.contains(restoreFocus)) restoreFocus.focus();
    restoreFocus = null;
  };
  modal.onclick = (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  };
  // Keep Tab inside the dialog.
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    const f = [...card.querySelectorAll("button, a[href], [tabindex]:not([tabindex='-1'])")].filter((x) => x.offsetParent);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  return {
    open(page = "About this map") {
      if (modal.hidden) restoreFocus = document.activeElement;
      show(page);
      modal.hidden = false;
      (nav.querySelector("button.active") || card.querySelector("[data-close]"))?.focus();
    },
    close,
    get isOpen() {
      return !modal.hidden;
    },
  };
}
