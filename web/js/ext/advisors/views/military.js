// Military advisor ("General"): the mapped Sri Lanka Armed Forces bases, garrison cities, and an illustrative split of
// the national strength by province (military.json). Budgets, reserves and strength per base are not published, so there
// is nothing here about them.
import { esc, fin, el as mk } from "../core/util.js";
import { int, count3 } from "../core/fmt.js";
import { stackedBars, sizeLegend, swatchLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { section, tiles, chips, segmented, sourcesHtml } from "../core/view.js";
import { rowsHighlight, extendData } from "../core/data.js";
import { frameBox, focusPoint } from "../core/frame.js";
import { tEntity, tPhrase } from "../../../i18n.js";

const COMP_COLOR = { army: "#7d9a46", navy: "#3f6fc2", air_force: "#6fb3e0" };
const AREA_CAP = 30; // km²: circles stop growing here

export async function mount(ctx) {
  const { app, data, el, link } = ctx;
  await extendData(data, ["military"]);
  const mil = app.data.military;
  if (!mil) {
    el.innerHTML = `<p class="adv-empty pad">${esc(tPhrase("The military data is not available."))}</p>`;
    return {};
  }
  const { states: stLevel, metros } = data.levels;
  const comps = (mil.components || []).map((c) => ({ ...c, name: tPhrase(c.name), color: COMP_COLOR[c.id] || "#9a9aa8" }));
  const compById = new Map(comps.map((c) => [c.id, c]));
  const insts = (mil.installations || []).map((it, i) => ({ ...it, name: tPhrase(it.name), key: it.id || String(i) }));
  const instByKey = new Map(insts.map((it) => [it.key, it]));
  const tierName = (id) => (id === "major" ? tPhrase("Major") : tPhrase("Base"));
  const stateIdx = (abbr) => stLevel.byKey.get(abbr)?.ref ?? null;
  const stateName = (abbr) => tEntity("state", abbr, abbr);
  const garrisons = Object.entries(mil.cities || {}).map(([id, c]) => ({ ...c, key: id, row: metros.byKey.get(id) })).filter((g) => g.row);

  const st = { comps: new Set(comps.map((c) => c.id)), tier: "all", state: null };

  // --- headline -------------------------------------------------------------------------------------------------
  el.insertAdjacentHTML("beforeend", tiles([
    { label: tPhrase("Active duty"), value: count3(mil.national?.personnel?.active?.total), sub: tPhrase("national, public estimate"), color: "#a9c3d6" },
    { label: tPhrase("Bases on the map"), value: int(insts.length), sub: tPhrase("a hand-picked list, not every site") },
    { label: tPhrase("Garrison cities"), value: int(garrisons.length) },
  ]) + `<p class="adv-callout adv-caveat">${esc(tPhrase("Strength by base or province and defence budgets by province are not officially published. The map sizes each base by its approximate land area."))}</p>`);

  // --- installations --------------------------------------------------------------------------------------------
  const iBody = section(el, {
    title: tPhrase("Bases"),
    note: esc(tPhrase("Major Army, Navy and Air Force bases from public sources. Hover a base to find it on the map; click to fly there.")),
  });
  chips(iBody, {
    label: tPhrase("Service"),
    items: comps.map((c) => ({ key: c.id, label: c.name, color: c.color, count: insts.filter((it) => it.component === c.id).length })),
    onChange: (on) => { st.comps = on; apply(); },
  });
  const tRow = mk("div", "adv-row");
  iBody.appendChild(tRow);
  segmented(tRow, {
    label: tPhrase("Size"), value: st.tier,
    options: [{ value: "all", label: tPhrase("All bases") }, { value: "major", label: tPhrase("Major only") }],
    onChange: (v) => { st.tier = v; apply(); },
  });
  const stateChip = mk("div", "adv-row adv-filterbar");
  iBody.appendChild(stateChip);
  stateChip.addEventListener("click", (e) => { if (e.target.closest("[data-clear-state]")) setState(null); });
  const legend = mk("div");
  legend.innerHTML = sizeLegend([5, 15, AREA_CAP], (v) => 14 * Math.sqrt(v / AREA_CAP), int, `${tPhrase("Circle area = approximate land area")} (km²)`);
  iBody.appendChild(legend);
  const instTable = createTable(iBody, {
    caption: tPhrase("Bases"), search: tPhrase("Search bases"), rank: true, maxHeight: 280,
    searchText: (r) => `${r.name} ${r.state} ${stateName(r.state)} ${compById.get(r.component)?.name || ""}`,
    columns: [
      { key: "name", label: tPhrase("Base"), align: "l", width: "minmax(0,1.9fr)", value: (r) => r.name, html: (r) => `<i class="dot" style="background:${esc(compById.get(r.component)?.color || "#999")}"></i>${esc(r.name)}`, tip: (r) => `${r.name} · ${compById.get(r.component)?.name || r.component}` },
      { key: "tier", label: tPhrase("Size"), align: "l", width: "minmax(0,.7fr)", value: (r) => (r.tier === "major" ? 0 : 1), text: (r) => tierName(r.tier) },
      { key: "state", label: tPhrase("Province"), align: "l", width: "minmax(0,.6fr)", value: (r) => r.state, text: (r) => r.state || "–" },
      { key: "area", label: tPhrase("Area"), width: "minmax(0,.8fr)", value: (r) => r.area_km2, text: (r) => (fin(r.area_km2) ? `${count3(r.area_km2)} km²` : "–"), title: tPhrase("Approximate land area") },
    ],
    rows: [], sort: { key: "area", dir: "desc" },
    onHover: (r) => {
      link.hover(r && r.cell != null ? { cells: new Set([r.cell]), label: r.name } : null);
      bubbles.setHot(r ? r.key : null);
    },
    onClick: (r) => flyTo(r),
  });
  const flyTo = (r) => focusPoint(app, r.x, r.y, Math.min(app.cam.maxScale, Math.max(app.cam.scale, (app.cam.fitScale || 1) * 3)));

  // --- by province ----------------------------------------------------------------------------------------------
  const sBody = section(el, {
    title: tPhrase("Troops by province"),
    note: esc(tPhrase("Illustration only: the national total split by an assumed share per province, not a published or official figure. Click a province to filter the bases to it.")),
  });
  const keys = [{ key: "active", label: tPhrase("Active duty"), color: "#6f91ad" }, { key: "civ", label: tPhrase("Defense civilians"), color: "#9a9aa8" }];
  const sRows = Object.entries(mil.states || {}).filter(([, s]) => fin(s?.personnel?.total)).map(([abbr, { personnel: p }]) => ({
    key: abbr, label: stateName(abbr), parts: { active: p.active?.total, civ: p.civilian?.total }, total: p.total, text: count3(p.total),
  })).sort((a, b) => b.total - a.total);
  const stacks = stackedBars(sBody, {
    rows: sRows, keys, fmt: count3, ariaLabel: tPhrase("Troops by province"),
    onHover: (x) => {
      const i = x ? stateIdx(x.row.key) : null;
      link.hover(i != null ? { states: new Set([i]), dimOthers: true, label: x.row.label } : null);
    },
    onClick: (x) => setState(st.state === x.row.key ? null : x.row.key, true),
  });
  sBody.insertAdjacentHTML("beforeend", swatchLegend(keys));

  // --- garrisons ------------------------------------------------------------------------------------------------
  const gBody = section(el, { title: tPhrase("Garrison cities"), note: esc(tPhrase("Cities hosting a major defence headquarters or naval dockyard. ⚓ marks a naval base.")) });
  const baseNames = (g) => (g.installations || []).map((id) => instByKey.get(id)?.name || id).join(", ");
  const gTable = createTable(gBody, {
    caption: tPhrase("Garrison cities"), maxHeight: 250,
    columns: [
      { key: "name", label: tPhrase("City"), align: "l", width: "minmax(0,1fr)", value: (g) => g.row.name, html: (g) => `${esc(g.row.name)} <span class="sub">${esc(g.row.sub)}</span>` },
      { key: "tier", label: tPhrase("Type"), align: "l", width: "minmax(0,.9fr)", value: (g) => (g.tier === "fortress" ? 0 : 1), text: (g) => `${tPhrase(g.tier === "fortress" ? "Fortress" : "Garrison")}${g.naval ? " ⚓" : ""}` },
      { key: "bases", label: tPhrase("Bases"), align: "l", width: "minmax(0,2fr)", value: baseNames, text: baseNames },
    ],
    rows: garrisons, sort: { key: "tier", dir: "asc" },
    onHover: (g) => link.hover(g ? rowsHighlight(metros, [g.row]) : null),
    onClick: (g) => metros.focus(g.row),
  });

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, mil.sources || ["osm_pbf"], [
    esc(tPhrase("Bases are placed from OpenStreetMap and public directories (2024); their land areas are approximate.")),
    esc(tPhrase("A base's size class describes its role (regional headquarters, dockyard or main air base), not its headcount.")),
  ]));

  // --- map ------------------------------------------------------------------------------------------------------
  const bubbles = ctx.bubbles("bases", {
    rMax: 14, minR: 2.6, alpha: 0.6,
    tip: ({ it }) => `<b>${esc(it.name)}</b><br>${esc(compById.get(it.component)?.name || it.component)} · ${esc(tierName(it.tier))}${fin(it.area_km2) ? ` · ${count3(it.area_km2)} km²` : ""}${it.state ? ` · ${esc(it.state)}` : ""}`,
    onHover: (b) => instTable.setHot(b ? b.key : null),
    onClick: (b) => { instTable.setHot(b.key); flyTo(b.it); },
  });

  function setState(abbr, fly = false) {
    st.state = abbr;
    stacks.setSelected(abbr);
    apply();
    const i = abbr ? stateIdx(abbr) : null;
    if (i != null && fly) {
      const b = app.highlightBounds({ states: new Set([i]) });
      if (b) frameBox(app, b, { pad: 30, maxScale: 2.6 });
    }
  }
  function apply() {
    const vis = insts.filter((it) => st.comps.has(it.component) && (st.tier === "all" || it.tier === "major") && (!st.state || it.state === st.state));
    instTable.setRows(vis);
    bubbles.set(vis.map((it) => ({ key: it.key, x: it.x, y: it.y, value: fin(it.area_km2) ? Math.min(AREA_CAP, it.area_km2) : 0, color: compById.get(it.component)?.color || "#999", it })), { vMax: AREA_CAP });
    const i = st.state ? stateIdx(st.state) : null;
    link.base(i != null ? { states: new Set([i]), dimOthers: true } : null);
    stateChip.innerHTML = st.state
      ? `<span class="adv-fchip"><b>${esc(stateName(st.state))}</b> · ${esc(tPhrase("Bases: {count}", { count: int(vis.length) }))}<button type="button" data-clear-state aria-label="${esc(tPhrase("Clear the province filter"))}">✕</button></span>`
      : "";
  }
  apply();

  return {
    onMapHover(h) {
      const owner = h.cell >= 0 ? app.w.raw.owner[h.cell] : -1;
      stacks.setHot(owner >= 0 ? stLevel.rows[owner]?.key ?? null : null);
      const inst = h.item?.kind === "fort" ? instByKey.get(h.item.data?.id) : null;
      if (inst) instTable.setHot(inst.key);
      const m = h.cell >= 0 ? metros.rowAtCell(h.cell) : null;
      gTable.setHot(m && mil.cities?.[m.key] ? m.key : null, false);
    },
    onMapClick(ev) {
      const fort = ev.item?.kind === "fort" ? instByKey.get(ev.item.data?.id) : null;
      if (fort) { instTable.setHot(fort.key); flyTo(fort); return true; }
      // A click on a province (not a city) filters the General's view to it; a second click clears it.
      if (ev.city || ev.state == null) return false;
      const abbr = stLevel.rows[ev.state]?.key;
      if (!abbr) return false;
      setState(st.state === abbr ? null : abbr);
      return true;
    },
    onEscape() {
      if (st.state) { setState(null); return true; }
      return false;
    },
  };
}
