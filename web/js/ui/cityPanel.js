import { css } from "../color.js";
import { esc } from "../format.js";
import { t, tEntity, tPhrase } from "../i18n.js";
import { isCapital } from "../world.js";
import { flagImg, cityMedia, heroBannerHtml } from "../media.js";
import { yieldGrid, amenities, industries, gdpRow, popLine, growthSpan, showPanel, hidePanel } from "./infoPanel.js";

/**
 * ctx: {w, nation, onClose, onPedia, onState(stateIndex)}
 */
export function openCityPanel(city, ctx) {
  const { w, nation } = ctx;
  const n = nation.nation;
  const owner = city.cell != null ? w.raw.owner[city.cell] : -1;
  const col = css(w.stateColor[owner] || [190, 190, 190]);
  const cityName = tEntity("city", city.id, city.name);

  // The city's provinces as links to their province panels (with authentic provincial flag).
  const states = (city.states || [])
    .map((abbr) => ({ abbr, i: w.raw.states.findIndex((s) => s.abbr === abbr) }))
    .map(({ abbr, i }) => {
      const provName = i >= 0 ? tEntity("state", w.raw.states[i].fips || abbr, w.raw.states[i].name) : abbr;
      return i >= 0 && ctx.onState
        ? `<button class="chip chip-flag" data-state="${i}" title="${esc(t("panel.openProvinceTitle", { name: provName }))}">${flagImg(abbr, { cls: "lk-flag lk-flag-xs" })}<span>${esc(abbr)}</span></button>`
        : `<span class="chip chip-flag">${flagImg(abbr, { cls: "lk-flag lk-flag-xs" })}<span>${esc(abbr)}</span></span>`;
    })
    .join("");

  const growth = growthSpan(city, n);
  const primaryProv = (city.states || [])[0] || "";
  const heroHtml = heroBannerHtml(cityMedia(city), {
    flag: isCapital(city) ? flagImg("LK", { cls: "lk-flag lk-flag-lg", alt: t("panel.flagOfSriLanka") }) : flagImg(primaryProv, { cls: "lk-flag lk-flag-lg" }),
    badge: isCapital(city) ? t("panel.capital") : primaryProv,
  });
  const gdpSuffix = nation.gdp_vintage ? t("panel.gdpSuffix", { gdpVintage: esc(nation.gdp_vintage) }) : "";

  showPanel({
    kind: "city",
    stripe: col,
    heroHtml,
    title: cityName,
    titleHtml: `${isCapital(city) ? `<span class="cap" title="${esc(t("panel.capitalTitle"))}">★</span> ` : ""}${esc(cityName)}`,
    sub: `${esc(tPhrase(city.full || ""))}${states ? `<div class="chips">${states}</div>` : ""}`,
    headExtra: popLine(city, growth),
    sections: [
      { title: esc(t("panel.yields")), html: `<div class="yield-grid">${yieldGrid(nation, city.yields)}</div>` },
      { title: esc(t("panel.amenitiesHousing")), html: amenities(city, n) + gdpRow(city) },
      { title: esc(t("panel.districtsWork")), html: industries(city, nation) },
    ],
    foot: t("panel.cityFoot", { vintage: esc(nation.vintage), gdp: gdpSuffix }),
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      panel.querySelectorAll("[data-state]").forEach((b) => (b.onclick = () => ctx.onState(+b.dataset.state)));
    },
  });
}

export const closeCityPanel = hidePanel;
