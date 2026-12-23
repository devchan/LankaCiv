// Culture advisor ("Keeper of Wonders"): wonders (wonders.json), places of worship and the wellbeing index (counties.json
// columns), and the modelled hazard scores (disasters.json, whose "fema" and "noaa" blocks keep the names of the US
// original: they hold hazard scores per district, and a short list of major events).
import { esc, fin, el as mk, colorScale } from "../core/util.js";
import { int, pct, money, count3 } from "../core/fmt.js";
import { barList, shareBar, histogram } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { section, tiles, segmented, mapPicker, sourcesHtml } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { frameBox, focusPoint } from "../core/frame.js";
import { tEntityField, tPhrase } from "../../../i18n.js";

// English here, translated where shown (the language can change after this module has loaded).
const KIND = {
  natural: { label: "Nature", color: "#6aa84f" },
  university: { label: "Universities", color: "#4a86d6" },
  landmark: { label: "Landmarks", color: "#e0b54c" },
};
const RULE_TITLE = { national_park: "National parks", research_university: "Research universities", landmark: "Landmarks" };
const ruleTitle = (id) => tPhrase(RULE_TITLE[id] || id);
const DIS_COLOR = { hurricane: "#4f9ad6", flood: "#2fa4b8", fire: "#e8774a", severe_storm: "#9a7bc9" };

