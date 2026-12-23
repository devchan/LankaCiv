// Prosperity & Housing advisor: income vs home values, poverty, rents and unemployment.
import { esc, fin, colorScale, RAMPS } from "../core/util.js";
import { money, dollars, pct, int, count3, fmtShort } from "../core/fmt.js";
import { barList, histogram, rampLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, segmented, lensButton, sourcesHtml, topBy, frameBtn } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { t, tPhrase } from "../../../i18n.js";

const METRO_MIN = 250000;
const BIG_METRO = 500000;

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const n = data.nat;
  const { states, metros, counties } = data.levels;

  el.insertAdjacentHTML("beforeend", tiles([
    { label: tPhrase("Household income"), value: dollars(n.median_income), sub: tPhrase("per household, estimate") },
    { label: tPhrase("Home value"), value: money(n.home_value), sub: tPhrase("{ratio}× income", { ratio: (n.home_value / n.median_income).toFixed(1) }) },
    { label: tPhrase("Unemployment"), value: pct(n.unemployment), sub: tPhrase(data.vintage) },
  ]));

  // --- income vs home value -------------------------------------------------------------------------------------
  const aBody = section(el, { title: tPhrase("What a home costs"), note: esc(tPhrase("Estimated home value against estimated income. The dashed lines mark 3, 5 and 8 years of income. Drag a rectangle to select places; hover the map to find one here.")) });
  aBody.insertAdjacentHTML("beforeend", `<p class="adv-callout adv-caveat">${esc(tPhrase("Home value and income here are both fixed multiples of GDP per person, so their ratio is the same everywhere by construction: about 9.5 for districts, where income means GDP per person, and about 12.2 for cities. It does not compare places."))}</p>`);
  const aCtl = document.createElement("div");
  aCtl.className = "adv-row";
  aBody.appendChild(aCtl);
  let level = counties ? "counties" : "metros";
  segmented(aCtl, { label: tPhrase("Places"), value: level, options: [...(counties ? [{ value: "counties", label: t("advisors.levelDistricts") }] : []), { value: "metros", label: t("advisors.levelCities") }], onChange: (v) => { level = v; drawAfford(); } });
  for (const [id, label] of [["income", tPhrase("GDP per person lens")], ["home", tPhrase("Home value lens")]]) {
    const b = lensButton(app, id, label);
    if (b) aCtl.appendChild(b);
  }
  const ratioDomain = [2, 10];
  const ratioColor = colorScale({ type: "seq", domain: ratioDomain, ramp: RAMPS.heat });
  const lv = () => data.levels[level];
  const inc = (r) => (level === "counties" ? r.v.income : r.v.median_income);
  const ratioOf = (r) => (fin(r.v.home_value) && fin(inc(r)) && inc(r) > 0 ? r.v.home_value / inc(r) : null);
  const xAxis = () => ({ label: level === "counties" ? tPhrase("GDP per person") : tPhrase("Estimated household income"), fmt: money, log: true });
  const scatter = createScatter(aBody, {
    height: 310, points: [],
    x: xAxis(),
    y: { label: tPhrase("Estimated home value"), fmt: money, log: true },
    size: { label: tPhrase("Population"), fmt: count3, max: 14, min: 1.4 },
    refLines: [{ k: 3, label: "3×" }, { k: 5, label: "5×" }, { k: 8, label: "8×" }],
    color: (c) => ratioColor(c), colorLabel: tPhrase("Home ÷ income"), colorFmt: (v) => `×${(+v).toFixed(1)}`,
    onHover: (p) => { link.hover(p ? rowsHighlight(lv(), [p.row]) : null); affTable.setHot(p ? p.key : null, false); },
    onClick: (p) => lv().focus(p.row),
    onBrush: (set) => {
      const sel = set ? lv().rows.filter((r) => set.has(r.key)) : [];
      link.base(sel.length ? rowsHighlight(lv(), sel, { dim: true }) : null, { frame: sel.length > 1 });
      affTable.setSelected(set);
      const vars = { count: `<b>${int(sel.length)}</b>`, people: count3(sel.reduce((a, r) => a + (r.v.population || 0), 0)) };
      const summary = level === "counties" ? tPhrase("{count} districts selected · {people} people", vars) : tPhrase("{count} cities selected · {people} people", vars);
      selInfo.innerHTML = sel.length ? `${summary} ${frameBtn()}<button type="button" class="adv-mini" data-clear>${esc(tPhrase("Clear"))}</button>` : "";
    },
  });
  aBody.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.heat, domain: ratioDomain, fmt: (v) => `×${v}`, label: tPhrase("Home value ÷ income") }));
  const selInfo = document.createElement("div");
  selInfo.className = "adv-brushinfo";
  aBody.appendChild(selInfo);
  const clearSel = () => { scatter.setSelected(null); affTable.setSelected(null); link.base(null); selInfo.innerHTML = ""; };
  selInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) clearSel(); });
  aBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(tPhrase("Home value and income"))}</h4>`);
  const affCols = () => [
    { key: "name", label: tPhrase("Place"), align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
    { key: "inc", label: level === "counties" ? tPhrase("GDP per person") : tPhrase("Income"), value: inc, text: (r) => money(inc(r)) },
    { key: "home", label: tPhrase("Home value"), value: (r) => r.v.home_value, text: (r) => money(r.v.home_value) },
    { key: "ratio", label: tPhrase("Ratio"), value: (r) => ratioOf(r), html: (r) => fin(ratioOf(r)) ? `<span class="dot" style="background:${ratioColor(ratioOf(r))}"></span>×${ratioOf(r).toFixed(1)}` : "–" },
  ];
  const affTable = createTable(aBody, {
    caption: tPhrase("Home value to income"), rank: true, maxHeight: 260, rows: [], search: tPhrase("Search places"),
    columns: affCols(),
    sort: { key: "ratio", dir: "desc" },
    onHover: (r) => { link.hover(r ? rowsHighlight(lv(), [r]) : null); scatter.setHot(r ? r.key : null); },
    onClick: (r) => lv().focus(r),
  });
  function drawAfford() {
    clearSel();
    const rows = lv().rows.filter((r) => fin(ratioOf(r)));
    scatter.update({
      x: xAxis(),
      points: rows.map((r) => ({ key: r.key, x: inc(r), y: r.v.home_value, s: r.v.population, c: ratioOf(r), label: r.name, sub: r.sub, row: r })),
      labels: topBy(rows, (r) => r.v.population, { n: 6 }).map((x) => x.r.key),
    });
    affTable.setRows(rows);
    affTable.setColumns(affCols()); // the income column's header depends on the level
  }
  drawAfford();

  // --- poverty --------------------------------------------------------------------------------------------------
  let povHist = null;
  if (counties) {
    const pBody = section(el, { title: tPhrase("Poverty"), note: esc(tPhrase("Districts by the estimated share of people below the poverty line. Hover a bar to outline those districts; the table lists them all.")) });
    const pCtl = document.createElement("div");
    pCtl.className = "adv-row";
    pBody.appendChild(pCtl);
    const lb = lensButton(app, "poverty", tPhrase("Poverty lens"));
    if (lb) pCtl.appendChild(lb);
    const pHost = document.createElement("div");
    pBody.appendChild(pHost);
    const usPov = (() => {
      let a = 0, w = 0;
      for (const r of counties.rows) if (fin(r.v.poverty) && fin(r.v.population)) { a += r.v.poverty * r.v.population; w += r.v.population; }
      return w ? a / w : null;
    })();
    povHist = histogram(pHost, {
      values: counties.rows.map((r) => ({ key: r.key, v: r.v.poverty, w: r.v.population })), bins: 30, domain: [0, 0.45], height: 120,
      fmt: (v) => fmtShort("pct", v), unitLabel: tPhrase("districts"), label: tPhrase("Histogram of district poverty rates"),
      colorOf: (_, t) => colorScale({ type: "seq", domain: [0, 1], ramp: RAMPS.heat })(t),
      markers: fin(usPov) ? [{ v: usPov, label: tPhrase("Sri Lanka {value}", { value: pct(usPov) }) }] : [],
      onHover: (bin) => link.hover(bin ? rowsHighlight(counties, bin.keys.map((k) => counties.byKey.get(k)), { dim: true }) : null),
    });
    const povTable = createTable(pBody, {
      caption: tPhrase("District poverty rates"), rank: true, maxHeight: 240, rows: counties.rows.filter((r) => fin(r.v.poverty)), search: tPhrase("Search districts"),
      columns: [
        { key: "name", label: tPhrase("District"), align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
        { key: "population", label: tPhrase("People"), value: (r) => r.v.population, text: (r) => count3(r.v.population) },
        { key: "poverty", label: tPhrase("Poverty"), value: (r) => r.v.poverty, text: (r) => pct(r.v.poverty), bar: { max: 0.5, color: "rgba(232,119,74,.4)" } },
        { key: "income", label: tPhrase("GDP per person"), value: (r) => r.v.income, text: (r) => money(r.v.income) },
      ],
      sort: { key: "poverty", dir: "desc" },
      onHover: (r) => link.hover(r ? rowsHighlight(counties, [r]) : null),
      onClick: (r) => counties.focus(r),
    });
    ctx.cleanup(() => povTable.destroy());
  }

  // --- rent -----------------------------------------------------------------------------------------------------
  const rBody = section(el, { title: tPhrase("Rent compared with income, by city"), note: esc(tPhrase("Estimated rent × 12 ÷ estimated household income, for cities of {count}+ people.", { count: count3(METRO_MIN) })) });
  rBody.insertAdjacentHTML("beforeend", `<p class="adv-callout adv-caveat">${esc(tPhrase("Rent ÷ income is one assumed rate for cities in the Western Province (26%) and one for all other cities (19%). It is a model input, not a measurement, so it does not compare individual cities."))}</p>`);
  const rentRows = (list) => list.map((x) => ({ key: x.r.key, label: x.r.name, sub: tPhrase("{amount}/mo", { amount: dollars(x.r.v.median_rent) }), value: x.v, text: pct(x.v), row: x.r }));
  const rOpts = { onHover: (r) => link.hover(r ? rowsHighlight(metros, [r.row]) : null), onClick: (r) => metros.focus(r.row) };
  const hi = topBy(metros.rows, (r) => r.v.rent_burden, { n: 10, min: METRO_MIN });
  const lo = topBy(metros.rows, (r) => r.v.rent_burden, { n: 5, min: METRO_MIN, asc: true });
  const rmax = Math.max(...hi.map((x) => x.v));
  rBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(tPhrase("Highest"))}</h4>`);
  barList(rBody, { ...rOpts, rows: rentRows(hi), max: rmax, ariaLabel: tPhrase("Highest rent share of income") });
  rBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(tPhrase("Lowest"))}</h4>`);
  barList(rBody, { ...rOpts, rows: rentRows(lo), max: rmax, ariaLabel: tPhrase("Lowest rent share of income") });

  // --- unemployment ---------------------------------------------------------------------------------------------
  const uBody = section(el, { title: tPhrase("Unemployment"), note: esc(tPhrase("Unemployed ÷ labour force ({vintage}). The city list covers cities of {count}+ people.", { vintage: tPhrase(data.vintage), count: count3(BIG_METRO) })) });
  uBody.insertAdjacentHTML("beforeend", `<p class="adv-callout adv-caveat">${esc(tPhrase("Unemployment is one assumed rate for the Western Province (3.4%) and one for the rest of the country (4.5%). These are model inputs, not measurements of each province or city."))}</p>`);
  const uHost = document.createElement("div");
  let uLevel = "states";
  segmented(uBody, { label: tPhrase("Areas"), value: uLevel, options: [{ value: "states", label: t("advisors.levelProvinces") }, { value: "metros", label: tPhrase("Large cities") }], onChange: (v) => { uLevel = v; drawU(); } });
  uBody.appendChild(uHost);
  function drawU() {
    uHost.innerHTML = "";
    const lvU = uLevel === "states" ? states : metros;
    const min = uLevel === "states" ? 0 : BIG_METRO;
    const high = topBy(lvU.rows, (r) => r.v.unemployment, { n: 8, min });
    const low = topBy(lvU.rows, (r) => r.v.unemployment, { n: 8, min, asc: true });
    const max = Math.max(...high.map((x) => x.v));
    const mk = (list) => list.map((x) => ({ key: x.r.key, label: x.r.name, sub: uLevel === "metros" ? x.r.sub : "", value: x.v, text: pct(x.v), tone: x.v > n.unemployment * 1.03 ? "bad" : x.v < n.unemployment * 0.97 ? "good" : null, row: x.r }));
    const o = { max, onHover: (r) => link.hover(r ? rowsHighlight(lvU, [r.row]) : null), onClick: (r) => lvU.focus(r.row) };
    uHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(tPhrase("Highest"))}</h4>`);
    barList(uHost, { ...o, rows: mk(high) });
    uHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(tPhrase("Lowest"))}</h4>`);
    barList(uHost, { ...o, rows: mk(low) });
  }
  drawU();

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["acs_1yr", "acs_5yr"], [
    esc(t("advisors.noteVintage", { vintage: tPhrase(data.vintage), districtVintage: tPhrase(data.countyVintage) })),
    esc(tPhrase("Everything below national level is a modelled estimate, built from World Bank national totals and CBSL provincial GDP shares.")),
    esc(tPhrase("Poverty is an estimated headcount for each district, from a DCS HIES baseline.")),
    ...(data.countiesOffMap ? [esc(tPhrase("{count} of the smallest districts are smaller than one hex, so selecting them outlines nothing on the map.", { count: int(data.countiesOffMap) }))] : []),
  ]));

  return {
    onMapHover(h) {
      const l = lv();
      const r = h.cell >= 0 ? l.rowAtCell(h.cell) : null;
      scatter.setHot(r ? r.key : null);
      affTable.setHot(r ? r.key : null);
      if (povHist && counties) {
        const c = h.cell >= 0 ? counties.rowAtCell(h.cell) : null;
        povHist.setHot(c ? povHist.binOf(c.v.poverty)?.i ?? null : null);
      }
    },
    onEscape() {
      if (scatter.selected) { clearSel(); return true; }
      return false;
    },
  };
}
