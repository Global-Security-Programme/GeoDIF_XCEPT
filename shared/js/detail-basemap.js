// ------------------------------------------------------------------
// Detailed basemap, shared by all maps
//
// The Natural Earth countries file (1:50m) is too rough when zoomed in:
// coastlines become straight lines and ports end up "in the sea". So this
// script replaces its land, borders and city names with OpenStreetMap data
// from OpenFreeMap (free, no API key), at every zoom: one basemap throughout,
// no switch from Natural Earth to OpenStreetMap while zooming.
// Wetlands, rivers, roads and smaller towns are added as you zoom in.
//
// Use, once a map has loaded:   addDetailBasemap(map, COLORS.ocean);
// Other colours for one map:     addDetailBasemap(map, COLORS.ocean, { land: COLORS.land });
// With regions as thin lines:    addDetailBasemap(map, COLORS.ocean, { regions: true });
//   (admin level 1: departamentos, provinces, states...; used on maps 2-5,
//    while the globe, map 1, shows them only as part of its relief, see below)
// With mountains and sea depth:  addDetailBasemap(map, COLORS.ocean, { relief: true });
//   (used on map 1 only: shaded mountains, a sea that gets darker with depth, city dots,
//    faint regions, and rivers and roads from further out; off unless asked for)
// ------------------------------------------------------------------
(function () {
  // Basemap colours (light blue land, as in the Esri maps)
  const DEFAULT = {
    land:    "#90aad8",
    wetland: "#7f98c6",
    road:    "rgba(255, 255, 255, 0.6)",
    border:  "#ffffff",   // national borders (admin level 0): white, as in the Esri maps
    region:  "#dfe0dd",   // regions (admin level 1): light warm grey, as in the Esri maps
                          // (the globes, map 1, pass their own pink border: border: COLORS.border)
    text:    "#4a5a78",
    halo:    "rgba(255, 255, 255, 0.5)"
  };

  // Relief colours (map 1)
  const RELIEF = {
    shadow:    "#0d1a18",                      // mountain sides away from the light
    highlight: "#a9c2b4",                      // mountain sides facing the light
    strength:  0.6,                            // 0 = flat, 1 = strongest shading
    // Land, by metres above sea level: lowlands keep the map's land colour, highlands get a stone tint
    land: [0, "rgba(120, 116, 92, 0)", 1500, "rgba(120, 116, 92, 0.25)", 4500, "rgba(190, 188, 172, 0.4)"],
    // Sea, by metres of depth. Clear above -60 m, so the coast itself is always OpenStreetMap's
    shallow: "#27487a",
    sea: [-8000, "#071630", -5000, "#0e2546", -3500, "#143159", -2000, "#1b3c69",
          -200, "rgba(39, 72, 122, 1)", -60, "rgba(39, 72, 122, 0)"],
    river:  "#4a78ad",
    region: "rgba(220, 225, 220, 0.28)"
  };

  const TILES_URL   = "https://tiles.openfreemap.org/planet";
  const ATTRIBUTION = '<a href="https://openfreemap.org">OpenFreeMap</a> © <a href="https://www.openmaptiles.org/">OpenMapTiles</a> ' +
                      'Data from <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>';

  // Heights and sea depths: Terrain Tiles (Mapzen / Joerd), free on AWS Open Data, no API key.
  // Each pixel's colour stores a height in metres ("terrarium" encoding).
  const TERRAIN_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png";
  const TERRAIN_ATTRIBUTION = 'Relief: <a href="https://github.com/tilezen/joerd/blob/master/docs/attribution.md">Terrain Tiles</a> ' +
                              '(Mapzen, USGS, NOAA and others)';

  // A small white dot with a dark edge, drawn here so no image file is needed
  function cityDot() {
    const c = document.createElement("canvas");
    c.width = c.height = 14;
    const g = c.getContext("2d");
    g.beginPath(); g.arc(7, 7, 4.6, 0, 2 * Math.PI);
    g.fillStyle = "#ffffff"; g.fill();
    g.lineWidth = 1.6; g.strokeStyle = "#1b2b2a"; g.stroke();
    return g.getImageData(0, 0, 14, 14);
  }

  window.addDetailBasemap = function (map, oceanColor, options = {}) {
    const { regions = false, relief = false, ...colors } = options;   // "regions" turns the admin-1 lines on, "relief" the mountains and sea depth; the rest are colours
    const has = id => !!map.getLayer(id);
    const DETAIL = { ...DEFAULT, ...colors };   // default colours, unless the map gives its own

    // I. Hide the Natural Earth land and borders: OpenStreetMap is used at every zoom.
    //    The background becomes the land colour; the sea is drawn on top of it.
    map.setPaintProperty("ocean", "background-color", DETAIL.land);
    if (has("land"))    map.setLayoutProperty("land", "visibility", "none");
    if (has("borders")) map.setLayoutProperty("borders", "visibility", "none");

    //    Natural Earth city names are hidden too: OpenStreetMap names are used at every zoom.
    //    (Natural Earth country and sea names stay: they are just labels, with no shapes.)
    if (has("city-labels")) map.setLayoutProperty("city-labels", "visibility", "none");
    if (has("city-dots"))   map.setLayoutProperty("city-dots", "visibility", "none");

    // II. Add the OpenStreetMap layers, under the country names
    map.addSource("osm", { type: "vector", url: TILES_URL, attribution: ATTRIBUTION });
    const before = has("country-labels") ? "country-labels" : undefined;
    const add = layer => map.addLayer({ source: "osm", ...layer }, before);

    // Mountains (relief only): a height tint and shading on the land, under everything else
    if (relief) {
      map.addSource("terrain", { type: "raster-dem", tiles: [TERRAIN_URL], encoding: "terrarium",
                                 tileSize: 256, maxzoom: 12, attribution: TERRAIN_ATTRIBUTION });
      add({ id: "relief-land", type: "color-relief", source: "terrain",
            paint: { "color-relief-color": ["interpolate", ["linear"], ["elevation"], ...RELIEF.land] } });
      add({ id: "relief-shade", type: "hillshade", source: "terrain",
            paint: { "hillshade-method": "igor",                // soft shading, flat land keeps its colour
                     "hillshade-exaggeration": RELIEF.strength,
                     "hillshade-shadow-color": RELIEF.shadow,
                     "hillshade-highlight-color": RELIEF.highlight,
                     "hillshade-accent-color": RELIEF.shadow } });
    }

    add({ id: "osm-wetland", type: "fill", "source-layer": "landcover", minzoom: 5,
          filter: ["==", ["get", "class"], "wetland"],
          paint: { "fill-color": DETAIL.wetland, "fill-opacity": 0.7 } });

    // Sea and lakes, with a coastline that gets more detailed as you zoom in
    add({ id: "osm-water", type: "fill", "source-layer": "water",
          paint: { "fill-color": relief ? RELIEF.shallow : oceanColor } });

    // Sea depth (relief only): darker as the sea gets deeper, on top of the OpenStreetMap sea
    if (relief) {
      add({ id: "relief-sea", type: "color-relief", source: "terrain",
            paint: { "color-relief-color": ["interpolate", ["linear"], ["elevation"], ...RELIEF.sea] } });
    }

    add({ id: "osm-rivers", type: "line", "source-layer": "waterway", minzoom: relief ? 3 : 7,
          filter: ["==", ["get", "class"], "river"],
          paint: { "line-color": relief ? RELIEF.river : oceanColor,
                   "line-width": relief ? ["interpolate", ["linear"], ["zoom"], 3, 0.4, 7, 1, 12, 2.4]
                                        : ["interpolate", ["linear"], ["zoom"], 7, 0.5, 12, 2] } });

    add({ id: "osm-roads", type: "line", "source-layer": "transportation", minzoom: relief ? 5 : 7,
          filter: ["match", ["get", "class"], ["motorway", "trunk", "primary", "secondary"], true, false],
          paint: { "line-color": DETAIL.road,
                   "line-width": ["interpolate", ["linear"], ["zoom"], 7, 0.4, 13, 1.5] } });

    // Regions (OpenStreetMap admin level 4: Colombia's departamentos, Chile's regiones,
    // Brazil's and Mexico's states...), thin and light, under the national borders.
    // Land borders only (no sea limits), as for the countries.
    if (regions || relief) {
      add({ id: "osm-regions", type: "line", "source-layer": "boundary",
            filter: ["all", ["==", ["get", "admin_level"], 4], ["==", ["get", "maritime"], 0]],
            layout: { "line-join": "round" },
            paint: { "line-color": relief ? RELIEF.region : DETAIL.region,
                     "line-width": relief ? ["interpolate", ["linear"], ["zoom"], 3, 0.4, 6, 0.8, 10, 1.2]
                                          : ["interpolate", ["linear"], ["zoom"], 3, 0.5, 6, 1.1, 10, 1.5] } });
    }

    // National borders: a crisp line, a little thicker than the regions
    add({ id: "osm-borders", type: "line", "source-layer": "boundary",
          filter: ["all", ["==", ["get", "admin_level"], 2], ["==", ["get", "maritime"], 0]],
          layout: { "line-join": "round" },
          paint: { "line-color": DETAIL.border,
                   "line-width": ["interpolate", ["linear"], ["zoom"], 2, 0.9, 6, 1.4, 10, 2.0] } });

    // Place names at every zoom: cities first, towns from zoom 5, villages from zoom 8
    // (with relief, each name has a dot beside it; the name takes whichever side is free)
    if (relief && !map.hasImage("city-dot")) map.addImage("city-dot", cityDot(), { pixelRatio: 2 });
    const dots = relief ? { "icon-image": "city-dot", "text-variable-anchor": ["left", "right", "top", "bottom"],
                            "text-radial-offset": 0.45, "text-justify": "auto" } : {};
    add({ id: "osm-places", type: "symbol", "source-layer": "place",
          filter: ["any", ["==", ["get", "class"], "city"],
                          ["all", ["==", ["get", "class"], "town"],    [">=", ["zoom"], 5]],
                          ["all", ["==", ["get", "class"], "village"], [">=", ["zoom"], 8]]],
          layout: { "text-field": ["coalesce", ["get", "name:latin"], ["get", "name"]],
                    "text-font": ["LiberationSans-Regular"],                  // font stored in the repo
                    "text-size": ["match", ["get", "class"], "city", 13, "town", 12, 11],
                    "symbol-sort-key": ["coalesce", ["get", "rank"], 99],     // bigger places first
                    ...dots },
          paint: { "text-color": DETAIL.text, "text-halo-color": DETAIL.halo, "text-halo-width": 1 } });

    // III. The white outline of the focus countries (globe maps) goes on top of the
    //      OpenStreetMap sea, so the coast is outlined too. It is kept at every zoom:
    //      the outline file is detailed (dissolved from the admin units), not Natural Earth.
    if (has("focus-outline")) map.moveLayer("focus-outline", before);
    //      Sea names likewise go above the OpenStreetMap sea, so they are not hidden under it.
    if (has("sea-labels"))    map.moveLayer("sea-labels", before);
  };
})();
