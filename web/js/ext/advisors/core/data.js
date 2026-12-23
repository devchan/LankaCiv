// The advisors' data model: three "levels" (states, metros, counties) of rows with typed fields, plus the links
// between rows and the hex map (row → highlight, cell → row). Built once from app.data (counties.json optional).
//
//   level = {id, label, rows: [row], fields: [field], field(key), value(row, key),
//            highlight(rows, opts) → app.state.highlight, rowAtCell(cell) → row | null, focus(row), byKey: Map}
//   row   = {key, name, sub, level, ref, v: {fieldKey: value}}
//   field = {key, label, format, unit, higher_is, source, description, lens?, group, derived?}
import { fin, ratio } from "./util.js";
import { t, tEntity, tEntityField, tPhrase } from "../../../i18n.js";
import { frameBox } from "./frame.js";

// District column → the map lens that shows the same measure. Some counties.json keys are historical names for another
// measure (its label and description are right): foreign_born = tourism sites, commute = power MW, homeownership = tea &
// paddy share, uninsured = elevation, mhlth = flood risk, loneliness = transport links, veterans = heritage sites,
// veterans_pct = urban share, armed_forces = military bases.
const COUNTY_LENS = {
  density: "density", income: "income", poverty: "poverty", foreign_born: "tourism", bachelors: "bachelors", broadband: "broadband",
  commute: "power_grid", homeownership: "tea_paddy", uninsured: "elevation", faith: "faith", faith_tradition: "faith_tradition",
  amenities: "amenities", mhlth: "disasters", loneliness: "transport", disasters: "disasters",
};
// Not offered as columns: ids, and median_age (only a national figure exists, so every district holds the same value).
const HIDDEN = new Set(["cbsa", "geoid", "cell", "median_age"]);
// District measures we can roll up to provinces and cities as population-weighted means.
const ROLLUP = ["density", "poverty", "foreign_born", "bachelors", "broadband", "homeownership", "uninsured", "faith", "amenities"];
// Rolled-up means that only approximate the area's true value (a mean of rates or of an index).
const APPROX = new Set(["foreign_born", "homeownership", "uninsured", "faith", "amenities"]);
// District counts, capacities and shares of the national total: these add up.
const SUMS = ["commute", "veterans", "armed_forces", "armed_forces_pct"];
// The field definitions and the views still name the sources of the US original; these are the ones used here.
const SOURCE_ALIAS = {
  acs_1yr: "dcs_est", acs_5yr: "dcs_est", pep_population: "dcs_est", bea_gdp: "worldbank_lka", census_gazetteer: "gadm_lka_1",
  nlcd: "osm_pbf", eia_860m: "ceb_osm", bls_qcew: "dcs_est", mirta: "osm_pbf",
};
const LAND_KEYS = ["forest", "crop", "pasture", "grass", "shrub", "wetland", "developed"];
export const LAND_LABEL = {
  forest: "Forest & Rainforest", crop: "Paddy & Cropland", pasture: "Tea & Plantations", grass: "Patana Grassland", shrub: "Dry Zone Scrub", wetland: "Lagoon & Wetland", developed: "Urban & Built-up",
};
export const LAND_COLOR = {
  forest: "#3f7a3a", crop: "#d2c457", pasture: "#93b852", grass: "#b9b06a", shrub: "#c9a874", wetland: "#4f9a86", developed: "#9a8f9e",
};
export { LAND_KEYS };

