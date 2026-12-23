import { css } from "../color.js";
import { esc, popShort } from "../format.js";
import { t, tEntity, tPhrase } from "../i18n.js";
import { isCapital } from "../world.js";
import { flagImg, provinceMedia, heroBannerHtml } from "../media.js";
import { yieldGrid, amenities, industries, gdpRow, popLine, growthSpan, showPanel } from "./infoPanel.js";

/**
 * Opens the panel for state `idx` (index into world.json states / states.json).
 * ctx: {w, nation, states (states.json or null), cities, onClose, onPedia, onCity(city)}
 */
export function openStatePanel(idx, ctx) {
  const { w, nation } = ctx;
  const n = nation.nation;
  const geo = w.raw.states[idx] || {};
  // states.json is in the same order as world.json states; fall back to matching by fips.
  let st = ctx.states?.[idx];
  if (st && geo.fips && st.fips && st.fips !== geo.fips) st = ctx.states.find((s) => s.fips === geo.fips);
  st = st || { ...geo };
  const rawName = st.name || geo.name || t("panel.province");
  const abbr = st.abbr || geo.abbr || "";
  const name = tEntity("state", geo.fips || st.fips || abbr, rawName);
  const count = ctx.states?.length || w.raw.states.length;

  const cities = (ctx.cities || []).filter((c) => (c.states || []).includes(abbr)).slice(0, 8);
  const cityRows = cities.length
    ? `<div class="city-list">${cities
        .map((c) => {
          const cName = tEntity("city", c.id, c.name);
          const multi = (c.states || []).length > 1 ? `<span class="muted"> · ${esc(c.states.join("–"))}</span>` : "";
          return `<button class="city-row" data-city="${esc(c.id)}" title="${esc(tPhrase(c.full || cName))}">
            <span class="cr-name">${isCapital(c) ? "★ " : ""}${esc(cName)}${multi}</span>
            <span class="cr-pop">${popShort(c.population)}</span><span class="cr-go" aria-hidden="true">›</span></button>`;
        })
        .join("")}</div>`
    : `<p class="muted">${esc(t("panel.noCities"))}</p>`;

  const hasEcon = st.population != null || st.yields;
  const gdpSuffix = nation.gdp_vintage ? t("panel.gdpSuffix", { gdpVintage: esc(nation.gdp_vintage) }) : "";
  showPanel({
    kind: "state",
    stripe: css(w.stateColor[idx] || [190, 190, 190]),
    heroHtml: heroBannerHtml(provinceMedia(abbr), { flag: flagImg(abbr, { cls: "lk-flag lk-flag-lg", alt: t("panel.flagOf", { name }) }), badge: abbr }),
    title: name,
    titleHtml: `<span class="lk-title-row">${flagImg(abbr, { cls: "lk-flag lk-flag-inline", alt: t("panel.flagOf", { name }) })}<span>${esc(name)}</span></span>`,
    sub: `${esc(abbr)}${geo.fips ? ` · ${esc(t("panel.provinceNum", { fips: geo.fips }))}` : ""}`,
    headExtra: hasEcon ? popLine(st, growthSpan(st, n)) : "",
    sections: [
      st.yields && { title: esc(t("panel.yieldsRanked")), html: `<div class="yield-grid">${yieldGrid(nation, st.yields, st.ranks, count)}</div>` },
      hasEcon && { title: esc(t("panel.economyIndicators")), html: amenities(st, n) + gdpRow(st) },
      st.jobs && { title: esc(t("panel.topSectors")), html: industries(st, nation, 8) },
      { title: esc(t("panel.majorCities")), html: cityRows },
      !hasEcon && { title: esc(t("panel.data")), html: `<p class="muted">${esc(t("panel.noStatesData"))}</p>` },
    ],
    foot: t("panel.stateFoot", { vintage: esc(nation.vintage), gdp: gdpSuffix, count }),
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      panel.querySelectorAll("[data-city]").forEach((b) => {
        b.onclick = () => {
          const c = ctx.cities.find((x) => x.id === b.dataset.city);
          if (c) ctx.onCity(c);
        };
      });
    },
  });
}
