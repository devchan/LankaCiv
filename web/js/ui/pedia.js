// The Almanac: what every number means and exactly where it comes from.
import { resolveTables } from "../terrain.js";
import { esc } from "../format.js";
import { parseHex, luminance } from "../color.js";
import { BRAND_CREST, flagImg } from "../media.js";
import { icon, glyph } from "./icon.js";

const COVER_ICON = { forest_deciduous: "l-forest", forest_evergreen: "l-forest", forest_mixed: "l-forest", cropland: "l-farmland", pasture: "l-farmland", urban: "l-developed" };
// Glyph colour that reads on a resource medallion (dark on light faces such as nuclear yellow or silver).
const inkOn = (hex) => {
  try { return /^#[0-9a-f]{6}$/i.test(hex || "") && luminance(parseHex(hex)) > 0.4 ? "#1c1710" : "#f8f0d8"; } catch { return "#f8f0d8"; }
};
const CATEGORY = { energy: "Energy", mineral: "Minerals", agri: "Agriculture" };

export function initPedia(data) {
  const modal = document.getElementById("pedia");
  const card = modal.querySelector(".modal-card");
  const nav = document.getElementById("pedia-nav");
  const body = document.getElementById("pedia-body");
  const srcName = (id) => data.sources?.find((s) => s.id === id)?.title || id || "";
  let restoreFocus = null;

  const h2 = (ic, fb, text) => `<h2>${icon(ic, fb, { size: 24 })}<span>${esc(text)}</span></h2>`;

  const pages = {
    "About this map": () => `
      <div class="lk-pedia-banner">
        <img class="lk-pedia-crest" src="${BRAND_CREST}" alt="LankaCiv Emblem" width="52" height="52">
        <div class="lk-pedia-banner-copy">
          <div class="lk-pedia-kicker">${flagImg("LK", { cls: "lk-flag lk-flag-xs" })} Democratic Socialist Republic of Sri Lanka</div>
          <h2>LankaCiv Almanac</h2>
        </div>
      </div>
      <p>This is real Sri Lanka, drawn like a 4X strategy game. Every hex, river, road, railway, elevation, city, and
      statistic is built from open geospatial and public macroeconomic data, listed under <i>Sources</i>.</p>
      <h4>How it's built</h4>
      <p>Sri Lanka is projected (Albers equal-area, centred on 7.87°N 80.77°E) and tiled into ${data.world.grid.cols}×${data.world.grid.rows}
      hexes, each ${data.world.grid.radius * 2} km corner to corner. Each land hex belongs to its Province, District, and
      Divisional Secretariat (DS) Division from GADM v4.1. Relief comes from Copernicus DEM 90m elevation samples.</p>
      <p><b>Cities</b> represent Sri Lanka's 26 major urban centres and district capitals, placed at their real locations
      with footprints spanning their surrounding district hexes.</p>
      <h4>Controls</h4>
      <p>Drag or arrow keys / WASD to pan · scroll, +/– or double-click to zoom · click a city or a province to open it ·
      / or ⌘K to search cities, provinces &amp; DS divisions · L to cycle lenses · R to show or hide resources · ? for all shortcuts · Esc to close.</p>
      <p>The address bar always holds a link to what you're looking at (lens, selection and view); use <i>Share</i> to copy it
      or to download a picture.</p>
      <p class="muted">Independent open-data visualization project — not affiliated with or endorsed by the Government of Sri Lanka or Provincial Councils. Provincial and national flags are displayed solely for geographic identification.</p>`,
    Yields: () => `
      ${h2("y-production", "⚙️", "Yields")}
      <p>Civilization's yields mapped onto real Sri Lankan measures. Job-based yields reflect workers across agriculture,
      manufacturing, science/IT and cultural/tourism sectors. <b>Gold is GDP</b>: annual economic output (World Bank &amp; CBSL Provincial shares).</p>
      <table>${data.nation.yields.map((y) => `<tr><td class="ic" style="color:${esc(y.color)}">${glyph(y, 26)}</td><td><b style="color:${esc(y.color)}">${esc(y.label)}${y.key === "gold" ? " (GDP)" : ""}</b><br>${esc(y.description)}</td></tr>`).join("")}</table>
      <h4>Indicators &amp; caveats</h4>
      <p>Where official DCS/CBSL sub-national PDF tables cannot be fetched programmatically, Sri Lanka district figures use
      published baselines disaggregated by real OpenStreetMap building density and are marked as estimates (≈).</p>`,
    Provinces: () => `
      ${h2("terrain", "🗺️", "Provinces")}
      <p>Click any land hex without a city to open its Province. Sri Lanka's 9 Provinces aggregate their 25 Districts and
      ${data.world.ds_divisions?.length || 323} mapped DS Divisions (${esc(data.nation.vintage)}${data.nation.gdp_vintage ? `; GDP from ${esc(data.nation.gdp_vintage)}` : ""}).</p>
      <div class="lk-prov-grid">${(data.states || data.world.states || []).map((s) => `
        <div class="lk-prov-card">
          ${flagImg(s.abbr, { cls: "lk-flag lk-flag-md", alt: `${s.name} flag` })}
          <div><b>${esc(s.name)}</b><span class="muted">${esc(s.abbr)}</span></div>
        </div>`).join("")}
      </div>
      <p><b>Ranks</b> ("#1 of 9") compare all 9 Provinces of Sri Lanka; 1 is the largest.</p>
      ${data.states ? "" : `<p class="muted">This data build has no states.json, so province panels show names and cities only.</p>`}`,
    Terrain: () => {
      const t = data.w?.tables || resolveTables(data.world.tables);
      const hasCover = Array.isArray(data.world.cover);
      const row = (x) => `<tr><td class="nm">${x.color ? `<span class="swatch" style="background:${esc(x.color)}"></span>` : ""}${
        COVER_ICON[x.key] ? icon(COVER_ICON[x.key], "", { size: 15 }) + " " : ""}<b>${esc(x.name)}</b></td><td>${esc(x.rule || "")}</td></tr>`;
      return `
      ${h2("terrain", "🗺️", "Terrain")}
      <p>Each land hex samples real Copernicus DEM 90m elevation, capturing the Central Highlands (rising above 2,300 m)
      contrasted with the coastal plains and Dry Zone. Shading comes from elevation differences with neighbouring hexes,
      lit from the north-west.</p>
      <h4>${icon("l-forest", "🌲", { size: 16 })} Land cover</h4>
      ${hasCover
        ? `<p>Land cover combines OpenStreetMap land-use &amp; building tags with Sri Lanka's Wet Zone, Central Highlands,
           and Dry Zone geography: tropical rainforests, montane cloud forests, Ceylon tea estates, paddy fields, dry-zone
           scrub, coastal lagoons, and urban cores.</p>
           <table>${t.cover.filter((x) => x.id > 0).map(row).join("")}</table>`
        : `<p class="muted">This data build has no land-cover layer yet; land is coloured by elevation.</p>`}
      <h4>Relief</h4>
      <table>${t.relief.map(row).join("")}</table>
      <h4>${icon("r-hydro", "💧", { size: 16 })} Water</h4>
      <table>${t.water.filter((x) => x.id > 0).map(row).join("")}</table>`;
    },
    Lenses: () => `
      ${h2("layers", "▤", "Lenses")}
      <p>Lenses recolour the map by one measure (${esc(data.lenses.vintage)}): Population density (OSM building-weighted),
      GDP/Gold, Tea &amp; Paddy, Power Grid, Higher Ed &amp; Science, Tourism &amp; Parks, Flood &amp; Landslide Risk,
      Transport Links, Elevation, and Faith.</p>
      <p>The legend shows how many hexes fall at each value. Hover or drag on it to show only that range on the map.</p>
      ${(data.lenses.groups || [{ id: null, name: "" }]).map((g) => {
        const ls = data.lenses.lenses.filter((l) => !g.id || l.group === g.id);
        if (!ls.length) return "";
        return `${g.name ? `<h3 class="grp">${icon(`g-${g.id}`, "", { size: 16 })} ${esc(g.name)}</h3>` : ""}${ls.map((l) => `
          <div class="lens-entry"><div class="le-ic">${glyph(l, 26)}</div><div>
          <h4>${esc(l.name)}</h4><p>${esc(l.description)}<br>
          <i class="le-ramp" style="background:linear-gradient(90deg, ${(l.ramp || []).map(esc).join(",")})"></i>
          <span class="muted">Scale: ${esc(l.scale)}, ${l.domain[0].toLocaleString()}–${l.domain[1].toLocaleString()} ${esc(l.unit)}${
            l.higher_is === "good" ? " · higher is better" : l.higher_is === "bad" ? " · higher is worse" : ""}${l.source ? " · " + esc(srcName(l.source)) : ""}</span></p></div></div>`).join("")}`;
      }).join("")}`,
    Resources: () => {
      const r = data.resources;
      if (!r?.types?.length) return `${h2("resources", "⛏️", "Resources")}<p class="muted">This data build has no resources layer.</p>`;
      const count = new Map();
      for (const it of r.items || []) count.set(it.type, (count.get(it.type) || 0) + 1);
      const cats = [...new Set(r.types.map((t) => t.category || "other"))];
      return `
      ${h2("resources", "⛏️", "Resources")}
      <p>Resources mark Sri Lanka's major power plants (hydro, coal, LNG/thermal, wind &amp; solar) and signature natural
      endowments — Ceylon Tea, Blue Sapphires &amp; Gems, Ceylon Cinnamon, Vein Graphite, Pulmoddai Mineral Sands, and
      Eppawala Phosphate. Press <b>R</b> to show or hide them.</p>
      ${cats.map((c) => `<h4>${esc(CATEGORY[c] || c)}</h4><table class="res-table">
        <tr><th></th><th>Type</th><th>What counts</th><th>Sites</th></tr>
        ${r.types.filter((t) => (t.category || "other") === c).map((t) => `<tr>
          <td class="ic"><span class="res-ic" style="background:${esc(t.color || "#24384f")};color:${inkOn(t.color)}">${glyph(t, 20)}</span></td>
          <td class="nm"><b>${esc(t.name)}</b>${t.unit ? `<br><span class="muted">value in ${esc(t.unit)}</span>` : ""}</td>
          <td>${esc(t.description || "")}<br><span class="muted">Source: ${esc(srcName(t.source))}</span></td>
          <td class="num">${count.get(t.id) || 0}</td></tr>`).join("")}</table>`).join("")}`;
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
      ${h2("w-landmark", "🏛️", "Sri Lanka Wonders & Media")}
      <p>Every Sri Lankan wonder, provincial crest, and signature city card is bundled locally under <code>web/assets/</code>
      with bespoke SVG heraldry, 4X strategy illustrations, and Wikimedia Commons CC-BY-SA Sri Lanka photography.</p>
      <div class="lk-wonder-gallery">${showcase.map(([id, title, prov, sub]) => `
        <figure class="lk-wcard">
          <img src="assets/wonders/${id}.webp" alt="${esc(title)}" loading="lazy">
          <figcaption>
            <div class="lk-wcard-top">${flagImg(prov, { cls: "lk-flag lk-flag-xs" })}<b>${esc(title)}</b></div>
            <span class="muted">${esc(sub)}</span>
          </figcaption>
        </figure>`).join("")}
      </div>`;
    },
    Sources: () => `
      ${h2("pedia", "📖", "Sources")}
      ${data.sources.map((s) => `
        <h4>${esc(s.title)}</h4>
        <p>${esc(s.description)}<br>
        <span class="muted">${esc(s.publisher)} · ${esc(s.license)}${s.vintage ? " · " + esc(s.vintage) : ""} ·
        <a href="${esc(s.homepage)}" target="_blank" rel="noopener">homepage</a></span></p>
        ${(s.files || []).length ? `<table>${s.files.map((f) => `<tr><td><code>${esc(f.url)}</code></td><td class="muted" style="white-space:nowrap">${esc((f.retrieved || "").slice(0, 10))}<br>${((f.bytes || 0) / 1e6).toFixed(1)} MB</td></tr>`).join("")}</table>` : ""}
        ${(s.credits || []).length ? `<table>${s.credits.map((c) => `<tr><td><b>${esc(c.subject)}</b><br><span class="muted">${esc(c.artist)}</span></td><td style="white-space:nowrap"><a href="${esc(c.source_url)}" target="_blank" rel="noopener">${esc(c.license)}</a></td></tr>`).join("")}</table>` : ""}`).join("")}`,
  };

  const show = (name) => {
    if (!pages[name]) name = "About this map";
    body.innerHTML = pages[name]();
    body.scrollTop = 0;
    nav.querySelectorAll("button").forEach((b) => {
      const on = b.dataset.page === name;
      b.classList.toggle("active", on);
      b.setAttribute("aria-current", on ? "page" : "false");
    });
  };
  nav.innerHTML = `<div class="hd">Almanac</div>` + Object.keys(pages).map((p) => `<button data-page="${esc(p)}">${esc(p)}</button>`).join("");
  nav.onclick = (e) => {
    const b = e.target.closest("button[data-page]");
    if (b) show(b.dataset.page);
  };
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