export function buildData(app) {
  const { cities = [], states = [], nation = {}, counties, resources, sources = [] } = app.data;
  const w = app.w;
  const grid = w.grid;
  const owner = w.raw.owner;
  const countyOf = w.raw.county || [];
  const n = grid.size;

  // --- cell indexes ---------------------------------------------------------------------------------------------
  const stateCells = new Map();
  const countyCells = new Map();
  for (let i = 0; i < n; i++) {
    const o = owner[i];
    if (!(o >= 0)) continue;
    if (!stateCells.has(o)) stateCells.set(o, []);
    stateCells.get(o).push(i);
    const c = countyOf[i];
    if (c >= 0) {
      if (!countyCells.has(c)) countyCells.set(c, []);
      countyCells.get(c).push(i);
    }
  }
  // cell → metro: footprints, smaller metros first so a bigger metro's majority wins; then every city's own cell.
  const cellMetro = new Map();
  for (let k = cities.length - 1; k >= 0; k--) for (const cell of cities[k].footprint || []) cellMetro.set(cell, cities[k]);
  for (const c of cities) if (c.cell != null) cellMetro.set(c.cell, c);

  const srcTitle = new Map(sources.map((s) => [s.id, s]));
  const nat = nation.nation || {};
  const vintage = tPhrase(nation.vintage || "World Bank / DCS Est.");
  const countyVintage = tPhrase(counties?.vintage || "Sri Lanka Districts (2024)");

  // --- fields ---------------------------------------------------------------------------------------------------
  const F = (key, label, format, o = {}) => makeField(key, label, format, { group: "Economy", ...o });
  const econFields = (src) => [
    F("population", "Population", "int", { unit: "people", source: src, group: "People", description: tPhrase("Residents ({vintage}).", { vintage }), lens: "density" }),
    F("growth", "Growth", "signed", { unit: "population change", higher_is: "neutral", source: "pep_population", group: "People", description: tPhrase("Population change {years} (DCS / World Bank estimates).", { years: (nat.growth_years || []).join("–") }) }),
    F("gdp", "GDP", "money", { unit: "USD per year", source: "bea_gdp", description: tPhrase("{vintage}: GDP in current USD.", { vintage: tPhrase(nation.gdp_vintage || "World Bank / CBSL") }) }),
    F("gdp_pc", "GDP per person", "usd", { unit: "USD per resident", higher_is: "good", source: "bea_gdp", description: tPhrase("GDP ÷ residents (World Bank / CBSL estimates).") }),
    F("median_income", "Income", "usd", { unit: "median household income", higher_is: "good", source: src, group: "Prosperity", description: tPhrase("Median household income ({vintage}).", { vintage }), lens: "income" }),
    F("median_rent", "Rent", "usd", { unit: "median gross rent / month", source: src, group: "Prosperity", description: tPhrase("Median gross rent per month ({vintage}).", { vintage }) }),
    F("home_value", "Home value", "usd", { unit: "median home value", source: src, group: "Prosperity", description: tPhrase("Median value of owner-occupied homes ({vintage}).", { vintage }), lens: "home" }),
    F("affordability", "Home value ÷ income", "ratio", { unit: "years of income", higher_is: "bad", group: "Prosperity", description: tPhrase("Median home value ÷ median household income: how many years of income a typical home costs."), derived: true }),
    F("rent_burden", "Rent ÷ income", "pct", { unit: "median rent × 12 ÷ median income", higher_is: "bad", source: src, group: "Prosperity", description: tPhrase("Median rent × 12 ÷ median household income (a ratio of medians, not the share of renters who are burdened).") }),
    F("unemployment", "Unemployment", "pct", { unit: "unemployed ÷ labour force", higher_is: "bad", source: src, group: "Prosperity", description: tPhrase("Unemployed ÷ civilian labour force ({vintage}).", { vintage }) }),
    F("employed", "Employed", "int", { unit: "employed residents", source: src, description: tPhrase("Employed residents, where they live ({vintage}).", { vintage }) }),
    ...(nation.yields || []).filter((y) => y.unit !== "usd").map((y) => {
      const name = tEntityField("yield", y.key, "name", y.label);
      return F(`y_${y.key}`, tPhrase("{name} workers", { name }), "int", { short: name, unit: "workers", source: src, group: "Yields", description: tEntityField("yield", y.key, "description", y.description) });
    }),
  ];
  const rollupFields = () => counties ? [...ROLLUP.map((k) => {
    const f = counties.fields.find((x) => x.key === k);
    if (!f) return null;
    const approx = APPROX.has(k);
    return F(k, f.label, f.format, {
      approx,
      unit: f.unit, higher_is: f.higher_is, source: f.source || "acs_5yr", group: groupOf(k), lens: COUNTY_LENS[k],
      description: k === "density" ? tPhrase("Residents ÷ land area, summed over member districts ({vintage}).", { vintage: countyVintage })
        : tPhrase(approx ? "{what}. Rolled up from districts as a population-weighted mean (an approximation: not the area's own figure)."
          : "{what}. Rolled up from districts as a population-weighted mean.", { what: tPhrase(f.description) }),
      derived: true,
    });
  }), ...SUMS.map((k) => {
    const f = counties.fields.find((x) => x.key === k);
    return f ? F(k, f.label, f.format, { unit: f.unit, source: f.source, group: groupOf(k), lens: COUNTY_LENS[k], description: tPhrase("{what}. Summed over member districts ({vintage}).", { what: tPhrase(f.description), vintage: countyVintage }), derived: true }) : null;
  })].filter(Boolean) : [];

  // --- roll-ups from counties -------------------------------------------------------------------------------------
  const roll = { states: new Map(), metros: new Map() };
  const cRows = [];
  if (counties) {
    const col = Object.fromEntries(counties.columns.map((k, j) => [k, j]));
    counties.rows.forEach((r, i) => cRows.push({ r, i }));
    const add = (map, key, r) => {
      if (key == null) return;
      let a = map.get(key);
      if (!a) map.set(key, (a = { pop: 0, land: 0, s: {}, wt: {}, n: {} }));
      const pop = r[col.population];
      if (fin(pop)) a.pop += pop;
      if (fin(r[col.land_km2])) a.land += r[col.land_km2];
      for (const k of ROLLUP) {
        if (k === "density") continue;
        const v = r[col[k]];
        if (fin(v) && fin(pop) && pop > 0) {
          a.s[k] = (a.s[k] || 0) + v * pop;
          a.wt[k] = (a.wt[k] || 0) + pop;
        }
      }
      for (const k of SUMS) if (fin(r[col[k]])) a.n[k] = (a.n[k] || 0) + r[col[k]];
    };
    for (const { r } of cRows) {
      add(roll.states, r[col.state], r);
      add(roll.metros, r[col.cbsa], r);
    }
  }
  const rolled = (map, key) => {
    const a = map.get(key);
    const out = {};
    if (!a) return out;
    out.density = a.land > 0 ? a.pop / a.land : null;
    out.land_km2 = a.land || null;
    for (const k of ROLLUP) if (k !== "density") out[k] = a.wt[k] ? a.s[k] / a.wt[k] : null;
    for (const k of SUMS) out[k] = a.n[k] ?? null;
    return out;
  };

  const econValues = (o) => ({
    population: o.population ?? null,
    growth: o.growth ?? null,
    gdp: o.gdp ?? o.yields?.gold ?? null,
    gdp_pc: ratio(o.gdp ?? o.yields?.gold, o.population),
    median_income: o.median_income ?? null,
    median_rent: o.median_rent ?? null,
    home_value: o.home_value ?? null,
    affordability: ratio(o.home_value, o.median_income),
    rent_burden: o.rent_burden ?? null,
    unemployment: o.unemployment ?? null,
    employed: o.employed ?? null,
    ...Object.fromEntries((nation.yields || []).filter((y) => y.unit !== "usd").map((y) => [`y_${y.key}`, o.yields?.[y.key] ?? null])),
  });

  // --- resources by place ---------------------------------------------------------------------------------------
  const items = resources?.items || [];
  const typeById = new Map((resources?.types || []).map((t) => [t.id, t]));
  const mwByMetro = new Map();
  items.forEach((it) => {
    if (typeById.get(it.type)?.unit !== "MW" || !fin(it.value) || !it.cbsa) return;
    mwByMetro.set(it.cbsa, (mwByMetro.get(it.cbsa) || 0) + it.value);
  });

  // --- states ---------------------------------------------------------------------------------------------------
  const stateRows = (Array.isArray(states) ? states : []).map((s, idx) => {
    const sName = tEntity("state", s.fips || s.abbr, s.name);
    return {
      key: s.abbr, name: sName, sub: s.abbr, level: "states", ref: idx,
      v: {
        name: sName, abbr: s.abbr, ...econValues(s), ...rolled(roll.states, s.abbr),
        ...Object.fromEntries(LAND_KEYS.map((k) => [`land_${k}`, s.land?.[k] ?? null])),
        energy_mw: s.energy ? s.energy.total : null,
      },
    };
  });
  const landFields = LAND_KEYS.map((k) => F(`land_${k}`, LAND_LABEL[k], "pct", { unit: "share of land", source: "nlcd", group: "Land", description: tPhrase("{cover}: share of the land (mean over the area's hexes).", { cover: tPhrase(LAND_LABEL[k]) }), lens: k === "forest" ? "forest" : k === "developed" ? "developed" : null }));
  const energyField = F("energy_mw", "Mapped power", "mw", { unit: "MW of mapped sites", source: "eia_860m", group: "Energy", description: tPhrase("Capacity of the power sites mapped as resources (each type above its size threshold): not the total generating capacity.") });
  const states_ = makeLevel({
    id: "states", label: t("advisors.levelProvinces"),
    rows: stateRows,
    fields: [F("name", "Province", "text", { group: "Name" }), ...econFields("acs_1yr"), ...rollupFields(), F("land_km2", "Land area", "km2", { unit: "km²", source: "census_gazetteer", group: "Land", derived: true }), ...landFields, energyField],
    highlight: (rows) => ({ states: new Set(rows.map((r) => r.ref)) }),
    rowAtCell: (cell, byKey) => (owner[cell] >= 0 ? stateRows[owner[cell]] || null : null),
    focus: (row) => app.selectState(row.ref, { fly: true }),
    cellsOf: (row) => stateCells.get(row.ref) || [],
  });

  // --- metros ---------------------------------------------------------------------------------------------------
  const metroRows = cities.map((c) => {
    const cName = tEntity("city", c.id, c.name);
    return {
      key: c.id, name: cName, sub: (c.states || []).join("–"), level: "metros", ref: c,
      v: {
        name: cName, states: (c.states || []).join("–"), kind: c.metro === false ? tPhrase("Smaller city") : tPhrase("Large city"),
        ...econValues(c), ...rolled(roll.metros, c.id), energy_mw: mwByMetro.get(c.id) ?? 0,
      },
    };
  });
  const metroByCity = new Map(metroRows.map((r) => [r.ref, r]));
  const metros = makeLevel({
    id: "metros", label: t("advisors.levelCities"),
    rows: metroRows,
    fields: [F("name", "City", "text", { group: "Name" }), F("states", "Province", "text", { group: "Name" }), F("kind", "Type", "text", { group: "Name", description: tPhrase("Metropolitan or smaller urban area.") }), ...econFields("acs_1yr"), ...rollupFields(), F("land_km2", "Land area", "km2", { unit: "km²", source: "census_gazetteer", group: "Land", derived: true }), energyField],
    highlight: (rows, o = {}) => {
      const cells = new Set();
      for (const r of rows) for (const c of r.ref.footprint || [r.ref.cell]) cells.add(c);
      return { cells, cities: rows.length <= (o.ringMax ?? 30) ? new Set(rows.map((r) => r.key)) : undefined };
    },
    rowAtCell: (cell) => { const c = cellMetro.get(cell); return c ? metroByCity.get(c) : null; },
    focus: (row) => app.selectCity(row.ref, { fly: true }),
    cellsOf: (row) => row.ref.footprint || [row.ref.cell],
  });

  // --- counties ---------------------------------------------------------------------------------------------------
  let counties_ = null;
  if (counties) {
    const cols = counties.columns;
    const cityName = new Map(cities.map((c) => [c.id, tEntity("city", c.id, c.name)]));
    // counties.json carries the faith_tradition category id; tables and filters read better with its name.
    const tradName = new Map((app.lensById?.get("faith_tradition")?.categories || []).map((c) => [c.id, tEntityField("lensCategory", c.id, "name", c.name)]));
    const countyRows = cRows.map(({ r, i }) => {
      const v = {};
      cols.forEach((k, j) => (v[k] = r[j]));
      const dName = tEntity("county", v.geoid, shortCounty(v.name));
      v.metro = v.cbsa ? cityName.get(v.cbsa) || null : null;
      if (v.faith_tradition != null) v.faith_tradition = tradName.get(v.faith_tradition) || v.faith_tradition;
      return { key: v.geoid, name: dName, full: dName, sub: v.state, level: "counties", ref: i, v };
    });
    // counties.json rows follow world.json counties; map by geoid anyway in case they ever diverge.
    const worldIdx = new Map((w.raw.counties || []).map((c, k) => [c.geoid, k]));
    for (const row of countyRows) row.ref = worldIdx.get(row.key) ?? row.ref;
    const rowByWorld = new Map(countyRows.map((r) => [r.ref, r]));
    // Counties smaller than a hex own no cell: counties.json `cell` (the hex nearest the county's centre) stands in.
    const cellsOfRow = (r) => countyCells.get(r.ref) || (Number.isInteger(r.v.cell) ? [r.v.cell] : []);
    const fields = counties.fields.filter((f) => !HIDDEN.has(f.key)).map((f) => ({
      ...F(f.key, f.key === "name" ? "District" : f.label, f.format, { unit: f.unit, higher_is: f.higher_is, source: f.source, description: tPhrase(f.description), lens: COUNTY_LENS[f.key], group: groupOf(f.key) }),
    }));
    fields.splice(2, 0, F("metro", "City", "text", { group: "Name", description: tPhrase("The city area the district belongs to, if it is on the map.") }));
    counties_ = makeLevel({
      id: "counties", label: t("advisors.levelDistricts"),
      rows: countyRows, fields,
      highlight: (rows) => {
        const cells = new Set();
        for (const r of rows) for (const c of cellsOfRow(r)) cells.add(c);
        return { cells };
      },
      rowAtCell: (cell) => (countyOf[cell] >= 0 ? rowByWorld.get(countyOf[cell]) || null : null),
      focus: (row) => {
        let cells = cellsOfRow(row);
        // A county smaller than a hex owns no cell: frame its metro instead, or open its state.
        if (!cells.length && row.v.cbsa) cells = cities.find((c) => c.id === row.v.cbsa)?.footprint || [];
        if (!cells.length) return app.selectState(row.v.state, { fly: true });
        let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
        for (const c of cells) {
          const x = grid.cx(c), y = grid.cy(c);
          x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
        }
        const R = grid.R * 6;
        frameBox(app, { x0: x0 - R, y0: y0 - R, x1: x1 + R, y1: y1 + R }, { pad: 24, maxScale: 2.4 });
      },
      cellsOf: (row) => cellsOfRow(row),
    });
  }

  const countiesOffMap = counties_ ? counties_.rows.filter((r) => !counties_.cellsOf(r).length).length : 0; // no hex, not even a stand-in
  return {
    app, nation, nat, vintage, countyVintage, countiesOffMap,
    levels: { states: states_, metros, counties: counties_ },
    stateCells, countyCells, cellMetro, metroByCity,
    items, typeById,
    source: (id) => srcTitle.get(SOURCE_ALIAS[id] || id) || null,
  };
}

