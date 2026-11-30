/* CSV export — kept separate so it can be unit-tested under Node.
 *
 * Files are built in the browser from data already loaded, so the
 * buttons work behind Flask and on the static site alike.
 *
 * Each file carries a commented header describing the source, the
 * datum and the processing, so a downloaded series stays interpretable
 * once it has left the site.
 */

(function (root) {
  "use strict";

  function escapeCell(value) {
    if (value === null || value === undefined) return "";
    const text = String(value);
    return /[",\n]/.test(text) ? '"' + text.replace(/"/g, '""') + '"' : text;
  }

  /* Header lines (prefixed with #), column names, then rows. */
  function toCSV(columns, rows, meta) {
    const lines = (meta || []).map((line) => "# " + line);
    lines.push(columns.join(","));
    rows.forEach((row) => lines.push(row.map(escapeCell).join(",")));
    return lines.join("\n") + "\n";
  }

  function stamp(date) {
    return (date || new Date()).toISOString().slice(0, 10);
  }

  function slug(text) {
    return String(text).toLowerCase().replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "");
  }

  // ── SWOT water levels ────────────────────────────────────

  function wseRows(data) {
    const rows = [];
    (data.sites || []).forEach((site) => {
      (site.series || []).forEach((r) => {
        rows.push([site.name, site.lon, site.lat, r.date, r.wse, r.n_valid, r.granule]);
      });
    });
    return rows;
  }

  function wseMetadata(data) {
    const metadata = {
      snapshot_utc: data.generated_at || null, demo: Boolean(data.demo),
      product: "NASA/CNES SWOT L2 HR Raster", datum: data.datum_label || null,
      extraction_settings: data.extraction || null,
      aggregation: "One window mean per retained raster and site, before any daily aggregation.",
      pixel_count: "Finite WSE values in an accepted window. Blank for historical rows without counts.",
      source_granule: "Original raster filename when retained. Use it to identify the input product and resolution.",
      legacy_settings: data.extraction ? null : "Per-run settings not recorded. See the published reference method.",
      method: "https://ktle-observatory.org/#me-swot",
      citation: "https://ktle-observatory.org/#data",
      sites: (data.sites || []).map(({name, lon, lat, datum_offset}) => ({
        name, longitude: lon, latitude: lat, datum_offset_m: datum_offset ?? null
      }))
    };
    return {name: "ktle_water_levels_" + stamp() + ".json",
            mime: "application/json", text: JSON.stringify(metadata, null, 2)};
  }

  function wseCSV(data) {
    const meta = [
      "Kati Thanda-Lake Eyre observatory - water surface elevation",
      "Source: SWOT L2 HR Raster (NASA/CNES), " + (data.datum_label || "WSE (m)"),
      data.extraction ? "Extraction settings: " + JSON.stringify(data.extraction)
        : "Legacy series: per-run settings unavailable. Observatory reference method: 13x13 pixel mean, centre-pixel wse_qual 0-2.",
      "Aggregation: one window mean per retained raster and site. Timestamps can repeat.",
      "Valid pixels: count contributing to each mean; blank when unavailable in historical records.",
      "At least one usable pixel is needed for a mean. Rejected or unavailable observations have no row.",
      "Processing and citation: https://ktle-observatory.org/#me-swot and https://ktle-observatory.org/#data",
      "Data snapshot: " + (data.generated_at || "unrecorded"),
      "Generated: " + new Date().toISOString(),
    ];
    for (const site of data.sites || []) meta.push(site.name + " datum offset (m): " + (site.datum_offset ?? "unrecorded"));
    if (data.demo) meta.push("WARNING: synthetic demonstration data");
    return {
      name: `ktle_water_levels_${stamp()}.csv`,
      text: toCSV(["site", "longitude", "latitude", "date_utc", "wse_m", "valid_pixels", "source_granule"],
                  wseRows(data), meta),
    };
  }

  // ── BOM weather ──────────────────────────────────────────

  const WEATHER_COLUMNS = ["station", "latitude", "longitude", "date_utc",
                           "wind_dir", "wind_dir_deg", "wind_speed_kmh",
                           "gust_kmh", "air_temp_c", "relative_humidity_pct",
                           "pressure_hpa", "rain_since_9am_mm"];

  function weatherRows(wx) {
    const rows = [];
    (wx.stations || []).forEach((st) => {
      (st.history || []).forEach((r) => {
        rows.push([st.name, st.lat, st.lon, r.utc, r.wind_dir, r.wind_dir_deg,
                   r.wind_spd_kmh, r.gust_kmh, r.air_temp, r.rel_hum,
                   r.press_hpa, r.rain_since_9am]);
      });
    });
    return rows;
  }

  function weatherCSV(wx) {
    const meta = [
      "Kati Thanda-Lake Eyre observatory - weather observations",
      "Source: Australian Bureau of Meteorology",
      "Wind speed is a ten-minute mean; dates are UTC (YYYYMMDDhhmmss)",
      "Generated: " + new Date().toISOString(),
    ];
    if (wx.demo) meta.push("WARNING: synthetic demonstration data");
    if (wx.stale) meta.push("WARNING: some stations were unreachable; "
      + "their last known reading is included");
    return {
      name: `ktle_weather_${stamp()}.csv`,
      text: toCSV(WEATHER_COLUMNS, weatherRows(wx), meta),
    };
  }

  // ── Lake surface area ────────────────────────────────────

  const AREA_CITATION =
    "Method: Rai, A.K., Cohen, T.J., Armon, M. & Marx, S.K. (2026). "
    + "Volumetric analysis of a playa lake using SWOT data: an improved "
    + "understanding of the inflows to Kati Thanda-Lake Eyre. "
    + "Journal of Hydrology 676, 135652. "
    + "https://doi.org/10.1016/j.jhydrol.2026.135652";

  function areaRows(area) {
    return (area.series || []).map((r) => [
      r.date, r.area_km2, r.uncert_km2, r.coverage,
      r.partial ? "partial" : "full", r.n_scenes]);
  }

  function areaCSV(area) {
    const meta = [
      "Kati Thanda-Lake Eyre observatory - surface water area",
      "Source: SWOT L2 HR Raster (NASA/CNES)",
      AREA_CITATION,
    ];
    if (area.note) meta.push("Note: " + area.note);
    meta.push("Rows flagged 'partial' come from a pass covering only part "
      + "of the lake and understate the area");
    meta.push("Generated: " + new Date().toISOString());
    return {
      name: `ktle_water_area_${stamp()}.csv`,
      text: toCSV(["date", "area_km2", "uncertainty_km2", "coverage_fraction",
                   "pass_coverage", "n_scenes"], areaRows(area), meta),
    };
  }

  // ── Seasonal rainfall over the basin ─────────────────────
  //
  // Un fichier de contexte climatique sert surtout a etre repris dans
  // une figure, des annees plus tard : l'en-tete porte donc la
  // definition des saisons et la ponderation, sans quoi les colonnes
  // ne veulent plus rien dire.

  const SEASONS_COLUMNS = ["year", "warm_mm", "cool_mm", "total_mm",
                           "warm_months", "cool_months", "complete"];

  function seasonsRows(sea) {
    return (sea.series || []).map((r) => [
      r.year, r.warm_mm, r.cool_mm, r.total_mm,
      r.warm_months, r.cool_months, r.complete ? "yes" : "no"]);
  }

  function seasonsCSV(sea) {
    const n = sea.norms || {}, p = sea.period || {};
    const meta = [
      "Kati Thanda-Lake Eyre observatory - seasonal rainfall over the Lake Eyre Basin",
      "Source: " + (sea.source || "SILO monthly rainfall grids, Queensland Government"),
      "Licence: " + (sea.licence || "CC BY 4.0") + " - " + (sea.url || ""),
      "Basin average in mm, weighted by the cosine of latitude; "
        + "basin outline: " + ((sea.basin || {}).outline || "unknown"),
      "Warm season: October to March, labelled by the year of its October "
        + "(the 1974 warm season runs Oct 1974 - Mar 1975)",
      "Cool season: April to September of the labelled year",
      "Rows with complete=no are missing months and their totals understate the season",
    ];
    if (n.total_mm) {
      meta.push(`Long-term mean over complete years ${n.from}-${n.to}: `
        + `${n.total_mm} mm/year (warm ${n.warm_mm} mm, cool ${n.cool_mm} mm)`);
    }
    if (sea.sparse_before && p.first < sea.sparse_before) {
      meta.push(`Caution: before ${sea.sparse_before} rain gauges in the basin `
        + "were very sparse and these grids interpolate over long distances");
    }
    if (sea.demo) meta.push("WARNING: synthetic demonstration data");
    (sea.warnings || []).forEach((w) => meta.push("Note: " + w));
    meta.push("Generated: " + new Date().toISOString());
    return {
      name: `ktle_basin_seasons_${stamp()}.csv`,
      text: toCSV(SEASONS_COLUMNS, seasonsRows(sea), meta),
    };
  }

  // ── Model layer ──────────────────────────────────────────

  function layerMeta(d, scenario) {
    const meta = [
      "Kati Thanda-Lake Eyre observatory - Delft3D model output",
      `Field: ${d.label}${d.units ? " (" + d.units + ")" : ""}`,
      "Model: Delft3D-FLOW / SWAN, steady state",
      "Coordinates are WGS84 decimal degrees",
    ];
    meta.push("Collection export: " + (d.collectionDate || "unversioned"));
    meta.push("Data and citation: https://ktle-observatory.org/#data");
    for (const axis of d.axes || []) {
      const index = axis.values?.[axis.index] ?? (axis.index + 1);
      meta.push(axis.kind + ": " + index + " of " + (axis.total || axis.size));
    }
    if (!(d.axes || []).some(axis => axis.kind === "time")) meta.push("Time: steady-state field");
    if (scenario) {
      meta.push("Scenario: " + scenario.key);
      const p = scenario.params || {};
      meta.push(`Parameters: wind ${p.wind_speed} m/s from ${p.wind_dir} deg, `
        + `water level ${p.wlvl} m, salinity ${p.salinity} g/L`);
    }
    meta.push("Generated: " + new Date().toISOString());
    return meta;
  }

  /* The grid is exported when the field values are available; the
   * static site only holds a pre-rendered image, so the arrows — which
   * also carry direction — are exported instead. */
  function layerCSV(d, scenario) {
    const base = `ktle_${slug(d.layer || d.label)}`
      + (scenario ? "_" + slug(scenario.key) : "");

    if (d.z && d.lat && d.lon) {
      const rows = [];
      d.z.forEach((row, iy) => row.forEach((value, ix) => {
        if (value === null || value === undefined) return;
        rows.push([d.lon[ix], d.lat[iy], value]);
      }));
      return {
        name: `${base}_grid.csv`,
        text: toCSV(["longitude", "latitude", "value"], rows,
                    layerMeta(d, scenario).concat(
                      "Rows are grid points where the lake is wet")),
      };
    }

    const a = (d.arrows || {});
    const rows = (a.lat || []).map((lat, i) =>
      [a.lon[i], lat, a.bearing[i], a.value[i]]);
    return {
      name: `${base}_arrows.csv`,
      text: toCSV(["longitude", "latitude", "bearing_deg", "value"], rows,
                  layerMeta(d, scenario).concat(
                    "Bearing is the true direction the vector points towards")),
    };
  }

  // ── Trigger a download from a string ─────────────────────

  function save(file) {
    // The BOM keeps Excel from mangling non-ASCII characters.
    const blob = new Blob([file.mime ? file.text : "\ufeff" + file.text],
                          { type: file.mime || "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = file.name;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  const api = { wseMetadata, toCSV, escapeCell, wseCSV, weatherCSV, areaCSV, seasonsCSV,
                layerCSV, wseRows, weatherRows, areaRows, seasonsRows,
                WEATHER_COLUMNS, SEASONS_COLUMNS, AREA_CITATION, slug, save };

  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    root.Download = api;
  }
})(typeof self !== "undefined" ? self : this);