export async function mount(ctx) {
  const { app, data, el, link } = ctx;
  const disastersP = app.loadData("disasters").catch(() => null); // lazy: only this advisor needs it
  const won = await app.loadData("wonders");
  const { states: stLevel, counties } = data.levels;
  const lensFaith = app.lensById?.get("faith"), lensTrad = app.lensById?.get("faith_tradition");
  const lensAmen = app.lensById?.get("amenities"), lensDis = app.lensById?.get("disasters");

  // --- headline -------------------------------------------------------------------------------------------------
  const wonders = (won?.wonders || []).map((w) => ({
    ...w, key: w.id, kind: w.kind === "monument" ? "landmark" : w.kind, name: tEntityField("wonder", w.id, "name", w.name), short: tEntityField("wonder", w.id, "name", w.short || w.name),
  }));
  const byKind = (k) => wonders.filter((w) => w.kind === k).length;
  el.insertAdjacentHTML("beforeend", tiles([
    { label: tPhrase("Wonders"), value: int(wonders.length), sub: tPhrase("{parks} parks · {universities} universities · {landmarks} landmarks", { parks: byKind("natural"), universities: byKind("university"), landmarks: byKind("landmark") }) },
    { label: tPhrase("Park visits"), value: count3(won?.national?.park_visits), sub: tPhrase("major national parks, {year} (estimate)", { year: won?.national?.park_visits_year || "" }) },
    ...(counties ? [{ label: tPhrase("Places of worship"), value: (counties.rows.reduce((a, r) => a + (r.v.faith || 0) * (r.v.land_km2 || 0), 0) / counties.rows.reduce((a, r) => a + (r.v.land_km2 || 0), 0)).toFixed(1), sub: tPhrase("mapped sites per 100 km²") }] : []),
  ]));

  // --- map colour -----------------------------------------------------------------------------------------------
  const mapRow = mk("div", "adv-sec adv-mapsec");
  el.appendChild(mapRow);
  const picker = mapPicker(ctx, mapRow, {
    label: tPhrase("Map"),
    value: "terrain",
    options: [
      { value: "terrain", label: tPhrase("Terrain"), lens: () => null },
      ...(lensFaith ? [{ value: "faith", label: tPhrase("Places of worship"), lens: () => "faith" }] : []),
      ...(lensTrad ? [{ value: "trad", label: tPhrase("Tradition"), lens: () => "faith_tradition" }] : []),
      ...(lensAmen ? [{ value: "amen", label: tPhrase("Wellbeing"), lens: () => "amenities" }] : []),
      ...(lensDis ? [{ value: "dis", label: tPhrase("Hazards"), lens: () => "disasters" }] : []),
    ],
  });

  // --- wonders --------------------------------------------------------------------------------------------------
  let wonderBars = [];
  const bubbles = ctx.bubbles("wonders", {
    rMax: 9, minR: 9, alpha: 0.28,
    tip: (b) => `<b>${esc(b.it.name)}</b><br>${esc(ruleTitle(b.it.rule))} · ${esc(metricText(b.it))}`,
    onHover: (b) => { for (const w of wonderBars) w.setHot(b ? b.key : null); },
    onClick: (b) => flyTo(b.it),
  });
  if (won && wonders.length) {
    const wBody = section(el, { title: tPhrase("Wonders"), note: esc(tPhrase("Hover a wonder to find it on the map; click to fly there. All are a hand-picked list. Parks are ordered by yearly visits and universities by research spending; both figures are estimates.")) });
    let kind = "all";
    segmented(wBody, {
      label: tPhrase("Type"), value: kind,
      options: [{ value: "all", label: tPhrase("All") }, ...Object.entries(KIND).filter(([k]) => byKind(k)).map(([k, v]) => ({ value: k, label: tPhrase(v.label) }))],
      onChange: (v) => { kind = v; drawWonders(); },
    });
    const wHost = mk("div");
    wBody.appendChild(wHost);
    function drawWonders() {
      wHost.innerHTML = "";
      wonderBars = [];
      const vis = wonders.filter((w) => kind === "all" || w.kind === kind);
      for (const rule of won.rules || []) {
        const val = (w) => (w.kind === "university" ? w.metrics?.rd_usd : w.kind === "natural" ? w.metrics?.visits : null);
        const list = vis.filter((w) => w.rule === rule.id).sort((a, b) => (val(b) || 0) - (val(a) || 0));
        if (!list.length) continue;
        wHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(ruleTitle(rule.id))}</h4><p class="adv-note adv-rule">${esc(tPhrase(rule.text))}</p>`);
        const host = mk("div");
        wHost.appendChild(host);
        wonderBars.push(barList(host, {
          rank: !rule.curated, compact: true, ariaLabel: ruleTitle(rule.id),
          rows: list.map((w) => ({ key: w.key, label: w.short || w.name, full: w.name, sub: w.state, value: val(w), text: metricText(w), color: KIND[w.kind]?.color })),
          onHover: (r) => {
            const w = r ? wonders.find((x) => x.key === r.key) : null;
            link.hover(w ? { cells: new Set(w.cells && w.cells.length ? w.cells : w.cell != null ? [w.cell] : []), label: w.short || w.name } : null);
            bubbles.setHot(w ? w.key : null);
          },
          onClick: (r) => flyTo(wonders.find((x) => x.key === r.key)),
        }));
      }
      bubbles.set(vis.filter((w) => fin(w.x) && fin(w.y)).map((w) => ({ key: w.key, x: w.x, y: w.y, value: 1, color: KIND[w.kind]?.color || "#ccc", it: w })), { vMax: 1 });
    }
    drawWonders();
    wBody.insertAdjacentHTML("beforeend", `<p class="adv-note">${Object.values(KIND).map((k) => `<i class="dot" style="background:${k.color}"></i>${esc(tPhrase(k.label))}`).join(" · ")}</p>`);
  } else el.insertAdjacentHTML("beforeend", `<p class="adv-empty pad">${esc(tPhrase("The wonders data is not available."))}</p>`);
  function flyTo(w) {
    if (!w) return;
    if (w.cells && w.cells.length > 2) {
      const b = app.highlightBounds({ cells: new Set(w.cells) });
      if (b) return frameBox(app, b, { pad: 60, maxScale: 3 });
    }
    focusPoint(app, w.x, w.y, Math.min(app.cam.maxScale, Math.max(app.cam.scale, (app.cam.fitScale || 1) * 3.2)));
  }

  // --- faith ----------------------------------------------------------------------------------------------------
  let faithStates = null;
  if (counties && lensTrad) {
    const fBody = section(el, { title: tPhrase("Places of worship"), kicker: tPhrase("Mapped in OpenStreetMap") });
    fBody.insertAdjacentHTML("beforeend", `<p class="adv-callout adv-caveat">${esc(tPhrase(lensTrad.note || lensFaith?.note || ""))}</p>`);
    const cats = (lensTrad.categories || []).map((c) => ({ ...c, name: tEntityField("lensCategory", c.id, "name", c.name) })); // as in the rows
    const catByName = new Map(cats.map((c) => [c.name, c]));
    const popBy = new Map();
    for (const r of counties.rows) {
      const c = catByName.get(r.v.faith_tradition);
      if (c && fin(r.v.population)) popBy.set(c.id, (popBy.get(c.id) || 0) + r.v.population);
    }
    fBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(tPhrase("Residents of districts by the tradition with the most mapped sites"))}</h4>`);
    const tradRows = (id) => counties.rows.filter((r) => catByName.get(r.v.faith_tradition)?.id === id);
    shareBar(fBody, {
      parts: cats.map((c) => ({ key: c.id, label: c.name, value: popBy.get(c.id) || 0, color: c.color, text: tPhrase("{count} people", { count: count3(popBy.get(c.id) || 0) }) })),
      onHover: (p) => link.hover(p ? rowsHighlight(counties, tradRows(p.key), { dim: true, label: p.label }) : null),
      onClick: () => picker.set("trad"),
    });
    fBody.insertAdjacentHTML("beforeend", `<p class="adv-note">${esc(tPhrase("This counts everyone living in those districts, whatever their own faith. Click to colour the map by tradition."))}</p>`);
    let order = "most";
    const sRow = mk("div", "adv-row");
    fBody.appendChild(sRow);
    sRow.insertAdjacentHTML("beforeend", `<span class="adv-note" style="margin:0">${esc(tPhrase("Provinces by places of worship per 100 km² ≈"))}</span>`);
    segmented(sRow, { label: tPhrase("Order"), value: order, options: [{ value: "most", label: tPhrase("Most") }, { value: "fewest", label: tPhrase("Fewest") }], onChange: (v) => { order = v; drawFaith(); } });
    const sHost = mk("div");
    fBody.appendChild(sHost);
    const fMax = Math.max(1, ...stLevel.rows.map((r) => r.v.faith || 0));
    const fColor = colorScale({ type: "seq", domain: [0, fMax], ramp: lensFaith?.ramp });
    function drawFaith() {
      sHost.innerHTML = "";
      const list = stLevel.rows.filter((r) => fin(r.v.faith)).sort((a, b) => (order === "most" ? b.v.faith - a.v.faith : a.v.faith - b.v.faith)).slice(0, 10);
      faithStates = barList(sHost, {
        rank: true, compact: true, max: fMax, ariaLabel: tPhrase("Provinces by places of worship per 100 km² ≈"),
        rows: list.map((r) => ({ key: r.key, label: r.name, value: r.v.faith, text: r.v.faith.toFixed(1), color: fColor(r.v.faith) })),
        onHover: (x) => link.hover(x ? rowsHighlight(stLevel, [stLevel.byKey.get(x.key)], { dim: true }) : null),
        onClick: (x) => { picker.set("faith"); stLevel.focus(stLevel.byKey.get(x.key)); },
      });
    }
    drawFaith();
    fBody.insertAdjacentHTML("beforeend", `<p class="adv-note">${esc(tPhrase("Province figures are population-weighted means of the district figures (≈)."))}</p>`);
  }

  // --- amenities ------------------------------------------------------------------------------------------------
  let amenHist = null, amenTable = null;
  if (counties && lensAmen) {
    const aBody = section(el, { title: tPhrase("Wellbeing index") });
    aBody.insertAdjacentHTML("beforeend", `<p class="adv-callout adv-caveat">${esc(tPhrase(lensAmen.note || ""))}</p><p class="adv-note">${esc(tEntityField("lens", lensAmen.id, "description", lensAmen.description || ""))}</p>`);
    const rows = counties.rows.filter((r) => fin(r.v.amenities));
    const aColor = colorScale({ type: "seq", domain: lensAmen.domain || [85, 120], ramp: lensAmen.ramp });
    amenHist = histogram(aBody, {
      values: rows.map((r) => ({ key: r.key, v: r.v.amenities })), bins: 16, domain: lensAmen.domain ? [lensAmen.domain[0] - 10, lensAmen.domain[1] + 10] : undefined,
      fmt: (v) => v.toFixed(0), unitLabel: tPhrase("districts"), label: tPhrase("Histogram of the district wellbeing index"),
      colorOf: (v) => aColor(v), markers: [{ v: 100, label: tPhrase("Sri Lanka average") }],
      onHover: (bin) => link.hover(bin ? rowsHighlight(counties, bin.keys.map((k) => counties.byKey.get(k)), { dim: true }) : null),
    });
    amenTable = createTable(aBody, {
      caption: tPhrase("Districts by wellbeing index"), rank: true, maxHeight: 240, search: tPhrase("Search districts"),
      rows,
      columns: [
        { key: "name", label: tPhrase("District"), align: "l", width: "minmax(0,1.6fr)", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
        { key: "amenities", label: tPhrase("Index"), value: (r) => r.v.amenities, text: (r) => r.v.amenities.toFixed(1), bar: { max: 130, color: "rgba(126,207,142,.3)" } },
        // Column keys kept from the US original: mhlth = flood and landslide risk, loneliness = transport links.
        { key: "mhlth", label: tPhrase("Flood Risk"), value: (r) => r.v.mhlth, text: (r) => pct(r.v.mhlth, 0), title: tPhrase("Flood and landslide risk score, 0–100%") },
        { key: "loneliness", label: tPhrase("Transport"), value: (r) => r.v.loneliness, text: (r) => r.v.loneliness.toFixed(1), title: tPhrase("Mean road/rail connectivity score"), hideBelow: 400 },
      ],
      sort: { key: "amenities", dir: "desc" },
      onHover: (r) => link.hover(r ? rowsHighlight(counties, [r]) : null),
      onClick: (r) => counties.focus(r),
    });
  }

  // --- disasters (lazy) -----------------------------------------------------------------------------------------
  const dSec = section(el, { title: tPhrase("Natural hazards"), kicker: tPhrase("Floods, landslides, drought and cyclones") });
  dSec.innerHTML = `<p class="adv-loading">${esc(tPhrase("Loading the hazard data…"))}</p>`;
  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["osm_pbf", "copernicus_dem", "dcs_est"], [
    esc(tPhrase("Places of worship: {note}", { note: tPhrase(lensFaith?.note || "") })),
    esc(tPhrase("Wellbeing: {note}", { note: tPhrase(lensAmen?.note || "") })),
    esc(tPhrase("Hazard scores are calculated from landslide-prone district lists (NBRO), terrain slope and distance to major rivers. They are not counts of past disasters.")),
    esc(tPhrase("Costs, deaths, park visits and research spending are approximate figures without a linked source file.")),
  ]));
  let dState = null, dCounty = null;
  // The hazard data arrives after the rest of the dashboard is up (the view may be gone by then).
  disastersP.then((dis) => {
    if (!active()) return;
    if (!dis) dSec.innerHTML = `<p class="adv-empty">${esc(tPhrase("The hazard data is not available."))}</p>`;
    else drawDisasters(dis);
  });

  function drawDisasters(D) {
    dSec.innerHTML = "";
    const fema = D.fema || {}, noaa = D.noaa || {};
    dSec.insertAdjacentHTML("beforeend", `<p class="adv-callout adv-caveat">${esc(tPhrase("These are modelled exposure scores, not records of past disasters: a higher score means more exposure."))}</p>`);
    // County rows by geoid.
    const cols = fema.counties?.columns || [];
    const ci = Object.fromEntries(cols.map((k, j) => [k, j]));
    const cRows = new Map((fema.counties?.rows || []).map((r) => [r[ci.geoid], r]));
    // Types the model never scores (coastal erosion, other) are left out.
    const types = (fema.types || []).filter((t) => DIS_COLOR[t.id]).map((t) => ({ ...t, name: tPhrase(t.name) }));
    const nat = {};
    for (const s of Object.values(fema.states || {})) for (const [k, v] of Object.entries(s.by_type || {})) nat[k] = (nat[k] || 0) + (v || 0);
    dSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(tPhrase("Hazard score by type, all districts"))}</h4>`);
    const typeCounties = (id) => counties ? counties.rows.filter((r) => { const x = cRows.get(r.key); return x && x[ci[id]] > 0; }) : [];
    shareBar(dSec, {
      parts: types.map((t) => ({ key: t.id, label: t.name, value: nat[t.id] || 0, color: DIS_COLOR[t.id] || "#999", text: int(nat[t.id] || 0) })),
      onHover: (p) => link.hover(p ? rowsHighlight(counties, typeCounties(p.key), { dim: true, label: p.label }) : null),
      onClick: () => picker.set("dis"),
    });

    // Provinces: the sum of their districts' scores over the number of districts, so large provinces do not lead by size.
    const nDistricts = new Map();
    for (const r of counties?.rows || []) nDistricts.set(r.v.state, (nDistricts.get(r.v.state) || 0) + 1);
    const sRows = stLevel.rows.map((row) => ({ key: row.key, name: row.name, row, score: (fema.states?.[row.key]?.total ?? 0) / (nDistricts.get(row.key) || 1) }));
    dSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(tPhrase("By province"))}</h4>`);
    dState = createTable(dSec, {
      caption: tPhrase("Hazard score by province"), rank: true, maxHeight: 240,
      rows: sRows,
      columns: [
        { key: "name", label: tPhrase("Province"), align: "l", width: "minmax(0,1.4fr)", value: (r) => r.name },
        { key: "score", label: tPhrase("Average district score"), value: (r) => r.score, text: (r) => r.score.toFixed(1), bar: { max: Math.max(...sRows.map((r) => r.score), 1), color: "rgba(232,119,74,.3)" } },
      ],
      sort: { key: "score", dir: "desc" },
      onHover: (r) => link.hover(r ? rowsHighlight(stLevel, [r.row], { dim: true }) : null),
      onClick: (r) => stLevel.focus(r.row),
    });

    // The most exposed districts.
    if (counties) {
      dSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(tPhrase("Most exposed districts"))}</h4>`);
      const rows = counties.rows.filter((r) => cRows.has(r.key)).map((r) => ({ ...r, dx: cRows.get(r.key) }));
      dCounty = createTable(dSec, {
        caption: tPhrase("Districts by hazard score"), rank: true, maxHeight: 240, search: tPhrase("Search districts"), rows,
        columns: [
          { key: "name", label: tPhrase("District"), align: "l", width: "minmax(0,1.6fr)", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
          { key: "total", label: tPhrase("Score"), value: (r) => r.dx[ci.total], text: (r) => int(r.dx[ci.total]), bar: { max: Math.max(...rows.map((r) => r.dx[ci.total] || 0), 1), color: "rgba(207,106,74,.3)" } },
          { key: "top", label: tPhrase("Main hazard"), align: "l", width: "minmax(0,1.2fr)", hideBelow: 380, value: (r) => topType(r.dx), text: (r) => types.find((t) => t.id === topType(r.dx))?.name || "–" },
        ],
        sort: { key: "total", dir: "desc" },
        onHover: (r) => link.hover(r ? rowsHighlight(counties, [counties.byKey.get(r.key)]) : null),
        onClick: (r) => counties.focus(counties.byKey.get(r.key)),
      });
      function topType(x) {
        let best = null, bv = 0;
        for (const t of types) if ((x[ci[t.id]] || 0) > bv) { bv = x[ci[t.id]]; best = t.id; }
        return best;
      }
    }

    // Major events (a short editorial list).
    const worst = noaa.national?.costliest || [];
    if (worst.length) {
      dSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(tPhrase("Major events, {years} (approximate figures)", { years: (noaa.years || []).join("–") }))}</h4><ol class="adv-olist">${worst.map((e) => `<li><b>${esc(tPhrase(e.name))}</b> <span class="sub">${esc(fin(e.deaths) ? tPhrase("{cost} · {deaths} deaths", { cost: money(e.cost_usd), deaths: int(e.deaths) }) : money(e.cost_usd))}</span></li>`).join("")}</ol>`);
    }
  }

  const api = {
    onMapHover(h) {
      const owner = h.cell >= 0 ? app.w.raw.owner[h.cell] : -1;
      const sr = owner >= 0 ? stLevel.rows[owner] : null;
      faithStates?.setHot(sr ? sr.key : null);
      dState?.setHot(sr ? sr.key : null, false);
      const c = h.cell >= 0 && counties ? counties.rowAtCell(h.cell) : null;
      amenHist?.setHot(c && amenHist.binOf ? amenHist.binOf(c.v.amenities)?.i ?? null : null);
      amenTable?.setHot(c ? c.key : null, false);
      dCounty?.setHot(c ? c.key : null, false);
      if (h.item?.kind === "wonder") for (const w of wonderBars) w.setHot(h.item.data?.id ?? null);
    },
    onMapClick(ev) {
      if (ev.item?.kind !== "wonder") return false;
      flyTo(wonders.find((w) => w.id === ev.item.data?.id));
      return true;
    },
  };
  return api;

  function active() { return el.isConnected; }
}

function metricText(w) {
  const m = w.metrics || {};
  if (w.kind === "university") return fin(m.rd_usd) ? tPhrase("{amount} research spending", { amount: money(m.rd_usd) }) : "–";
  if (w.kind === "natural") return fin(m.visits) ? tPhrase("{count} visits", { count: count3(m.visits) }) : "–";
  return fin(m.designated) ? String(m.designated) : "";
}