/** "Los Angeles County" → "Los Angeles Co.", "Orleans Parish" → "Orleans Par." (tables and chart labels). */
export function shortCounty(name) {
  return String(name || "").replace(/ County$/, " Co.").replace(/ Parish$/, " Par.");
}

const GROUPS = {
  Name: ["name", "state", "metro"], People: ["population", "density", "growth"], Prosperity: ["income", "home_value", "poverty"],
  Knowledge: ["bachelors", "broadband"], Land: ["forest", "crop", "pasture", "developed", "land_km2", "homeownership", "uninsured", "veterans_pct"],
  Energy: ["commute"], Transport: ["loneliness"], "Tourism & heritage": ["foreign_born", "veterans"], Faith: ["faith", "faith_tradition"],
  Wellbeing: ["amenities"], Hazards: ["mhlth", "disasters"], Military: ["armed_forces", "armed_forces_pct"],
};
const groupOf = (k) => Object.keys(GROUPS).find((g) => GROUPS[g].includes(k)) || "Other";

// Every column goes through here: label, unit and group are English in the code and the data files, and are translated
// once at this point (descriptions with figures in them are translated by the caller). approx marks the label with ≈.
function makeField(key, label, format, o) {
  return {
    key, label: tPhrase(label) + (o.approx ? " ≈" : ""), short: o.short || null, format, unit: o.unit ? tPhrase(o.unit) : null,
    higher_is: o.higher_is || "neutral", source: o.source || "", description: o.description || "", lens: o.lens || null,
    group: tPhrase(o.group), derived: !!o.derived,
  };
}

