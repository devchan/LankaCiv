// Knowledge advisor: degrees, broadband and the Science yield.
import { esc, fin, ratio, colorScale, robustDomain, RAMPS } from "../core/util.js";
import { money, pct, int, count3, fmtShort } from "../core/fmt.js";
import { barList, histogram, rampLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, segmented, mapPicker, frameBtn, sourcesHtml, topBy } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { scienceLens } from "../core/lenses.js";
import { t, tEntityField, tPhrase } from "../../../i18n.js";

const METRO_MIN = 250000;

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const n = data.nat;
  const nation = app.data.nation;
  const { metros, counties } = data.levels;
  const sci = nation.yields?.find((y) => y.key === "science");
  const usSci = n.yields?.science;
  const usShare = ratio(usSci, n.employed);
  const wavg = (k) => {
    if (!counties) return null;
    let a = 0, w = 0;
    for (const r of counties.rows) if (fin(r.v[k]) && fin(r.v.population)) { a += r.v[k] * r.v.population; w += r.v.population; }
    return w ? a / w : null;
  };

  el.insertAdjacentHTML("beforeend", tiles([
    { label: tPhrase("Science workers"), value: count3(usSci), sub: tPhrase("{share} of the employed", { share: pct(usShare) }), color: sci?.color },
    { label: tPhrase("Degree holders"), value: pct(wavg("bachelors")), sub: tPhrase("of adults, estimate") },
    { label: tPhrase("Internet access"), value: pct(wavg("broadband")), sub: tPhrase("of residents, estimate") },
  ]));

  // --- the map: degrees by default (the scatter's x axis), or the Science yield's share by metro ----------------
  const mapRow = document.createElement("div");
  mapRow.className = "adv-sec adv-mapsec";
  el.appendChild(mapRow);
  const picker = mapPicker(ctx, mapRow, {
    label: tPhrase("Map"),
    value: counties ? "bachelors" : "science",
    options: [
      ...(counties ? [{ value: "bachelors", label: tPhrase("Degrees"), lens: () => "bachelors" }] : []),
      { value: "science", label: tPhrase("Science jobs"), lens: () => scienceLens(data) },
      ...(counties ? [{ value: "broadband", label: tPhrase("Internet access"), lens: () => "broadband" }] : []),
      { value: "terrain", label: tPhrase("Terrain"), lens: () => null },
    ],
  });

  // --- science yield --------------------------------------------------------------------------------------------
  const sciDesc = tEntityField("yield", "science", "description", sci?.description || "");
  const sBody = section(el, { title: tPhrase("The Science yield"), note: `${esc(sciDesc)} ${esc(tPhrase("Cities of {count}+ people for the share ranking.", { count: count3(METRO_MIN) }))}` });
  const sHost = document.createElement("div");
  let mode = "share";
  segmented(sBody, { label: tPhrase("Rank by"), value: mode, options: [{ value: "share", label: tPhrase("Share of jobs") }, { value: "abs", label: tPhrase("Most workers") }], onChange: (v) => { mode = v; drawSci(); } });
  const sMap = document.createElement("button");
  sMap.type = "button";
  sMap.className = "adv-mini";
  sMap.textContent = tPhrase("Colour the map by science jobs");
  sMap.addEventListener("click", () => picker.set("science"));
  sBody.querySelector(".adv-seg")?.after(sMap);
  sBody.appendChild(sHost);
  const share = (r) => ratio(r.v.y_science, r.v.employed);
  function drawSci() {
    sHost.innerHTML = "";
    const list = mode === "abs" ? topBy(metros.rows, (r) => r.v.y_science, { n: 12 }) : topBy(metros.rows, share, { n: 12, min: METRO_MIN });
    barList(sHost, {
      rank: true, ariaLabel: tPhrase("Science leaders"),
      rows: list.map((x) => ({ key: x.r.key, label: x.r.name, sub: mode === "abs" ? pct(share(x.r)) : tPhrase("×{ratio} SL", { ratio: (share(x.r) / usShare).toFixed(2) }), value: x.v, text: mode === "abs" ? count3(x.v) : pct(x.v), color: sci?.color, row: x.r })),
      onHover: (r) => link.hover(r ? rowsHighlight(metros, [r.row]) : null),
      onClick: (r) => metros.focus(r.row),
    });
  }
  drawSci();

  if (!counties) {
    el.insertAdjacentHTML("beforeend", `<p class="adv-empty pad">${esc(tPhrase("District data is not available, so the district charts are missing."))}</p>`);
    el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["acs_1yr"], []));
    return {};
  }

  // --- degrees vs income ----------------------------------------------------------------------------------------
  const dBody = section(el, { title: tPhrase("Degrees and income"), note: esc(tPhrase("Estimated share of adults with tertiary education against estimated income; colour shows internet access. For districts, income means GDP per person. Drag to select; hover the map to find a place.")) });
  const dCtl = document.createElement("div");
  dCtl.className = "adv-row";
  dBody.appendChild(dCtl);
  let level = "counties";
  segmented(dCtl, { label: tPhrase("Places"), value: level, options: [{ value: "counties", label: t("advisors.levelDistricts") }, { value: "metros", label: t("advisors.levelCities") }], onChange: (v) => { level = v; drawDeg(); } });
  const lv = () => data.levels[level];
  const inc = (r) => (level === "counties" ? r.v.income : r.v.median_income);
  const bbDom = robustDomain(counties.rows.map((r) => r.v.broadband), 0.02) || [0.7, 0.95];
  const bbColor = colorScale({ type: "seq", domain: bbDom, ramp: RAMPS.seq });
  const yAxis = () => ({ label: level === "counties" ? tPhrase("GDP per person") : tPhrase("Estimated household income"), fmt: money, log: true });
  const scatter = createScatter(dBody, {
    height: 300, points: [],
    x: { label: tPhrase("Adults with tertiary education"), fmt: (v) => fmtShort("pct", v) },
    y: yAxis(),
    size: { label: tPhrase("Population"), fmt: count3, max: 14, min: 1.4 },
    color: (c) => bbColor(c), colorLabel: tPhrase("Internet access"), colorFmt: (v) => pct(v),
    onHover: (p) => link.hover(p ? rowsHighlight(lv(), [p.row]) : null),
    onClick: (p) => lv().focus(p.row),
    onBrush: (set) => {
      const sel = set ? lv().rows.filter((r) => set.has(r.key)) : [];
      link.base(sel.length ? rowsHighlight(lv(), sel, { dim: true }) : null, { frame: sel.length > 1 });
      const vars = { count: `<b>${int(sel.length)}</b>`, people: count3(sel.reduce((a, r) => a + (r.v.population || 0), 0)) };
      const summary = level === "counties" ? tPhrase("{count} districts · {people} people", vars) : tPhrase("{count} cities · {people} people", vars);
      selInfo.innerHTML = sel.length ? `${summary} ${frameBtn()}<button type="button" class="adv-mini" data-clear>${esc(tPhrase("Clear"))}</button>` : "";
    },
  });
  dBody.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.seq, domain: bbDom, fmt: (v) => fmtShort("pct", v), label: tPhrase("Residents with internet access") }));
  const selInfo = document.createElement("div");
  selInfo.className = "adv-brushinfo";
  dBody.appendChild(selInfo);
  const clearSel = () => { scatter.setSelected(null); link.base(null); selInfo.innerHTML = ""; };
  selInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) clearSel(); });
  function drawDeg() {
    clearSel();
    const rows = lv().rows;
    scatter.update({
      y: yAxis(),
      points: rows.map((r) => ({ key: r.key, x: r.v.bachelors, y: inc(r), s: r.v.population, c: r.v.broadband, label: r.name, sub: r.sub, row: r })),
      labels: topBy(rows, (r) => r.v.population, { n: 6 }).map((x) => x.r.key),
    });
  }
  drawDeg();

  // --- broadband ------------------------------------------------------------------------------------------------
  const bBody = section(el, { title: tPhrase("Who is offline"), note: esc(tPhrase("Districts by the estimated share of residents with internet access, calibrated to the World Bank national figure. Hover a bar to outline those districts.")) });
  const bHost = document.createElement("div");
  bBody.appendChild(bHost);
  const bbHist = histogram(bHost, {
    values: counties.rows.map((r) => ({ key: r.key, v: r.v.broadband })), bins: 30, domain: [0.3, 0.8], height: 120,
    fmt: (v) => fmtShort("pct", v), unitLabel: tPhrase("districts"), label: tPhrase("Histogram of district internet access"),
    colorOf: (_, t) => colorScale({ type: "seq", domain: [0, 1], ramp: RAMPS.seq })(t),
    onHover: (bin) => link.hover(bin ? rowsHighlight(counties, bin.keys.map((k) => counties.byKey.get(k)), { dim: true }) : null),
  });
  createTable(bBody, {
    caption: tPhrase("District internet access"), rank: true, maxHeight: 240, search: tPhrase("Search districts"),
    rows: counties.rows.filter((r) => fin(r.v.broadband)),
    columns: [
      { key: "name", label: tPhrase("District"), align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
      { key: "population", label: tPhrase("People"), value: (r) => r.v.population, text: (r) => count3(r.v.population) },
      { key: "broadband", label: tPhrase("Internet access"), value: (r) => r.v.broadband, text: (r) => pct(r.v.broadband), bar: { max: 1, color: "rgba(74,134,214,.4)" } },
      { key: "bachelors", label: tPhrase("Degrees"), value: (r) => r.v.bachelors, text: (r) => pct(r.v.bachelors) },
    ],
    sort: { key: "broadband", dir: "asc" },
    onHover: (r) => link.hover(r ? rowsHighlight(counties, [r]) : null),
    onClick: (r) => counties.focus(r),
  });

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["acs_1yr", "acs_5yr"], [
    esc(tPhrase("City science shares are the national sector share scaled by university and urban density, so many cities share the same value.")),
    esc(tPhrase("Degrees and internet access are modelled district estimates ({vintage}); city values here are population-weighted roll-ups of their districts.", { vintage: tPhrase(data.countyVintage) })),
    esc(tPhrase("The Science jobs map colours city areas only (grey hexes are outside them), because the yields come from city-level workforce estimates.")),
    esc(tPhrase("Internet access is the estimated share of residents who have it, not a count of household subscriptions, and it says nothing about speed.")),
    ...(data.countiesOffMap ? [esc(tPhrase("{count} of the smallest districts are smaller than one hex, so selecting them outlines nothing on the map.", { count: int(data.countiesOffMap) }))] : []),
  ]));

  return {
    onMapHover(h) {
      const r = h.cell >= 0 ? lv().rowAtCell(h.cell) : null;
      scatter.setHot(r ? r.key : null);
      const c = h.cell >= 0 ? counties.rowAtCell(h.cell) : null;
      bbHist.setHot(c ? bbHist.binOf(c.v.broadband)?.i ?? null : null);
    },
    onEscape() {
      if (scatter.selected) { clearSel(); return true; }
      return false;
    },
  };
}
