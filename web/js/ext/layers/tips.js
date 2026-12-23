// Hover tooltips for the map-art layers (HTML strings; every data value is escaped). Each says where the number comes
// from and the caveat that matters for it (FAF values are model estimates; bases have no published headcount; the
// trade arc is a drawing aid; curated landmarks are an editorial pick).
import { esc, compact, int, pct, currencyPrefix, convertUsd } from "../../format.js";
import { t, tEntity, tEntityField, tPhrase } from "../../i18n.js";
import { FORT_KINDS, fortKind, WONDER_KINDS } from "../../render/art/sites.js";
import { MODE_STYLE } from "../../render/art/improvements.js";
import { wonderMedia, flagImg } from "../../media.js";

const muted = (s) => `<span class="muted">${s}</span>`;
const num = (n, d = 1) => (n == null || !Number.isFinite(n) ? "–" : compact(n));
const sign = (x) => (x > 0 ? "+" : x < 0 ? "−" : "±");

function usd(n) {
  if (n == null || !Number.isFinite(n)) return "–";
  const v = convertUsd(n);
  const p = currencyPrefix();
  const a = Math.abs(v);
  if (a >= 1e12) return `${p}${(v / 1e12).toFixed(2)}T`;
  if (a >= 1e9) return `${p}${(v / 1e9).toFixed(a >= 1e10 ? 1 : 2)}B`;
  if (a >= 1e6) return `${p}${(v / 1e6).toFixed(1)}M`;
  return `${p}${int(v)}`;
}

const HUB_KEY = { L: "layers.hubL", M: "layers.hubM", S: "layers.hubS", N: "layers.hubN" };
const PORT_KEY = { coastal: "layers.portCoastal", great_lakes: "layers.portLagoon", inland: "layers.portInland" };