function makeLevel(def) {
  const fieldByKey = new Map(def.fields.map((f) => [f.key, f]));
  const byKey = new Map(def.rows.map((r) => [r.key, r]));
  return {
    ...def,
    byKey,
    field: (k) => fieldByKey.get(k) || null,
    value: (row, k) => row.v[k] ?? null,
    numericFields: () => def.fields.filter((f) => f.format !== "text"),
    /** Add fields after the fact (optional files that load on demand); a key already present is skipped. */
    addFields(list) {
      for (const f of list) {
        if (fieldByKey.has(f.key)) continue;
        def.fields.push(f);
        fieldByKey.set(f.key, f);
      }
    },
  };
}

// --- fields from files that load on demand ------------------------------------------------------------------------
// extendData(data, names) loads the named files (military, districts, citizens) through app.loadData and adds their
// columns to the levels once per data model. Missing files (null) add nothing. Returns the loaded files by name.
const F4 = (key, label, format, o = {}) => makeField(key, label, format, { group: "Other", ...o });

export async function extendData(data, names) {
  const app = data.app;
  const files = Object.fromEntries(await Promise.all(names.map(async (n) => [n, await app.loadData(n).catch(() => null)])));
  data.extended ??= new Set();
  for (const n of names) {
    if (data.extended.has(n) || !files[n]) continue;
    data.extended.add(n);
    try {
      if (n === "military") extendMilitary(data, files[n]);
      if (n === "districts") extendDistricts(data, files[n]);
      if (n === "citizens") extendCitizens(data, files[n]);
    } catch (err) {
      console.error(`advisors: could not add the ${n} columns`, err);
    }
  }
  return files;
}

