import { esc, int, popShort, compact } from "../format.js";
import { t, tEntity, tEntityField, tPhrase } from "../i18n.js";
import { terrainName } from "../terrain.js";
import { formatLensValue } from "./lenses.js";
import { glyph } from "./icon.js";
import { FOREIGN } from "../world.js";

const el = () => document.getElementById("tooltip");

const nameOf = (table, id) => table.find((t) => t.id === id)?.name;

export function showCellTooltip(mx, my, w, i, lens, showResources = true) {
  const raw = w.raw;
  const lines = [];
  const city = w.cityByCell.get(i);
  if (city) {
    const cName = tEntity("city", city.id, city.name);
    lines.push(`<b>${esc(cName)}</b> <span class="muted">· ${esc(t("tooltip.popPeople", { pop: popShort(city.population) }))}</span>`);
  }

  const wt = w.water[i];
  if (wt) {
    const depth = raw.elev[i] < 0 ? ` <span class="muted">· ${esc(t("tooltip.deep", { depth: int(-raw.elev[i]) }))}</span>` : "";
    const wName = terrainName("water", wt, nameOf(w.tables.water, wt) || t("tooltip.water"));
    lines.push(`<b>${esc(wName)}</b>${depth}`);
  } else {
    const cover = w.cover[i] > 0 ? terrainName("cover", w.cover[i], nameOf(w.tables.cover, w.cover[i])) : null;
    const relief = w.relief[i] > 0 ? terrainName("relief", w.relief[i], nameOf(w.tables.relief, w.relief[i])) : null;
    const terrain = [cover, relief].filter(Boolean).join(" · ") || (relief ?? t("tooltip.land"));
    lines.push(`<b>${esc(terrain)}</b> <span class="muted">· ${esc(t("tooltip.elev", { elev: int(raw.elev[i]) }))}</span>`);
  }
  const o = raw.owner[i];
  if (o >= 0) {
    const ds = raw.ds_div && raw.ds_divisions && raw.ds_div[i] >= 0
      ? t("tooltip.dsSuffix", { name: raw.ds_divisions[raw.ds_div[i]].name })
      : "";
    const countyObj = raw.county[i] >= 0 ? raw.counties[raw.county[i]] : null;
    const county = countyObj ? tEntity("county", countyObj.geoid, countyObj.name) + ", " : "";
    const stObj = raw.states[o];
    const stName = tEntity("state", stObj.fips || stObj.abbr, stObj.name);
    lines.push(`${esc(ds)}${esc(county)}${esc(t("tooltip.provinceName", { name: stName }))}`);
    if (lens) {
      const lName = tEntityField("lens", lens.id, "name", lens.name);
      lines.push(`${glyph(lens, 13)} ${esc(lName)}: <b>${esc(formatLensValue(lens, lens.values[i]))}</b>`);
    }
  } else if (o === FOREIGN) {
    lines.push(`<span class="muted">${esc(t("tooltip.beyond"))}</span>`);
  }
  const res = showResources && w.resources?.byCell.get(i);
  if (res) {
    for (const it of res.slice(0, 4)) {
      const rt = w.resources.typeById.get(it.type);
      const rtName = tEntityField("resource", rt.id, "name", rt.name);
      const rtUnit = tEntityField("resource", rt.id, "unit", rt.unit || "");
      const num = it.value == null ? "" : Math.abs(it.value) < 1e6 ? int(it.value) : compact(it.value);
      const val = num ? ` · ${num}${rtUnit ? " " + esc(rtUnit) : ""}` : "";
      const kind = it.name && it.name !== rt.name ? ` <span class="muted">· ${esc(rtName)}${val}</span>` : `<span class="muted">${val}</span>`;
      lines.push(`<span style="color:${esc(rt.color || "#efe4c6")}">${glyph(rt, 13)}</span> ${esc(it.name ? tPhrase(it.name) : rtName)}${kind}`);
    }
    if (res.length > 4) lines.push(`<span class="muted">${esc(t("tooltip.moreResources", { count: res.length - 4 }))}</span>`);
  }
  if (city) lines.push(`<span class="muted">${esc(t("tooltip.clickCity"))}</span>`);
  else if (o >= 0) {
    const stObj = raw.states[o];
    const stName = tEntity("state", stObj.fips || stObj.abbr, stObj.name);
    lines.push(`<span class="muted">${esc(t("tooltip.clickState", { name: stName }))}</span>`);
  }
  show(mx, my, lines.join("<br>"));
}

/**
 * A tooltip with ready-made content: a string is HTML (escape any data yourself with format.js esc), {text} is
 * plain text. Used for registered static layers' tooltip(item).
 */
export function showHtmlTooltip(mx, my, content) {
  if (content == null || content === "") return hideTooltip();
  const html = typeof content === "string" ? content : esc(content.text ?? "");
  show(mx, my, html);
}

export function showCityTooltip(mx, my, city) {
  const cName = tEntity("city", city.id, city.name);
  show(mx, my, `<b>${esc(cName)}</b>${city.full && city.full !== city.name ? ` <span class="muted">${esc(tPhrase(city.full))}</span>` : ""}<br><span class="muted">${esc(t("tooltip.clickCity"))}</span>`);
}

function show(mx, my, html) {
  const t = el();
  t.innerHTML = html;
  t.hidden = false;
  const r = t.getBoundingClientRect();
  t.style.left = Math.max(4, Math.min(window.innerWidth - r.width - 8, mx + 16)) + "px";
  t.style.top = Math.max(4, Math.min(window.innerHeight - r.height - 8, my + 16)) + "px";
}

export function hideTooltip() {
  el().hidden = true;
}
