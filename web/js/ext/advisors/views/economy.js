// Economy advisor: GDP by industry, city GDP on the map, leaders, specialisation and growth vs output.
import { esc, fin, ratio, colorScale, robustDomain, RAMPS } from "../core/util.js";
import { money, dollars, pct, int, signedPct, count3, fmtShort } from "../core/fmt.js";
import { barList, rampLegend, sizeLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, segmented, selectBox, sourcesHtml, frameBtn } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { icon } from "../../../ui/icon.js";
import { hasIcon } from "../../../icons.js";
import { tEntity, tPhrase } from "../../../i18n.js";

export const METRO_MIN = 250000;
const short = (s) => String(s || "").replace(/\s*\(.*\)\s*$/, "");
const indIcon = (k) => (hasIcon(`i-${k}`) ? icon(`i-${k}`, "•", { size: 14 }) : k === "government" ? icon("i-public_admin", "🏛", { size: 14 }) : "");

export function mount(ctx) {
  const { app, data, el, link, params } = ctx;
  const nation = app.data.nation;
  const n = nation.nation || {};
  const metros = data.levels.metros;
  const rows = metros.rows;
  const gdpInd = n.gdp_by_industry || {};
  const jobInd = Object.keys(nation.industries || {});
  const sectorName = (k) => ({ agriculture: tPhrase("Agriculture"), manufacturing: tPhrase("Industry"), services: tPhrase("Services") })[k] || short(tEntity("industry", k, k));
  const industryName = (k) => short(tEntity("industry", k, nation.industries[k]));

  // --- headline -------------------------------------------------------------------------------------------------
  const topInd = Object.entries(gdpInd).filter(([, v]) => fin(v)).sort((a, b) => b[1] - a[1])[0];
  el.insertAdjacentHTML("beforeend", tiles([
    { label: tPhrase("GDP {year}", { year: n.gdp_year || "" }), value: money(n.gdp), sub: tPhrase("current prices") },
    { label: tPhrase("Per person"), value: money(ratio(n.gdp, n.population)), sub: tPhrase("GDP ÷ residents") },
    { label: tPhrase("Top industry"), value: topInd ? sectorName(topInd[0]) : "–", sub: topInd ? tPhrase("{share} of GDP", { share: pct(topInd[1] / n.gdp) }) : "" },
  ]));

  // --- GDP by industry ------------------------------------------------------------------------------------------
  const stRows = data.levels.states.rows;
  const indBody = section(el, { title: tPhrase("GDP by industry"), kicker: tPhrase("Sri Lanka"), note: esc(tPhrase("Value added by each sector of the national economy. Click agriculture or industry to rank the cities that specialise in it.")) });
  const indRows = Object.entries(gdpInd).filter(([, v]) => fin(v)).sort((a, b) => b[1] - a[1]).map(([k, v]) => ({
    key: k, label: sectorName(k), value: v, text: money(v), sub: pct(v / n.gdp), icon: indIcon(k),
  }));
  const states = app.data.states || [];
  const indBars = barList(indBody, {
    rows: indRows, ariaLabel: tPhrase("GDP by industry"),
    onHover: (r) => {
      if (!r) return link.hover(null);
      const top = states.map((s, i) => ({ i, v: ratio(s.gdp_by_industry?.[r.key], s.gdp) })).filter((x) => fin(x.v)).sort((a, b) => b.v - a.v).slice(0, 8);
      link.hover({ states: new Set(top.map((x) => x.i)), dimOthers: true });
    },
    onClick: (r) => {
      const k = r.key === "government" ? "public_admin" : r.key;
      if (!jobInd.includes(k)) return; // e.g. services: no single job group to rank
      setIndustry(k);
      specBody.scrollIntoView({ behavior: "smooth", block: "start" });
    },
  });

  // --- map: metro GDP circles -----------------------------------------------------------------------------------
  const mapBody = section(el, { title: tPhrase("City economies on the map"), note: esc(tPhrase("Each circle is a city: its area is the city's GDP, its colour GDP per person. Hover a circle for numbers; click to open the city.")) });
  const ppDomain = robustDomain(rows.filter((r) => r.v.population >= 100000).map((r) => r.v.gdp_pc), 0.03, true) || [30000, 120000];
  const ppColor = colorScale({ type: "seq", domain: ppDomain, ramp: RAMPS.gold });
  const gMax = Math.max(...rows.map((r) => r.v.gdp || 0));
  const bubbles = ctx.bubbles("gdp", {
    rMax: 30, minR: 1.5, alpha: 0.6,
    tip: (b) => `<b>${esc(b.row.name)}</b> <span class="sub">${esc(b.row.sub)}</span><br>${tPhrase("GDP {gdp} · per person {perPerson}", { gdp: `<b>${money(b.row.v.gdp)}</b>`, perPerson: `<b>${money(b.row.v.gdp_pc)}</b>` })}<br>${esc(tPhrase("{count} people", { count: count3(b.row.v.population) }))}`,
    onHover: (b) => { table.setHot(b ? b.key : null); scatter.setHot(b ? b.key : null); link.hover(b ? rowsHighlight(metros, [b.row]) : null); },
    onClick: (b) => app.selectCity(b.row.ref),
  });
  const bubbleItems = rows.filter((r) => fin(r.v.gdp)).map((r) => ({ key: r.key, x: app.w.grid.cx(r.ref.cell), y: app.w.grid.cy(r.ref.cell), value: r.v.gdp, color: ppColor(r.v.gdp_pc), row: r }));
  bubbles.set(bubbleItems, { vMax: gMax });
  const showBubbles = document.createElement("label");
  showBubbles.className = "adv-check";
  showBubbles.innerHTML = `<input type="checkbox" checked> ${esc(tPhrase("Show GDP circles"))}`;
  showBubbles.querySelector("input").addEventListener("change", (e) => bubbles.set(e.target.checked ? bubbleItems : [], { vMax: gMax }));
  mapBody.appendChild(showBubbles);
  mapBody.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.gold, domain: ppDomain, fmt: money, label: tPhrase("GDP per person") })
    + sizeLegend([1e10, 1e11, 1e12].filter((v) => v <= gMax), (v) => 30 * Math.sqrt(v / gMax) , money, tPhrase("Circle area = GDP (at the home zoom)")));

  // --- leaders --------------------------------------------------------------------------------------------------
  const lBody = section(el, { title: tPhrase("Leading cities"), note: esc(tPhrase("The GDP per person and growth rankings include only cities of {count}+ people.", { count: count3(METRO_MIN) })) });
  const big = rows.filter((r) => (r.v.population || 0) >= METRO_MIN);
  segmented(lBody, {
    label: tPhrase("Rank by"), value: "gdp",
    options: [{ value: "gdp", label: tPhrase("Largest GDP") }, { value: "gdp_pc", label: tPhrase("GDP per person") }, { value: "growth", label: tPhrase("Fastest growing") }],
    onChange: (v) => { table.setRows(v === "gdp" ? rows : big); table.setColumns(cols, { key: v, dir: "desc" }); },
  });
  const cols = [
    { key: "name", label: tPhrase("City"), align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
    { key: "gdp", label: tPhrase("GDP"), value: (r) => r.v.gdp, text: (r) => money(r.v.gdp), bar: { max: gMax, color: "rgba(224,181,76,.35)" } },
    { key: "gdp_pc", label: tPhrase("Per person"), value: (r) => r.v.gdp_pc, text: (r) => money(r.v.gdp_pc) },
    { key: "growth", label: tPhrase("Growth"), value: (r) => r.v.growth, text: (r) => signedPct(r.v.growth) },
  ];
  const table = createTable(lBody, {
    caption: tPhrase("Cities by GDP"), columns: cols, rows, sort: { key: "gdp", dir: "desc" }, rank: true, maxHeight: 280,
    search: tPhrase("Search cities"),
    onHover: (r) => { link.hover(r ? rowsHighlight(metros, [r]) : null); bubbles.setHot(r ? r.key : null); scatter.setHot(r ? r.key : null); },
    onClick: (r) => app.selectCity(r.ref),
  });

  // --- specialisation -------------------------------------------------------------------------------------------
  const specBody = section(el, { title: tPhrase("Who specialises in what"), note: esc(tPhrase("Location quotient: the share of a city's employed residents in the industry ÷ the Sri Lanka share. ×2 means twice as concentrated as the country. Cities of {count}+ people; the 15 most specialised are outlined on the map.", { count: count3(METRO_MIN) })) });
  let industry = params.industry && jobInd.includes(params.industry) ? params.industry : "manufacturing";
  const indSel = selectBox(specBody, {
    label: tPhrase("Industry"), value: industry,
    options: jobInd.map((k) => ({ value: k, label: industryName(k) })),
    onChange: (v) => setIndustry(v),
  });
  const specInfo = document.createElement("p");
  specInfo.className = "adv-note";
  specBody.appendChild(specInfo);
  const lq = (r, k = industry) => {
    const o = r.ref;
    const us = ratio(n.jobs?.[k], n.employed);
    return us ? ratio(ratio(o.jobs?.[k], o.employed), us) : null;
  };
  const specTable = createTable(specBody, {
    caption: tPhrase("Most specialised cities"), rank: true, maxHeight: 260, rows: [],
    columns: [
      { key: "name", label: tPhrase("City"), align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
      { key: "share", label: tPhrase("Share of jobs"), value: (r) => ratio(r.ref.jobs?.[industry], r.ref.employed), text: (r) => pct(ratio(r.ref.jobs?.[industry], r.ref.employed)) },
      { key: "lq", label: "LQ", value: (r) => lq(r), text: (r) => (fin(lq(r)) ? `×${lq(r).toFixed(2)}` : "–"), bar: { max: 1, color: "rgba(74,134,214,.4)" } },
      { key: "workers", label: tPhrase("Workers"), value: (r) => r.ref.jobs?.[industry], text: (r) => count3(r.ref.jobs?.[industry]) },
    ],
    sort: { key: "lq", dir: "desc" },
    onHover: (r) => { link.hover(r ? rowsHighlight(metros, [r]) : null); scatter.setHot(r ? r.key : null); bubbles.setHot(r ? r.key : null); },
    onClick: (r) => app.selectCity(r.ref),
  });

  // --- scatter --------------------------------------------------------------------------------------------------
  const scBody = section(el, { title: tPhrase("Growth vs output"), note: esc(tPhrase("Each dot is a city: GDP per person across, population growth up, size = population. Drag a rectangle to select cities and outline them on the map.")) });
  const scCtl = document.createElement("div");
  scCtl.className = "adv-row";
  scBody.appendChild(scCtl);
  let colorBy = "lq", allMetros = false;
  selectBox(scCtl, {
    label: tPhrase("Colour"), value: colorBy,
    options: [{ value: "lq", label: tPhrase("Specialisation (chosen industry)") }, { value: "unemployment", label: tPhrase("Unemployment") }, { value: "median_income", label: tPhrase("Income") }, { value: "none", label: tPhrase("None") }],
    onChange: (v) => { colorBy = v; drawScatter(); },
  });
  segmented(scCtl, { label: tPhrase("Cities"), value: "big", options: [{ value: "big", label: `${count3(METRO_MIN)}+` }, { value: "all", label: tPhrase("All") }], onChange: (v) => { allMetros = v === "all"; drawScatter(); } });
  const legendEl = document.createElement("div");
  const scatter = createScatter(scBody, {
    points: [], height: 300,
    x: { label: tPhrase("GDP per person"), fmt: (v) => money(v), log: true },
    y: { label: tPhrase("Population growth"), fmt: (v) => fmtShort("signed", v) },
    size: { label: tPhrase("Population"), fmt: count3, max: 15, min: 2 },
    refY: [{ v: n.growth ?? 0, label: tPhrase("Sri Lanka {value}", { value: signedPct(n.growth) }) }],
    onHover: (p) => { link.hover(p ? rowsHighlight(metros, [p.row]) : null); bubbles.setHot(p ? p.key : null); table.setHot(p ? p.key : null, false); },
    onClick: (p) => app.selectCity(p.row.ref),
    onBrush: (set) => {
      const sel = set ? rows.filter((r) => set.has(r.key)) : [];
      link.base(sel.length ? rowsHighlight(metros, sel, { dim: true }) : specHighlight(), { frame: sel.length > 1 });
      bubbles.setSelected(set);
      brushInfo.innerHTML = sel.length ? brushSummary(sel) : "";
    },
  });
  scBody.appendChild(legendEl);
  const brushInfo = document.createElement("div");
  brushInfo.className = "adv-brushinfo";
  scBody.appendChild(brushInfo);
  function brushSummary(sel) {
    const pop = sel.reduce((a, r) => a + (r.v.population || 0), 0);
    const gdp = sel.reduce((a, r) => a + (r.v.gdp || 0), 0);
    const summary = tPhrase("Cities selected: {count} · {people} people · {gdp} GDP ({share} of Sri Lanka)", { count: `<b>${sel.length}</b>`, people: count3(pop), gdp: money(gdp), share: pct(gdp / n.gdp) });
    return `${summary} ${frameBtn()}<button type="button" class="adv-mini" data-clear>${esc(tPhrase("Clear"))}</button>`;
  }
  brushInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) { scatter.setSelected(null); link.base(specHighlight()); bubbles.setSelected(null); brushInfo.innerHTML = ""; } });

  function drawScatter() {
    const list = rows.filter((r) => allMetros || (r.v.population || 0) >= METRO_MIN);
    const cv = (r) => (colorBy === "lq" ? lq(r) : colorBy === "none" ? null : r.v[colorBy]);
    let color = null, legend = "";
    if (colorBy !== "none") {
      const dom = robustDomain(list.map(cv), 0.03, colorBy === "lq") || [0, 1];
      const spec = colorBy === "lq" ? { type: "seq", domain: [Math.max(0.2, dom[0]), Math.max(1.5, dom[1])], log: true, ramp: RAMPS.seq } : { type: "seq", domain: dom, ramp: colorBy === "unemployment" ? RAMPS.heat : RAMPS.gold };
      const cs = colorScale(spec);
      color = (c) => cs(c);
      const f = colorBy === "lq" ? (v) => `×${v.toFixed(1)}` : colorBy === "unemployment" ? (v) => pct(v) : money;
      legend = rampLegend({ ramp: spec.ramp, domain: spec.domain, fmt: f, log: spec.log, label: colorBy === "lq" ? tPhrase("Specialisation in {industry}", { industry: industryName(industry) }) : colorBy === "unemployment" ? tPhrase("Unemployment") : tPhrase("Household income (estimate)") });
    }
    const labels = [...list].sort((a, b) => (b.v.population || 0) - (a.v.population || 0)).slice(0, 8).map((r) => r.key);
    scatter.update({
      points: list.filter((r) => fin(r.v.gdp_pc) && fin(r.v.growth)).map((r) => ({ key: r.key, x: r.v.gdp_pc, y: r.v.growth, s: r.v.population, c: cv(r), label: r.name, sub: r.sub, row: r })),
      color, labels, colorLabel: colorBy === "none" ? null : colorBy === "lq" ? "LQ" : colorBy === "unemployment" ? tPhrase("Unemployment") : tPhrase("Income"),
      colorFmt: colorBy === "lq" ? (v) => `×${(+v).toFixed(2)}` : colorBy === "unemployment" ? pct : dollars,
    });
    legendEl.innerHTML = legend;
  }

  let specTop = [];
  const specHighlight = () => (specTop.length ? rowsHighlight(metros, specTop, { ringMax: 15 }) : null);
  function setIndustry(k) {
    industry = k;
    indSel.set(k);
    const list = big.filter((r) => fin(lq(r))).sort((a, b) => lq(b) - lq(a));
    specTop = list.slice(0, 15);
    const maxLq = Math.max(1, ...list.slice(0, 40).map((r) => lq(r)));
    specTable.setColumns([
      { key: "name", label: tPhrase("City"), align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
      { key: "share", label: tPhrase("Share of jobs"), value: (r) => ratio(r.ref.jobs?.[industry], r.ref.employed), text: (r) => pct(ratio(r.ref.jobs?.[industry], r.ref.employed)) },
      { key: "lq", label: "LQ", value: (r) => lq(r), text: (r) => (fin(lq(r)) ? `×${lq(r).toFixed(2)}` : "–"), bar: { max: maxLq, color: "rgba(74,134,214,.45)" } },
      { key: "workers", label: tPhrase("Workers"), value: (r) => r.ref.jobs?.[industry], text: (r) => count3(r.ref.jobs?.[industry]) },
    ], { key: "lq", dir: "desc" });
    specTable.setRows(list);
    const us = ratio(n.jobs?.[k], n.employed);
    specInfo.innerHTML = tPhrase("Sri Lanka: {share} of employed residents ({count} people) work in {industry}.", { share: `<b>${pct(us)}</b>`, count: count3(n.jobs?.[k]), industry: esc(industryName(k)) });
    if (!scatter.selected) link.base(specHighlight());
    indBars.setSelected(k === "public_admin" ? "government" : k);
    drawScatter();
  }
  setIndustry(industry);

  const vintageText = (v) => tPhrase(v).replace(/\.+$/, ""); // the sentence supplies the full stop
  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["worldbank_lka", "dcs_est"], [
    esc(tPhrase("GDP reflects World Bank national output apportioned by CBSL provincial shares and district economic weights.")),
    esc(tPhrase("GDP is {gdpSource} while population is {populationSource}.", { gdpSource: vintageText(nation.gdp_vintage || "World Bank / CBSL"), populationSource: vintageText(nation.vintage || "DCS Est.") })),
    esc(tPhrase("City and district GDP figures are calibrated to CBSL provincial GDP shares.")),
    esc(tPhrase("Household income is estimated from GDP per person, and unemployment is one assumed rate for the Western Province and another for the rest.")),
  ]));

  return {
    onMapHover(h) {
      const r = h.cell >= 0 ? metros.rowAtCell(h.cell) : null;
      scatter.setHot(r ? r.key : null);
      specTable.setHot(r ? r.key : null);
    },
    onEscape() {
      if (scatter.selected) { scatter.setSelected(null); link.base(specHighlight()); bubbles.setSelected(null); brushInfo.innerHTML = ""; return true; }
      return false;
    },
  };
}