function extendMilitary(data, mil) {
  const { states, metros } = data.levels;
  const instBy = (k) => {
    const m = new Map();
    for (const it of mil.installations || []) if (it[k]) m.set(it[k], (m.get(it[k]) || 0) + 1);
    return m;
  };
  const byState = instBy("state"), byMetro = instBy("cbsa");
  states.addFields([
    F4("mil_active", "Active-duty troops", "int", { unit: "people (illustrative)", group: "Military", description: tPhrase("The national total split by an assumed share per province. Not a published figure.") }),
    F4("mil_civilian", "Defense civilians", "int", { unit: "people (illustrative)", group: "Military", description: tPhrase("The national total split by an assumed share per province. Not a published figure.") }),
    F4("installations", "Installations", "int", { unit: "defense bases", source: "osm_pbf", group: "Military", description: tPhrase("Mapped Sri Lanka Armed Forces bases in the province.") }),
  ]);
  for (const r of states.rows) {
    const p = mil.states?.[r.key]?.personnel;
    Object.assign(r.v, { mil_active: p?.active?.total ?? null, mil_civilian: p?.civilian?.total ?? null, installations: byState.get(r.key) || 0 });
  }
  metros.addFields([
    F4("encampment", "Garrison", "text", { source: "osm_pbf", group: "Military", description: tPhrase("Cities hosting a major defence headquarters or naval dockyard; blank otherwise.") }),
    F4("installations", "Installations", "int", { unit: "defense bases", source: "osm_pbf", group: "Military", description: tPhrase("Mapped Sri Lanka Armed Forces bases in the city's area.") }),
  ]);
  for (const r of metros.rows) {
    const c = mil.cities?.[r.key];
    r.v.encampment = c ? tPhrase(c.tier === "fortress" ? "Fortress" : "Garrison") + (c.naval ? ` ${tPhrase("(naval)")}` : "") : null;
    r.v.installations = byMetro.get(r.key) || 0;
  }
}