export const tips = {
  port(p, m) {
    const yr = p.year ?? "";
    const pType = PORT_KEY[p.type] ? t(PORT_KEY[p.type]) : t("layers.portCoastal");
    const lines = [
      `<b>${esc(tPhrase(p.name))}</b> ${muted(`${esc(pType)}, ${esc(p.state || "")}`)}`,
      `#${esc(p.rank)} · <b>${num(p.tons)}</b> t (${esc(yr)})`,
    ];
    if (p.foreign != null || p.domestic != null) lines.push(`${num(p.foreign)} · ${num(p.domestic)}`);
    if (p.imports != null || p.exports != null) lines.push(`${num(p.imports)} · ${num(p.exports)}`);
    lines.push(muted("SLPA / HIPG"));
    return lines.join("<br>");
  },
  airport(a) {
    const lines = [`<b>${esc(a.id)} · ${esc(tPhrase(a.name))}</b> ${muted(esc([a.city && tPhrase(a.city), a.state].filter(Boolean).join(", ")))}`];
    lines.push(a.hub ? esc(HUB_KEY[a.hub] ? t(HUB_KEY[a.hub]) : a.hub) : esc(t("layers.allCargo")));
    if (a.enplanements != null) {
      let ch = "";
      if (a.enplanements_prev > 0) {
        const r = a.enplanements / a.enplanements_prev - 1;
        ch = ` (${sign(r)}${Math.abs(r * 100).toFixed(1)}%)`;
      }
      lines.push(`<b>${num(a.enplanements)}</b> (${esc(a.year)})${ch}`);
    }
    if (a.cargo_tons != null) lines.push(`${num(a.cargo_tons)} t`);
    lines.push(muted("AASL"));
    return lines.join("<br>");
  },
  fort(f, m) {
    const comp = m.data.military?.components?.find((c) => c.id === f.component);
    const name = comp?.name || FORT_KINDS[fortKind(f.component)]?.name || t("layers.defenseSite");
    const tierKey = { major: "layers.tierMajor", base: "layers.tierBase", site: "layers.tierSite" }[f.tier];
    const tier = tierKey ? t(tierKey) : "";
    const lines = [
      `<b>${esc(tPhrase(f.name))}</b> ${muted(esc(f.state || ""))}`,
      `${esc(tPhrase(name))} · ${esc(tier)}`,
    ];
    if (f.area_km2 != null) lines.push(`${int(f.area_km2)} km²`);
    return lines.join("<br>");
  },
  range(r, m) {
    const comp = m.data.military?.components?.find((c) => c.id === r.component);
    return [
      `<b>${esc(r.name)}</b> ${muted(esc(r.state || ""))}`,
      `${esc(comp?.name || "")} · ${int(r.area_km2)} km²`,
    ].join("<br>");
  },
  wonder(x, m) {
    const k = WONDER_KINDS[x.kind] ? tPhrase(WONDER_KINDS[x.kind].name) : t("layers.wonders");
    const rule = m.data.wonders?.rules?.find((r) => r.id === x.rule);
    const mt = x.metrics || {};
    const wName = tEntityField("wonder", x.id, "name", x.name);
    const wSub = tEntityField("wonder", x.id, "sub", mt.note || "");
    const media = wonderMedia(x.id);
    const thumb = media ? `<div class="lk-tip-card"><img src="${esc(media.src)}" alt="${esc(wName)}" loading="eager"><span class="lk-tip-tag">${esc(k)}</span></div>` : "";
    const fl = x.state ? flagImg(x.state, { cls: "lk-flag lk-flag-xs" }) : "";
    const lines = [`${thumb}<div class="lk-tip-title">${fl}<b>${esc(wName)}</b> ${muted(esc([x.state].filter(Boolean).join("")))}</div>`];
    if (x.kind === "university") {
      lines.push(`${esc(k)} · #${esc(x.rank)}`);
      if (mt.rd_usd != null) lines.push(`R&amp;D ${usd(mt.rd_usd)} (FY${esc(mt.year)})`);
      if (mt.enrollment != null) lines.push(`${int(mt.enrollment)} (${esc(mt.enrollment_year)})`);
    } else if (x.curated) {
      lines.push(`${esc(k)}${mt.nhl_ref ? ` · ${esc(tPhrase(mt.nhl_ref))}` : ""}`);
      if (wSub) lines.push(esc(wSub));
      if (mt.designated) lines.push(`${esc(mt.designated)}`);
    } else {
      lines.push(`${esc(k)} · #${esc(x.rank)}`);
      if (mt.visits != null) lines.push(`<b>${num(mt.visits)}</b> (${esc(mt.year)})`);
      if (mt.area_km2 != null) lines.push(`${int(mt.area_km2)} km²`);
    }
    if (rule?.text) lines.push(muted(esc(tPhrase(rule.text))));
    return lines.join("<br>");
  },
  route(rt, m) {
    const r = rt.route;
    const tData = m.data.trade || {};
    const aName = rt.a ? tEntity("city", rt.a.id, rt.a.short || rt.a.name) : r.a;
    const bName = rt.b ? tEntity("city", rt.b.id, rt.b.short || rt.b.name) : r.b;
    const modes = Object.entries(r.modes || {}).filter(([, v]) => v >= 0.05).sort((p, q) => q[1] - p[1])
      .map(([k, v]) => `${esc(MODE_STYLE[k]?.label || k)} ${Math.round(v * 100)}%`).join(" · ");
    const com = tData.commodities?.[r.top_commodity];
    const lines = [
      `<b>${esc(aName)} ⇄ ${esc(bName)}</b> ${muted(esc(t("layers.tradeRoute", { rank: r.rank })))}`,
      `<b>${usd(r.value_musd * 1e6)}</b> · ${num(r.tons_k * 1e3)} t (${esc(tData.year ?? "")})`,
    ];
    if (modes) lines.push(modes);
    if (com) lines.push(esc(t("layers.topCommodity", { name: com })));
    return lines.join("<br>");
  },
};
