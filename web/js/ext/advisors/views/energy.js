// Energy & Resources advisor: the mapped power sites and the signature crop and mineral areas.
import { esc, fin } from "../core/util.js";
import { fmtValue, mw, int, count3 } from "../core/fmt.js";
import { barList, shareBar, stackedBars, sizeLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { section, tiles, chips, sourcesHtml } from "../core/view.js";
import { frameBox, focusPoint } from "../core/frame.js";
import { glyph } from "../../../ui/icon.js";
import { tEntity, tEntityField, tPhrase } from "../../../i18n.js";

const GROUPS = [
  { id: "thermal", label: "Power plants", types: ["nuclear", "coal_plant", "gas_plant", "geothermal"] },
  { id: "water", label: "Hydro", types: ["hydro", "pumped_storage"] },
  { id: "renew", label: "Wind & solar", types: ["wind", "solar"] },
];

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const res = app.data.resources;
  if (!res) {
    el.innerHTML = `<p class="adv-empty pad">${esc(tPhrase("resources.json is not built, so there is nothing to show here."))}</p>`;
    return {};
  }
  const types = res.types;
  const typeById = new Map(types.map((t) => [t.id, t]));
  const items = res.items.map((it, i) => ({ ...it, name: tPhrase(it.name), idx: i, key: String(i) }));
  const nat = res.summary?.national || {};
  const isMW = (t) => typeById.get(t)?.unit === "MW";
  const mwTypes = types.filter((t) => t.unit === "MW");
  const states = app.data.states || [];
  const stateIdx = new Map(states.map((s, i) => [s.abbr, i]));
  const typeName = (id) => tEntityField("resource", id, "name", typeById.get(id)?.name || id);
  const siteCount = (n) => (n === 1 ? tPhrase("1 site") : tPhrase("{count} sites", { count: int(n) }));
  // Draw groups in GROUPS order, plus any type the groups do not list.
  const listed = new Set(GROUPS.flatMap((g) => g.types));
  const groups = GROUPS.map((g) => ({ ...g, types: g.types.filter((t) => typeById.has(t)) })).filter((g) => g.types.length);
  const extra = types.filter((t) => !listed.has(t.id)).map((t) => t.id);
  if (extra.length) groups.push({ id: "other", label: "Other", types: extra });

  const st = { on: new Set(types.map((t) => t.id)), min: 0, state: null };
  ctx.setShowResources(true);

  // --- headline -------------------------------------------------------------------------------------------------
  const totalMW = mwTypes.reduce((a, t) => a + (nat[t.id]?.value || 0), 0);
  const sites = mwTypes.reduce((a, t) => a + (nat[t.id]?.count || 0), 0);
  const mineralSites = types.filter((t) => t.category === "mineral").reduce((a, t) => a + (nat[t.id]?.count || 0), 0);
  const top = el.appendChild(document.createElement("div"));
  top.innerHTML = tiles([
    { label: tPhrase("Mapped power"), value: mw(totalMW), sub: siteCount(sites) },
    { label: tPhrase("Mineral sites"), value: int(mineralSites), sub: tPhrase("gems, graphite, mineral sands and phosphate") },
  ]) + `<p class="adv-callout">${esc(res.summary?.note ? tPhrase(res.summary.note) : tPhrase("Totals of the mapped sites only."))}</p>`;

  // --- national mix ---------------------------------------------------------------------------------------------
  const mixBody = section(el, { title: tPhrase("The national power mix"), kicker: tPhrase("Mapped power sites"), note: esc(tPhrase("Capacity of the power sites on the map, by type. Small plants are not mapped, so this is not the country's total generating capacity: it shows where the large sites are and what they run on.")) });
  const mixParts = mwTypes.map((t) => ({ key: t.id, label: typeName(t.id), value: nat[t.id]?.value || 0, color: t.color, text: mw(nat[t.id]?.value), icon: glyph(t, 14) })).sort((a, b) => b.value - a.value);
  const mixHover = (p) => {
    if (!p) { link.hover(null); bubbles.setSelected(null); return; }
    const set = new Set(visible().filter((it) => it.type === p.key).map((it) => it.idx));
    link.hover({ resources: set, dimOthers: true });
    bubbles.setSelected(new Set(visible().filter((it) => it.type === p.key).map((it) => it.key)));
  };
  const solo = (typeId) => {
    const only = st.on.size === 1 && st.on.has(typeId);
    st.on = only ? new Set(types.map((t) => t.id)) : new Set([typeId]);
    typeChips.set(st.on);
    apply();
  };
  shareBar(mixBody, { parts: mixParts, legend: false, onHover: mixHover, onClick: (p) => solo(p.key) });
  const mixBars = barList(mixBody, {
    rows: mixParts.map((p) => ({ ...p, sub: siteCount(nat[p.key]?.count || 0) })),
    onHover: mixHover, onClick: (p) => solo(p.key), ariaLabel: tPhrase("Mapped capacity by type"),
  });

  // --- filters --------------------------------------------------------------------------------------------------
  const fBody = section(el, { title: tPhrase("Filter the map"), note: esc(tPhrase("Toggle types (Alt-click to show only one). The map dims the terrain and draws each power site as a circle sized by its capacity.")) });
  const typeChips = chips(fBody, {
    label: tPhrase("Resource types"),
    items: groups.flatMap((g) => g.types.map((t) => {
      const ty = typeById.get(t);
      return { key: t, label: typeName(t), color: ty.color, icon: glyph(ty, 13), count: nat[t]?.count ?? null };
    })),
    onChange: (on) => { st.on = on; apply(); },
  });
  const quick = document.createElement("div");
  quick.className = "adv-row";
  quick.innerHTML = groups.map((g) => `<button type="button" class="adv-mini" data-g="${g.id}">${esc(tPhrase(g.label))}</button>`).join("") +
    `<button type="button" class="adv-mini" data-g="all">${esc(tPhrase("All"))}</button><button type="button" class="adv-mini" data-g="none">${esc(tPhrase("None"))}</button>`;
  fBody.appendChild(quick);
  quick.addEventListener("click", (e) => {
    const g = e.target.closest("[data-g]")?.dataset.g;
    if (!g) return;
    st.on = g === "all" ? new Set(types.map((t) => t.id)) : g === "none" ? new Set() : new Set(groups.find((x) => x.id === g).types);
    typeChips.set(st.on);
    apply();
  });
  const slider = document.createElement("div");
  slider.className = "adv-slider";
  slider.innerHTML = `<label><span>${esc(tPhrase("Minimum size"))}</span><input type="range" min="0" max="3000" step="100" value="0" aria-label="${esc(tPhrase("Minimum power-site capacity in MW"))}"><b>${esc(tPhrase("Any size"))}</b></label>
    <p class="adv-note adv-min-note" hidden>${esc(tPhrase("Sites that are not measured in MW are hidden while a minimum is set."))}</p>`;
  fBody.appendChild(slider);
  const range = slider.querySelector("input");
  range.addEventListener("input", () => {
    st.min = +range.value;
    slider.querySelector("b").textContent = st.min ? `≥ ${int(st.min)} MW` : tPhrase("Any size");
    slider.querySelector(".adv-min-note").hidden = !st.min;
    apply();
  });
  const stateChip = document.createElement("div");
  stateChip.className = "adv-row adv-filterbar";
  fBody.appendChild(stateChip);
  stateChip.addEventListener("click", (e) => { if (e.target.closest("[data-clear-state]")) setState(null); });
  const legendBox = document.createElement("div");
  fBody.appendChild(legendBox);

  // --- top sites ------------------------------------------------------------------------------------------------
  const tBody = section(el, { title: tPhrase("Sites"), note: esc(tPhrase("Every mapped site that passes the filters. Hover to find it on the map; click to fly there.")) });
  const sizeSort = (r) => (isMW(r.type) && fin(r.value) ? r.value : null);
  const table = createTable(tBody, {
    caption: tPhrase("Mapped resource sites"),
    search: tPhrase("Search sites, types and details"),
    searchText: (r) => `${r.name} ${r.state || ""} ${r.detail || ""} ${typeById.get(r.type)?.name || ""} ${typeName(r.type)}`,
    rank: true,
    columns: [
      { key: "name", label: tPhrase("Site"), align: "l", width: "minmax(0,1.7fr)", value: (r) => r.name, html: (r) => `<span class="ic">${glyph(typeById.get(r.type), 13)}</span>${esc(r.name)}` },
      { key: "type", label: tPhrase("Type"), align: "l", width: "minmax(0,1fr)", value: (r) => typeById.get(r.type)?.name, text: (r) => typeName(r.type) },
      { key: "state", label: tPhrase("Province"), align: "l", width: "64px", value: (r) => r.state, text: (r) => r.state || "–" },
      { key: "value", label: tPhrase("Size"), width: "minmax(0,.95fr)", value: sizeSort, text: (r) => sizeText(r), title: tPhrase("Sort by capacity (MW; other units sort last)") },
    ],
    rows: [],
    sort: { key: "value", dir: "desc" },
    maxHeight: 300,
    onHover: (r) => {
      link.hover(r ? { resources: new Set([r.idx]), dimOthers: true, label: r.name } : null);
      bubbles.setHot(r ? r.key : null);
    },
    onClick: (r) => flyTo(r),
  });
  function sizeText(r) {
    const t = typeById.get(r.type);
    if (!fin(r.value)) return "–";
    if (t?.unit === "MW") return mw(r.value);
    return fmtValue("float", r.value);
  }
  function flyTo(r) {
    focusPoint(app, r.x, r.y, Math.min(app.cam.maxScale, Math.max(app.cam.scale, (app.cam.fitScale || 1) * 3.2)));
  }

  // --- per state ------------------------------------------------------------------------------------------------
  const sBody = section(el, { title: tPhrase("Power by province"), note: esc(tPhrase("Mapped capacity per province, by type. Click a province to filter everything to it; click it again to clear.")) });
  const stateRows = states
    .map((s, i) => ({ key: s.abbr, label: tEntity("state", s.abbr, s.name), idx: i, parts: s.energy?.by_type || {}, total: s.energy?.total || 0, text: mw(s.energy?.total) }))
    .filter((r) => r.total > 0)
    .sort((a, b) => b.total - a.total);
  const stacks = stackedBars(sBody, {
    rows: stateRows, keys: mwTypes.map((t) => ({ key: t.id, label: typeName(t.id), color: t.color })), fmt: (v) => mw(v),
    ariaLabel: tPhrase("Mapped power capacity by province"),
    onHover: (x) => {
      if (!x) return link.hover(null);
      const sIdx = x.row.idx;
      const set = x.part ? new Set(items.filter((it) => it.state === x.row.key && it.type === x.part).map((it) => it.idx)) : undefined;
      link.hover({ states: new Set([sIdx]), resources: set, dimOthers: true, label: x.part ? `${x.row.label}: ${typeName(x.part)}` : x.row.label });
    },
    onClick: (x) => setState(st.state === x.row.key ? null : x.row.key, true),
  });
  const noPower = states.filter((s) => !(s.energy?.total > 0)).map((s) => s.abbr);
  if (noPower.length) sBody.insertAdjacentHTML("beforeend", `<p class="adv-note">${esc(tPhrase("No mapped power site: {places}.", { places: noPower.join(", ") }))}</p>`);

  // --- explainer ------------------------------------------------------------------------------------------------
  const eBody = section(el, { title: tPhrase("What the symbols mean"), note: esc(tPhrase("Each resource type, how it is measured, and where the data comes from.")) });
  eBody.innerHTML = groups.map((g) => `<h4 class="adv-h4">${esc(tPhrase(g.label))}</h4>${g.types.map((t) => {
    const ty = typeById.get(t);
    const s = nat[t] || {};
    const src = data.source(ty.source);
    const total = !fin(s.value) ? "" : ty.unit === "MW" ? mw(s.value) : ty.unit === "estates" ? tPhrase("{count} estates", { count: count3(s.value) }) : `${count3(s.value)} ${tPhrase(ty.unit)}`;
    const meta = [tPhrase("{count} mapped", { count: int(s.count || 0) }), total, tPhrase("measured in {unit}", { unit: tPhrase(ty.unit) })].filter(Boolean).join(" · ");
    const source = src ? `<span class="src">${esc(tPhrase("Source: {source}", { source: `${tEntityField("source", src.id, "title", src.title)} (${src.vintage || src.publisher})` }))}</span>` : "";
    return `<div class="adv-explain" style="--cc:${esc(ty.color)}"><span class="ic">${glyph(ty, 22)}</span><div>
      <b>${esc(typeName(t))}</b> <span class="sub">${esc(meta)}</span>
      <p>${esc(tPhrase(ty.description))}</p>${source}</div></div>`;
  }).join("")}`).join("");

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["ceb_osm", "osm_pbf"], [
    esc(tPhrase("Power figures cover CEB stations (nameplate MW) and OpenStreetMap plants of 15 MW or more. Rooftop solar and mini-hydro are not included, so totals are not provincial or national capacity.")),
    esc(tPhrase("Capacity is nameplate capacity (MW), not how much electricity a site produces in a year.")),
    esc(tPhrase("Only power sites are measured in MW. Other sites use different units, which cannot be added to MW.")),
  ]));

  // --- map ------------------------------------------------------------------------------------------------------
  const bubbles = ctx.bubbles("sites", {
    rMax: 24,
    tip: (b) => {
      const it = b.it;
      return `<b>${esc(it.name)}</b><br>${esc(typeName(it.type))} · <b>${esc(mw(it.value))}</b>${it.state ? ` · ${esc(it.state)}` : ""}${it.detail ? `<br><span class="sub">${esc(tPhrase(it.detail))}</span>` : ""}`;
    },
    onHover: (b) => table.setHot(b ? b.key : null),
    onClick: (b) => { table.setHot(b.key); flyTo(b.it); },
  });

  function visible() {
    return items.filter((it) => st.on.has(it.type) && (!st.min || (isMW(it.type) && fin(it.value) && it.value >= st.min)) && (!st.state || it.state === st.state));
  }

  function setState(abbr, fly = false) {
    st.state = abbr;
    stacks.setSelected(abbr);
    apply();
    if (abbr && fly) {
      const b = app.highlightBounds({ states: new Set([stateIdx.get(abbr)]) });
      if (b) frameBox(app, b, { pad: 30, maxScale: 2.6 });
    }
  }

  function apply() {
    const typesOn = st.min ? new Set([...st.on].filter(isMW)) : st.on;
    const all = typesOn.size === types.length && !st.min;
    ctx.setResourceFilter(all ? null : { types: new Set(typesOn), minValue: st.min || undefined });
    const vis = visible();
    table.setRows(vis);
    const mwVis = vis.filter((it) => isMW(it.type) && fin(it.value));
    const vMax = Math.max(1, ...items.filter((it) => isMW(it.type) && fin(it.value)).map((it) => it.value));
    bubbles.set(mwVis.map((it) => ({ key: it.key, x: it.x, y: it.y, value: it.value, color: typeById.get(it.type).color, it })), { vMax });
    const sIdx = st.state ? stateIdx.get(st.state) : null;
    link.base({ dimOthers: true, states: sIdx != null ? new Set([sIdx]) : undefined });
    stateChip.innerHTML = st.state
      ? `<span class="adv-fchip">${tPhrase("Province: {name}", { name: `<b>${esc(tEntity("state", st.state, states[sIdx]?.name || st.state))}</b>` })} · ${esc(siteCount(vis.length))}<button type="button" data-clear-state aria-label="${esc(tPhrase("Clear the province filter"))}">✕</button></span>`
      : "";
    const r = (v) => 24 * Math.sqrt(v / vMax);
    legendBox.innerHTML = sizeLegend([250, 1000, 4000].filter((v) => v <= vMax * 1.2), r, (v) => `${int(v)} MW`, tPhrase("Circle area = capacity"));
    mixBars.setSelected(st.on.size === 1 ? [...st.on][0] : null);
  }
  apply();

  return {
    onMapHover(h) {
      if (h.resource) {
        const it = items[res.items.indexOf(h.resource)];
        if (it) table.setHot(it.key);
      }
    },
    onEscape() {
      if (st.state) { setState(null); return true; }
      return false;
    },
    destroy() {},
  };
}