function extendDistricts(data, d) {
  const { metros, counties } = data.levels;
  const cat = new Map((d.catalog || []).map((c) => [c.id, c]));
  const vintage = tPhrase(d.vintage || "Sri Lanka City Specializations (2024)");
  const zoneNames = (ids) => ids.map((id) => tEntityField("district", id, "name", cat.get(id)?.name || id)).join(", ") || null;
  const D = (key, label, format, o) => F4(key, label, format, { source: "osm_pbf", group: "Districts", ...o });
  const jobs = D("qcew_jobs", "Sector Jobs", "int", { unit: "workers", description: tPhrase("Estimated workforce ({vintage}).", { vintage }) });
  metros.addFields([
    D("city_type", "City type", "text", { description: tPhrase("The city's badge, named after its strongest specialised zone ({vintage}).", { vintage }) }),
    D("districts", "Districts", "text", { description: tPhrase("Specialised zones in the city (port, university, industry and so on), strongest first.") }),
    D("n_districts", "Number of districts", "int", { description: tPhrase("How many specialised zones the city has (up to 5).") }),
    jobs,
    D("qcew_pay", "Est. Annual Income", "usd", { unit: "USD per job per year", description: tPhrase("Estimated average annual pay per worker ({vintage}).", { vintage }) }),
    D("top_industry", "Most specialised industry", "text", { description: tPhrase("The industry with the highest location quotient in the city.") }),
    D("top_lq", "Its location quotient", "lq", { unit: "× the Sri Lanka share of jobs", description: tPhrase("How many times larger that industry's share of jobs is than its Sri Lanka share.") }),
  ]);
  for (const r of metros.rows) {
    const c = d.cities?.[r.key];
    const top = c?.top?.[0];
    Object.assign(r.v, {
      city_type: c?.badge ? tEntityField("district", c.badge.district, "badge", c.badge.label) : null,
      districts: c ? zoneNames((c.districts || []).map((x) => x.id)) : null,
      n_districts: c ? (c.districts || []).length : null,
      qcew_jobs: c?.emp ?? null, qcew_pay: c?.avg_pay ?? null,
      top_industry: top ? tPhrase(d.industries?.[top.naics]?.title || top.naics) : null,
      top_lq: top?.lq ?? null,
    });
  }
  if (counties && d.counties) {
    counties.addFields([
      D("districts", "Districts", "text", { description: tPhrase("Specialised zones in the district, strongest first. Modelled from OSM infrastructure and CBSL sector baselines.") }),
      jobs,
    ]);
    for (const r of counties.rows) {
      const c = d.counties[r.key];
      r.v.districts = c ? zoneNames((c.districts || []).map((x) => x[0])) : null;
      r.v.qcew_jobs = c?.emp ?? null;
    }
  }
}

