// People advisor: population, growth, density, and where the visitor sites are.
import { esc, colorScale, robustDomain, RAMPS } from "../core/util.js";
import { pct, int, signedPct, count3, fmtShort } from "../core/fmt.js";
import { barList, histogram, rampLegend } from "../core/charts.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, segmented, mapPicker, frameBtn, sourcesHtml, topBy } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { growthLens } from "../core/lenses.js";
import { tPhrase } from "../../../i18n.js";

const METRO_MIN = 250000;

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const n = data.nat;
  const { states, metros, counties } = data.levels;
  const yrs = n.growth_years || [];

  el.insertAdjacentHTML("beforeend", tiles([
    { label: tPhrase("Residents"), value: count3(n.population), sub: data.vintage },
    { label: tPhrase("Growth {years}", { years: yrs.join("–") }), value: signedPct(n.growth, 2), sub: tPhrase("DCS / World Bank estimates") },
    { label: tPhrase("Cities"), value: int(metros.rows.length), sub: counties ? tPhrase("in {count} districts", { count: int(counties.rows.length) }) : "" },
  ]));

  // --- the map: growth by default, so the map tells the same story as the first chart ---------------------------
  let gLevel = "metros";
  const mapRow = document.createElement("div");
  mapRow.className = "adv-sec adv-mapsec";
  el.appendChild(mapRow);
  const lensOpt = (value, label, id) => ({ value, label, lens: () => id });
  const picker = mapPicker(ctx, mapRow, {
    label: tPhrase("Map"),
    value: "growth",
    options: [
      { value: "growth", label: tPhrase("Growth"), lens: () => growthLens(data, gLevel) },
      ...(counties ? [lensOpt("density", tPhrase("Density"), "density"), lensOpt("tourism", tPhrase("Visitor sites"), "tourism")] : []),
      { value: "terrain", label: tPhrase("Terrain"), lens: () => null },
    ],
  });

  // --- growth ---------------------------------------------------------------------------------------------------
  const gBody = section(el, { title: tPhrase("Who is growing fastest"), note: esc(tPhrase("Population change {years} from DCS / World Bank estimates. Cities of {min}+ people.", { years: yrs.join("–"), min: count3(METRO_MIN) })) });
  const gHost = document.createElement("div");
  segmented(gBody, { label: tPhrase("Areas"), value: gLevel, options: [{ value: "metros", label: tPhrase("Cities") }, { value: "states", label: tPhrase("Provinces") }], onChange: (v) => { gLevel = v; drawGrowth(); if (picker.value === "growth") picker.refresh(); } });
  gBody.appendChild(gHost);
  function drawGrowth() {
    gHost.innerHTML = "";
    const lv = gLevel === "metros" ? metros : states;
    const min = gLevel === "metros" ? METRO_MIN : 0;
    const fast = topBy(lv.rows, (r) => r.v.growth, { n: 8, min });
    const slow = topBy(lv.rows, (r) => r.v.growth, { n: 8, min, asc: true });
    const max = Math.max(...[...fast, ...slow].map((x) => Math.abs(x.v)));
    const mk = (list) => list.map((x) => ({ key: x.r.key, label: x.r.name, sub: gLevel === "metros" ? x.r.sub : "", value: x.v, text: signedPct(x.v), tone: x.v >= 0 ? "good" : "bad", row: x.r }));
    const opts = {
      diverging: true, max,
      onHover: (r) => link.hover(r ? rowsHighlight(lv, [r.row]) : null),
      onClick: (r) => lv.focus(r.row),
    };
    gHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(tPhrase("Fastest growing"))}</h4>`);
    barList(gHost, { ...opts, rows: mk(fast), ariaLabel: tPhrase("Fastest growing") });
    gHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(slow.every((x) => x.v < 0) ? tPhrase("Shrinking") : tPhrase("Slowest growing"))}</h4>`);
    barList(gHost, { ...opts, rows: mk(slow), ariaLabel: tPhrase("Slowest growing") });
  }
  drawGrowth();

  if (!counties) {
    el.insertAdjacentHTML("beforeend", `<p class="adv-empty pad">${esc(tPhrase("The district data is not available."))}</p>`);
    el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["acs_1yr", "pep_population"], []));
    return {};
  }

  // --- density --------------------------------------------------------------------------------------------------
  const dBody = section(el, { title: tPhrase("How crowded"), note: esc(tPhrase("Districts by residents per km² (log scale). Switch to People to weight each district by its population: Western Province holds a large share of Sri Lankans on a small share of the island. Hover a bar to see those districts; click to keep them outlined.")) });
  const dCtl = document.createElement("div");
  dCtl.className = "adv-row";
  dBody.appendChild(dCtl);
  let weighted = false, pinnedBin = null;
  segmented(dCtl, { label: tPhrase("Count"), value: "counties", options: [{ value: "counties", label: tPhrase("Districts") }, { value: "people", label: tPhrase("People") }], onChange: (v) => { weighted = v === "people"; drawHist(); } });
  const dLens = document.createElement("button");
  dLens.type = "button";
  dLens.className = "adv-mini";
  dLens.textContent = tPhrase("Colour the map by density");
  dLens.addEventListener("click", () => picker.set("density"));
  dCtl.appendChild(dLens);
  const histHost = document.createElement("div");
  dBody.appendChild(histHost);
  const binInfo = document.createElement("div");
  binInfo.className = "adv-brushinfo";
  dBody.appendChild(binInfo);
  let hist = null;
  const natDensity = counties.rows.reduce((a, r) => a + (r.v.population || 0), 0) / counties.rows.reduce((a, r) => a + (r.v.land_km2 || 0), 0);
  const cByKey = counties.byKey;
  const densRamp = RAMPS.heat;
  function drawHist() {
    histHost.innerHTML = "";
    const vals = counties.rows.map((r) => ({ key: r.key, v: r.v.density, w: r.v.population }));
    const dom = [30, 5000];
    hist = histogram(histHost, {
      values: vals, log: true, bins: 16, domain: dom, weighted, height: 130,
      fmt: (v) => fmtShort("float", v), unitLabel: tPhrase("districts"), weightFmt: (w) => tPhrase("{count} people", { count: count3(w) }),
      label: tPhrase("Histogram of district population density"),
      colorOf: (_, t) => colorScale({ type: "seq", domain: [0, 1], ramp: densRamp })(t),
      markers: [{ v: natDensity, label: tPhrase("Sri Lanka average") }],
      onHover: (bin) => link.hover(bin ? rowsHighlight(counties, bin.keys.map((k) => cByKey.get(k)), { dim: true }) : null),
      onClick: (bin) => {
        pinnedBin = pinnedBin === bin.i ? null : bin.i;
        const rows = pinnedBin != null ? bin.keys.map((k) => cByKey.get(k)) : [];
        link.base(rows.length ? rowsHighlight(counties, rows, { dim: true }) : null, { frame: rows.length > 1 });
        binInfo.innerHTML = rows.length ? `${esc(tPhrase("{count} districts of {from}–{to} people/km² · {people} people", { count: int(rows.length), from: fmtShort("float", bin.x0), to: fmtShort("float", bin.x1), people: count3(rows.reduce((a, r) => a + (r.v.population || 0), 0)) }))} ${frameBtn()}<button type="button" class="adv-mini" data-clear>${esc(tPhrase("Clear"))}</button>` : "";
      },
    });
  }
  binInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) { pinnedBin = null; link.base(null); binInfo.innerHTML = ""; } });
  drawHist();

  // --- visitor sites --------------------------------------------------------------------------------------------
  // counties.json "foreign_born" holds the density of tourism and heritage sites (see COUNTY_LENS in core/data.js).
  const aBody = section(el, { title: tPhrase("Visitor sites and crowding"), note: esc(tPhrase("Each dot is a district: residents per km² across, density of mapped tourism and heritage sites up, size = population, colour = built-up share of the land. Drag a rectangle to select districts; hover the map to find a district here.")) });
  const uDom = robustDomain(counties.rows.map((r) => r.v.developed), 0.02) || [0, 0.4];
  const uColor = colorScale({ type: "seq", domain: uDom, ramp: RAMPS.heat });
  const big = topBy(counties.rows, (r) => r.v.population, { n: 6 }).map((x) => x.r.key);
  const scatter = createScatter(aBody, {
    height: 310,
    points: counties.rows.map((r) => ({ key: r.key, x: r.v.density, y: r.v.foreign_born, s: r.v.population, c: r.v.developed, label: r.name, sub: r.sub, row: r })),
    x: { label: tPhrase("People per km²"), fmt: (v) => fmtShort("float", v), log: true },
    y: { label: tPhrase("Visitor sites (density index)"), fmt: (v) => fmtShort("float", v) },
    size: { label: tPhrase("Population"), fmt: count3, max: 14, min: 1.4 },
    color: (c) => uColor(c), colorLabel: tPhrase("Built-up land"), colorFmt: (v) => pct(v),
    labels: big,
    onHover: (p) => link.hover(p ? rowsHighlight(counties, [p.row]) : null),
    onClick: (p) => counties.focus(p.row),
    onBrush: (set) => {
      const sel = set ? counties.rows.filter((r) => set.has(r.key)) : [];
      link.base(sel.length ? rowsHighlight(counties, sel, { dim: true }) : null, { frame: sel.length > 1 });
      selInfo.innerHTML = sel.length ? selSummary(sel) : "";
    },
  });
  aBody.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.heat, domain: uDom, fmt: (v) => pct(v, 0), label: tPhrase("Built-up land") }));
  const selInfo = document.createElement("div");
  selInfo.className = "adv-brushinfo";
  aBody.appendChild(selInfo);
  function selSummary(sel) {
    const pop = sel.reduce((a, r) => a + (r.v.population || 0), 0);
    const top = [...sel].sort((a, b) => (b.v.population || 0) - (a.v.population || 0)).slice(0, 5);
    return `${esc(tPhrase("{count} districts · {people} people ({share} of Sri Lanka)", { count: int(sel.length), people: count3(pop), share: pct(pop / n.population) }))}<br><span class="sub">${esc(tPhrase("Largest: {names}", { names: top.map((r) => r.name).join(" · ") }))}</span> ${frameBtn()}<button type="button" class="adv-mini" data-clear>${esc(tPhrase("Clear"))}</button>`;
  }
  selInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) { scatter.setSelected(null); link.base(null); selInfo.innerHTML = ""; } });

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["dcs_est", "worldbank_lka", "osm_pbf", "gadm_lka_1"], [
    esc(tPhrase("The growth map colours city areas by their own change; grey hexes are outside them. Switch the chart to Provinces to colour every hex.")),
    esc(tPhrase("City and district populations are estimates built on the 2012 census and scaled to the World Bank national total.")),
    esc(tPhrase("Visitor sites are counted from OpenStreetMap, and mapping is more complete in some districts than in others.")),
    esc(tPhrase("Median age is not compared here: only a national estimate is available.")),
  ]));

  return {
    onMapHover(h) {
      const r = h.cell >= 0 ? counties.rowAtCell(h.cell) : null;
      scatter.setHot(r ? r.key : null);
      hist?.setHot(r ? hist.binOf(r.v.density)?.i ?? null : null);
    },
    onEscape() {
      if (scatter.selected || pinnedBin != null) {
        scatter.setSelected(null); pinnedBin = null; link.base(null); selInfo.innerHTML = ""; binInfo.innerHTML = "";
        return true;
      }
      return false;
    },
  };
}
