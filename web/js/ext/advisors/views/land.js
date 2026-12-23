// Land advisor: national land cover, where each cover dominates, the provinces' make-up and who works the land.
import { esc, fin, ratio } from "../core/util.js";
import { pct, int, count3 } from "../core/fmt.js";
import { shareBar, barList, donut, smallMultiples } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { section, tiles, segmented, lensButton, sourcesHtml, topBy, frameBtn } from "../core/view.js";
import { LAND_KEYS, LAND_LABEL, LAND_COLOR, rowsHighlight } from "../core/data.js";
import { t, tEntityField, tPhrase } from "../../../i18n.js";

const LENS_OF = { forest: "forest", crop: "farmland", pasture: "farmland", developed: "developed" };

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const w = app.w;
  const P = w.raw.pct;
  const owner = w.raw.owner;
  const { states } = data.levels;
  if (!P) {
    el.innerHTML = `<p class="adv-empty pad">${esc(tPhrase("Land-cover data is not available."))}</p>`;
    return {};
  }

  // --- national shares and dominant cover per hex ---------------------------------------------------------------
  const sums = Object.fromEntries(LAND_KEYS.map((k) => [k, 0]));
  const dominant = new Map(LAND_KEYS.map((k) => [k, []]));
  let cells = 0;
  for (let i = 0; i < w.grid.size; i++) {
    if (!(owner[i] >= 0)) continue;
    let tot = 0, best = null, bv = 0;
    for (const k of LAND_KEYS) {
      const v = P[k]?.[i] || 0;
      tot += v;
      if (v > bv) { bv = v; best = k; }
    }
    if (tot <= 0) continue; // no land-cover samples
    cells++;
    for (const k of LAND_KEYS) sums[k] += P[k]?.[i] || 0;
    dominant.get(best).push(i);
  }
  const share = Object.fromEntries(LAND_KEYS.map((k) => [k, cells ? sums[k] / (cells * 100) : 0]));
  const other = Math.max(0, 1 - LAND_KEYS.reduce((a, k) => a + share[k], 0));

  el.insertAdjacentHTML("beforeend", tiles([
    { label: tPhrase("Forest"), value: pct(share.forest, 0), sub: tPhrase("of the land"), color: LAND_COLOR.forest },
    { label: tPhrase("Farmland"), value: pct(share.crop + share.pasture, 0), sub: tPhrase("paddy, crops and tea"), color: LAND_COLOR.crop },
    { label: tPhrase("Built-up"), value: pct(share.developed, 1), sub: tPhrase("urban land"), color: LAND_COLOR.developed },
  ]));

  // --- composition ----------------------------------------------------------------------------------------------
  const cBody = section(el, { title: tPhrase("What covers the country"), kicker: tPhrase("Sri Lanka"), note: esc(tPhrase("Share of the land in each cover type, estimated from OSM land use and eco-zone rules and averaged over every hex. Hover a type to light up the hexes where it is the largest cover; click to keep them lit.")) });
  let pinned = null;
  const parts = [...LAND_KEYS.map((k) => ({ key: k, label: tPhrase(LAND_LABEL[k]), value: share[k], color: LAND_COLOR[k], text: pct(share[k]) })), { key: "other", label: tPhrase("Other"), value: other, color: "#6c6358", text: pct(other) }].sort((a, b) => (a.key === "other") - (b.key === "other") || b.value - a.value);
  const domHighlight = (k, dim = true) => (dominant.has(k) ? { cells: new Set(dominant.get(k)), dimOthers: dim, color: LAND_COLOR[k] } : null);
  const sb = shareBar(cBody, {
    parts,
    onHover: (p) => link.hover(p && p.key !== "other" ? { ...domHighlight(p.key), color: "#fff3c4" } : null),
    onClick: (p) => pin(p.key === "other" || pinned === p.key ? null : p.key),
  });
  const pinInfo = document.createElement("div");
  pinInfo.className = "adv-brushinfo";
  cBody.appendChild(pinInfo);
  const lensRow = document.createElement("div");
  lensRow.className = "adv-row";
  for (const [id, label] of [["forest", tPhrase("Forest lens")], ["farmland", tPhrase("Farmland lens")], ["developed", tPhrase("Built-up lens")]]) {
    const b = lensButton(app, id, label);
    if (b) lensRow.appendChild(b);
  }
  cBody.appendChild(lensRow);
  function pin(k) {
    pinned = k;
    sb.setSelected(k);
    link.base(k ? domHighlight(k) : null, { frame: true });
    if (!k) { pinInfo.innerHTML = ""; return; }
    const n = dominant.get(k).length;
    const lens = LENS_OF[k] && app.lensById.get(LENS_OF[k]);
    const summary = tPhrase("{cover} is the largest cover on {count} hexes ({hexShare} of the land hexes) and covers {landShare} of all land.", {
      cover: `<b>${esc(tPhrase(LAND_LABEL[k]))}</b>`, count: `<b>${int(n)}</b>`, hexShare: pct(n / cells, 0), landShare: pct(share[k]),
    });
    pinInfo.innerHTML = `${summary}
      ${lens ? `<button type="button" class="adv-mini" data-lens="${lens.id}">${esc(tPhrase("Show the {name} lens", { name: tEntityField("lens", lens.id, "name", lens.name) }))}</button>` : ""}${frameBtn()}<button type="button" class="adv-mini" data-clear>${esc(tPhrase("Clear"))}</button>`;
  }
  pinInfo.addEventListener("click", (e) => {
    if (e.target.closest("[data-clear]")) pin(null);
    const l = e.target.closest("[data-lens]")?.dataset.lens;
    if (l) app.setLens(l);
  });

  // --- per province ------------------------------------------------------------------------------------------------
  const sBody = section(el, { title: tPhrase("The make-up of each province"), note: esc(tPhrase("Each province's land by cover type. Sort by any cover; hover a province to outline it, click to open it.")) });
  const stRows = states.rows.filter((r) => LAND_KEYS.some((k) => fin(r.v[`land_${k}`])));
  const comp = (r) => `<span class="adv-minibar">${LAND_KEYS.map((k) => {
    const v = r.v[`land_${k}`];
    return fin(v) && v > 0 ? `<i style="width:${(v * 100).toFixed(2)}%;background:${LAND_COLOR[k]}" title="${esc(`${tPhrase(LAND_LABEL[k])} ${pct(v)}`)}"></i>` : "";
  }).join("")}</span>`;
  const domOf = (r) => LAND_KEYS.reduce((b, k) => ((r.v[`land_${k}`] ?? -1) > (r.v[`land_${b}`] ?? -1) ? k : b), LAND_KEYS[0]);
  let sortKey = "forest";
  const colsFor = (k) => [
    { key: "name", label: tPhrase("Province"), align: "l", width: "minmax(0,1.1fr)", value: (r) => r.name, text: (r) => r.name },
    { key: "comp", label: tPhrase("Land"), align: "l", width: "minmax(0,1.6fr)", value: (r) => r.v[`land_${k}`], html: comp, title: t("advisors.sortBy", { label: tPhrase(LAND_LABEL[k]) }) },
    { key: "share", label: tPhrase(LAND_LABEL[k]), value: (r) => r.v[`land_${k}`], html: (r) => `<span class="dot" style="background:${LAND_COLOR[k]}"></span>${pct(r.v[`land_${k}`], 0)}` },
    { key: "dom", label: tPhrase("Largest"), align: "l", width: "minmax(0,.9fr)", value: (r) => LAND_LABEL[domOf(r)], text: (r) => tPhrase(LAND_LABEL[domOf(r)]) },
  ];
  const sortSeg = document.createElement("div");
  sortSeg.className = "adv-row";
  sBody.appendChild(sortSeg);
  segmented(sortSeg, {
    label: tPhrase("Sort by"), value: sortKey,
    options: LAND_KEYS.map((k) => ({ value: k, label: tPhrase(LAND_LABEL[k]) })),
    onChange: (k) => { sortKey = k; table.setColumns(colsFor(k), { key: "share", dir: "desc" }); drawShape(); },
  });
  let shape = "table";
  segmented(sortSeg, { label: tPhrase("Show as"), value: shape, options: [{ value: "table", label: tPhrase("Table") }, { value: "grid", label: tPhrase("Grid") }], onChange: (v) => { shape = v; drawShape(); } });
  const tableHost = document.createElement("div");
  const gridHost = document.createElement("div");
  sBody.append(tableHost, gridHost);
  const table = createTable(tableHost, {
    caption: tPhrase("Land cover by province"), rank: true, maxHeight: 320, rows: stRows, columns: colsFor(sortKey), sort: { key: "share", dir: "desc" },
    onHover: (r) => link.hover(r ? rowsHighlight(states, [r]) : null),
    onClick: (r) => states.focus(r),
  });
  // Small multiples: one donut per province, sorted by the chosen cover.
  let grid = null;
  function drawShape() {
    tableHost.hidden = shape !== "table";
    gridHost.hidden = shape !== "grid";
    if (shape !== "grid") return;
    gridHost.innerHTML = "";
    const sorted = [...stRows].sort((a, b) => (b.v[`land_${sortKey}`] ?? -1) - (a.v[`land_${sortKey}`] ?? -1));
    grid = smallMultiples(gridHost, {
      min: 92,
      items: sorted.map((r) => ({ key: r.key, label: r.v.abbr || r.key, sub: pct(r.v[`land_${sortKey}`], 0), row: r })),
      render: (cell, it) => donut(cell, {
        interactive: false, size: 62, thickness: 12,
        parts: LAND_KEYS.map((k) => ({ key: k, label: tPhrase(LAND_LABEL[k]), value: it.row.v[`land_${k}`], color: LAND_COLOR[k] })),
        center: { big: pct(it.row.v[`land_${sortKey}`], 0), small: "" },
        ariaLabel: `${it.row.name}: ${LAND_KEYS.map((k) => `${tPhrase(LAND_LABEL[k])} ${pct(it.row.v[`land_${k}`], 0)}`).join(", ")}`,
      }),
      onHover: (it) => link.hover(it ? rowsHighlight(states, [it.row]) : null),
      onClick: (it) => states.focus(it.row),
    });
  }
  drawShape();

  // --- who works the land ---------------------------------------------------------------------------------------
  const food = app.data.nation.yields?.find((y) => y.key === "food");
  const foodDesc = tEntityField("yield", "food", "description", food?.description || "");
  const fBody = section(el, { title: tPhrase("Who works the land"), note: `${esc(foodDesc)} ${esc(tPhrase("Ranked by share of the employed."))}` });
  const fHost = document.createElement("div");
  let fLevel = "states";
  segmented(fBody, { label: tPhrase("Areas"), value: fLevel, options: [{ value: "states", label: t("advisors.levelProvinces") }, { value: "metros", label: t("advisors.levelCities") }], onChange: (v) => { fLevel = v; drawFood(); } });
  fBody.appendChild(fHost);
  function drawFood() {
    fHost.innerHTML = "";
    const lv = data.levels[fLevel];
    const list = topBy(lv.rows, (r) => ratio(r.v.y_food, r.v.employed), { n: 10, min: fLevel === "metros" ? 100000 : 0 });
    barList(fHost, {
      rank: true, ariaLabel: tPhrase("Farm, forestry and fishing workers"),
      rows: list.map((x) => ({ key: x.r.key, label: x.r.name, sub: tPhrase("{count} workers", { count: count3(x.r.v.y_food) }), value: x.v, text: pct(x.v), color: food?.color, row: x.r })),
      onHover: (r) => link.hover(r ? rowsHighlight(lv, [r.row]) : null),
      onClick: (r) => lv.focus(r.row),
    });
    if (fLevel === "metros") fHost.insertAdjacentHTML("beforeend", `<p class="adv-note">${esc(tPhrase("Cities of {count}+ people.", { count: count3(100000) }))}</p>`);
  }
  drawFood();

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["nlcd", "acs_1yr"], [
    esc(tPhrase("Land cover comes from OSM land use and eco-zone rules, averaged over each hex (about 4 km across), so small features (a valley's paddy fields, a small town) blur into their surroundings. No satellite product is used.")),
    esc(tPhrase("Agricultural workers include paddy farming, Ceylon tea and rubber estates, spices and coastal fisheries.")),
  ]));

  return {
    onMapHover(h) {
      const r = h.cell >= 0 ? states.rowAtCell(h.cell) : null;
      table.setHot(r ? r.key : null);
      if (shape === "grid") grid?.setHot(r ? r.key : null);
      if (h.cell >= 0 && owner[h.cell] >= 0) {
        let best = null, bv = 0;
        for (const k of LAND_KEYS) { const v = P[k]?.[h.cell] || 0; if (v > bv) { bv = v; best = k; } }
        sb.setHot(best);
      } else sb.setHot(null);
    },
    onEscape() {
      if (pinned) { pin(null); return true; }
      return false;
    },
  };
}