// Citizens: a few telling shares of each city's people (the City View draws the whole mix as person icons). The column
// names come from citizens.json. Its age and birthplace shares are left out: they hold the same value for every city.
const CZ = {
  workforce: ["executive", "engineer", "healer", "service", "farmer", "builder", "maker"],
  commute: ["drove_alone", "transit", "walk", "home"],
  education: ["graduate"],
};
const CZ_GROUP = { workforce: "Citizens: work", commute: "Citizens: commute", education: "Citizens: education" };
function extendCitizens(data, cz) {
  const { metros } = data.levels;
  const vintage = tPhrase(cz.vintage || "Sri Lanka Labor Force Estimates (2024)");
  const label = new Map(Object.entries(cz.groups || {}).flatMap(([row, list]) => list.map((g) => [`${row}.${g.key}`, g.label])));
  const of = {
    workforce: tPhrase("Share of employed workers ({vintage}).", { vintage }), commute: tPhrase("Share of workers, by how they travel to work ({vintage}).", { vintage }),
    education: tPhrase("Share of adults aged 25 and over ({vintage}).", { vintage }),
  };
  const cols = Object.entries(CZ).flatMap(([row, keys]) => keys.map((key) => [row, key]));
  metros.addFields([
    ...cols.map(([row, key]) => F4(`cz_${key}`, label.get(`${row}.${key}`) || key, "pct", { source: "dcs_est", group: CZ_GROUP[row], description: of[row] })),
    F4("cz_degree", "Degree or higher", "pct", { source: "dcs_est", group: CZ_GROUP.education, description: of.education }),
    F4("cz_specialist", "Most over-represented citizen", "text", { source: "dcs_est", group: "Citizens", description: tPhrase("The occupation most over-represented against its Sri Lanka share (at least {ratio}×).", { ratio: cz.rule?.specialist_high ?? 1.35 }) }),
  ]);
  for (const r of metros.rows) {
    const c = cz.cities?.[r.key];
    for (const [row, key] of cols) r.v[`cz_${key}`] = c?.[row]?.shares?.[key] ?? null;
    r.v.cz_degree = c?.education?.bachelors_plus ?? null;
    const sp = (c?.specialists || []).find((x) => x.ratio >= 1);
    r.v.cz_specialist = sp ? `${tPhrase(label.get(`${sp.row}.${sp.key}`) || sp.key)} ×${sp.ratio.toFixed(1)}` : null;
  }
}

/** The highlight for a set of rows of one level, with defaults (gold outline, other land dimmed when asked). */
export function rowsHighlight(level, rows, opts = {}) {
  if (!level || !rows || !rows.length) return null;
  const one = rows.length === 1 ? rows[0] : null;
  const label = opts.label ?? (one ? (one.level === "states" ? one.name : `${one.full || one.name}${one.sub ? `, ${one.sub}` : ""}`) : "");
  return { ...level.highlight(rows, opts), dimOthers: !!opts.dim, color: opts.color, label };
}
