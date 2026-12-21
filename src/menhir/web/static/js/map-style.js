const ATTRIBUTION =
  '<a href="https://www.openmaptiles.org/" target="_blank">© OpenMapTiles</a> ' +
  '<a href="https://www.openstreetmap.org/copyright" target="_blank">© OpenStreetMap contributors</a>';

const COLORS = {
  land: "#edefeb",
  builtUpArea: "#e4e6e1",
  grass: "#dbe7d0",
  wood: "#c8dabb",
  water: "#a9cdd8",
  waterName: "#2f6173",
  building: "#d6d8d2",
  minorRoad: "#ffffff",
  minorRoadEdge: "#bfc4be",
  secondaryRoad: "#fbe9b7",
  primaryRoad: "#f7d071",
  mainRoadEdge: "#b98a2c",
  highway: "#eda824",
  highwayEdge: "#a3690b",
  path: "#9a8f7c",
  railway: "#868c88",
  metro: "#6b3fa0",
  boundary: "#8a5674",
  text: "#27312e",
  textHalo: "#f8f9f6",
};

const RAMP_WIDTH_RATIO = 0.55;
const TUNNEL_OPACITY = 0.45;

const IS_RAMP = ["==", ["get", "ramp"], 1];
const IS_METRO = ["==", ["get", "subclass"], "subway"];
const IS_TUNNEL = ["==", ["get", "brunnel"], "tunnel"];

const ALONG_LINE = { "symbol-placement": "line", "symbol-spacing": 300 };

const FOUND_PLACE_OPACITY = 0.55;
const NO_PINS = { type: "geojson", data: { type: "FeatureCollection", features: [] } };

export const PLACE_LAYER_IDS = ["place-pin", "place-name"];

const FONTS = {
  regular: ["Overpass"],
  medium: ["Overpass Medium"],
  bold: ["Overpass Bold"],
  italic: ["Overpass Italic"],
};

// From least to most important, because later layers are drawn on top.
const ROAD_CLASSES = [
  { name: "service", classes: ["service"], minzoom: 14, widths: { 14: 0.8, 18: 9 } },
  { name: "minor", classes: ["minor"], minzoom: 12, widths: { 12: 0.5, 14: 2, 18: 18 } },
  { name: "tertiary", classes: ["tertiary"], minzoom: 11, widths: { 11: 0.6, 14: 3.5, 18: 22 } },
  {
    name: "secondary",
    classes: ["secondary"],
    minzoom: 9,
    widths: { 9: 0.5, 14: 4, 18: 24 },
    fill: COLORS.secondaryRoad,
    edge: COLORS.mainRoadEdge,
  },
  {
    name: "primary",
    classes: ["primary"],
    minzoom: 8,
    widths: { 8: 0.6, 14: 4.5, 18: 27 },
    fill: COLORS.primaryRoad,
    edge: COLORS.mainRoadEdge,
  },
  {
    name: "highway",
    classes: ["motorway", "trunk"],
    minzoom: 5,
    widths: { 5: 0.5, 10: 1.8, 14: 5.5, 18: 30 },
    fill: COLORS.highway,
    edge: COLORS.highwayEdge,
  },
];

// A layer can belong to more than one group, and is only visible when all of them are on.
export function belongsToVisibleGroups(layer, visibleGroups) {
  const groups = layer.metadata?.groups ?? [];
  return groups.every((group) => visibleGroups.has(group));
}

// Places are filtered one by one, because their groups depend on what the person added.
export function createPlaceFilter(visibleGroups) {
  return ["in", ["get", "group"], ["literal", [...visibleGroups]]];
}

export function createMapStyle(tilesUrl, visibleGroups) {
  return {
    version: 8,
    sources: {
      city: { type: "vector", url: `pmtiles://${tilesUrl}`, attribution: ATTRIBUTION },
      places: NO_PINS,
      "found-places": NO_PINS,
      "atlas-pages": NO_PINS,
      "atlas-page-numbers": NO_PINS,
      "drawn-area": NO_PINS,
    },
    layers: createLayers(visibleGroups).map((layer) => ({
      ...layer,
      layout: {
        ...layer.layout,
        visibility: belongsToVisibleGroups(layer, visibleGroups) ? "visible" : "none",
      },
    })),
  };
}

function createLayers(visibleGroups) {
  return [
    { id: "land", type: "background", paint: { "background-color": COLORS.land } },
    builtUpAreaLayer(),
    ...inGroups(["green"], greenAreaLayers()),
    ...inGroups(["water"], waterLayers()),
    buildingLayer(),
    ...inGroups(["streets"], [
      pathLayer(),
      ...ROAD_CLASSES.map(roadTunnelLayer),
      ...ROAD_CLASSES.map(roadEdgeLayer),
      ...ROAD_CLASSES.map(roadFillLayer),
      railwayLayer(),
    ]),
    ...inGroups(["boundaries"], [boundaryLayer()]),
    ...inGroups(["metro"], metroLayers()),
    ...inGroups(["names", "water"], waterNameLayers()),
    ...inGroups(["names", "streets"], streetNameLayers()),
    ...inGroups(["names", "metro"], [metroStationNameLayer()]),
    ...inGroups(["names"], placeNameLayers()),
    ...pinLayers("place", "places").map((layer) => ({
      ...layer,
      filter: createPlaceFilter(visibleGroups),
    })),
    ...foundPlaceLayers(),
    ...atlasLayers(),
  ];
}

function inGroups(groups, layers) {
  return layers.map((layer) => ({ ...layer, metadata: { groups } }));
}

function cityLayer(id, type, sourceLayer, properties) {
  return { id, type, source: "city", "source-layer": sourceLayer, ...properties };
}

function hasClass(...classes) {
  return ["in", ["get", "class"], ["literal", classes]];
}

function widthByZoom(widths) {
  const stops = Object.entries(widths).flatMap(([zoom, width]) => [Number(zoom), width]);
  return ["interpolate", ["exponential", 1.5], ["zoom"], ...stops];
}

function builtUpAreaLayer() {
  return cityLayer("built-up-area", "fill", "landuse", {
    filter: hasClass("residential", "commercial", "industrial", "retail"),
    paint: { "fill-color": COLORS.builtUpArea },
  });
}

function greenAreaLayers() {
  return [
    cityLayer("grass", "fill", "landcover", {
      filter: hasClass("grass", "farmland", "wetland"),
      paint: { "fill-color": COLORS.grass },
    }),
    cityLayer("park", "fill", "park", {
      paint: { "fill-color": COLORS.wood, "fill-opacity": 0.5 },
    }),
    cityLayer("wood", "fill", "landcover", {
      filter: hasClass("wood"),
      paint: { "fill-color": COLORS.wood },
    }),
  ];
}

function waterLayers() {
  return [
    cityLayer("river", "line", "waterway", {
      filter: ["!", IS_TUNNEL],
      paint: {
        "line-color": COLORS.water,
        "line-width": widthByZoom({ 9: 0.5, 14: 2, 18: 8 }),
      },
    }),
    cityLayer("water", "fill", "water", {
      filter: ["!", IS_TUNNEL],
      paint: { "fill-color": COLORS.water },
    }),
  ];
}

function buildingLayer() {
  return cityLayer("building", "fill", "building", {
    minzoom: 14,
    paint: {
      "fill-color": COLORS.building,
      "fill-opacity": ["interpolate", ["linear"], ["zoom"], 14, 0, 15, 1],
    },
  });
}

function pathLayer() {
  return cityLayer("path", "line", "transportation", {
    minzoom: 15,
    filter: hasClass("path", "track"),
    paint: {
      "line-color": COLORS.path,
      "line-width": widthByZoom({ 15: 0.8, 18: 2 }),
      "line-dasharray": [3, 2],
    },
  });
}

function roadLayer(road, id, isVisible, paint, extraWidth = 0) {
  return cityLayer(id, "line", "transportation", {
    minzoom: road.minzoom,
    filter: ["all", hasClass(...road.classes), isVisible],
    layout: { "line-cap": "round", "line-join": "round" },
    paint: { ...paint, "line-width": roadWidth(road.widths, extraWidth) },
  });
}

function roadWidth(widths, extraWidth) {
  const stops = Object.entries(widths).flatMap(([zoom, width]) => [
    Number(zoom),
    ["case", IS_RAMP, width * RAMP_WIDTH_RATIO + extraWidth, width + extraWidth],
  ]);
  return ["interpolate", ["exponential", 1.5], ["zoom"], ...stops];
}

function roadTunnelLayer(road) {
  return roadLayer(road, `road-${road.name}-tunnel`, IS_TUNNEL, {
    "line-color": road.edge ?? COLORS.minorRoadEdge,
    "line-opacity": TUNNEL_OPACITY,
  });
}

function roadEdgeLayer(road) {
  const color = road.edge ?? COLORS.minorRoadEdge;
  return roadLayer(road, `road-${road.name}-edge`, ["!", IS_TUNNEL], { "line-color": color }, 1.4);
}

function roadFillLayer(road) {
  const color = road.fill ?? COLORS.minorRoad;
  return roadLayer(road, `road-${road.name}`, ["!", IS_TUNNEL], { "line-color": color });
}

function railwayLayer() {
  return cityLayer("railway", "line", "transportation", {
    filter: ["all", hasClass("rail", "transit"), ["!", IS_METRO]],
    paint: {
      "line-color": COLORS.railway,
      "line-width": widthByZoom({ 10: 0.8, 14: 1.6, 18: 4 }),
      "line-dasharray": [4, 2],
    },
  });
}

function metroLayers() {
  return [
    cityLayer("metro-line", "line", "transportation", {
      filter: ["all", hasClass("rail", "transit"), IS_METRO],
      paint: {
        "line-color": COLORS.metro,
        "line-width": widthByZoom({ 10: 1.5, 14: 2.5, 18: 5 }),
      },
    }),
    cityLayer("metro-station", "circle", "poi", {
      filter: ["all", hasClass("railway"), IS_METRO],
      paint: {
        "circle-color": COLORS.textHalo,
        "circle-stroke-color": COLORS.metro,
        "circle-radius": widthByZoom({ 12: 2.5, 16: 6 }),
        "circle-stroke-width": widthByZoom({ 12: 1.8, 16: 3.5 }),
      },
    }),
  ];
}

function boundaryLayer() {
  return cityLayer("boundary", "line", "boundary", {
    filter: ["<=", ["get", "admin_level"], 8],
    paint: {
      "line-color": COLORS.boundary,
      "line-width": widthByZoom({ 8: 0.8, 14: 1.8 }),
      "line-dasharray": [5, 2, 1, 2],
    },
  });
}

function nameLayer(id, sourceLayer, { font, size, color = COLORS.text, layout, ...properties }) {
  return cityLayer(id, "symbol", sourceLayer, {
    ...properties,
    layout: {
      "text-field": ["get", "name"],
      "text-font": font,
      "text-size": size,
      "text-max-width": 8,
      ...layout,
    },
    paint: {
      "text-color": color,
      "text-halo-color": COLORS.textHalo,
      "text-halo-width": 1.4,
    },
  });
}

function waterNameLayers() {
  return [
    nameLayer("water-name", "water_name", {
      font: FONTS.italic,
      size: 13,
      color: COLORS.waterName,
    }),
    nameLayer("river-name", "waterway", {
      minzoom: 13,
      font: FONTS.italic,
      size: 12,
      color: COLORS.waterName,
      layout: ALONG_LINE,
    }),
  ];
}

function streetNameLayers() {
  return [
    nameLayer("minor-road-name", "transportation_name", {
      minzoom: 14,
      filter: hasClass("minor", "service", "tertiary"),
      font: FONTS.regular,
      size: ["interpolate", ["linear"], ["zoom"], 14, 11, 18, 15],
      layout: ALONG_LINE,
    }),
    nameLayer("main-road-name", "transportation_name", {
      minzoom: 12,
      filter: hasClass("secondary", "primary", "trunk", "motorway"),
      font: FONTS.medium,
      size: ["interpolate", ["linear"], ["zoom"], 12, 11, 18, 16],
      layout: ALONG_LINE,
    }),
  ];
}

function metroStationNameLayer() {
  return nameLayer("metro-station-name", "poi", {
    minzoom: 13,
    filter: ["all", hasClass("railway"), IS_METRO],
    font: FONTS.medium,
    size: 12,
    color: COLORS.metro,
    layout: { "text-anchor": "left", "text-offset": [0.8, 0.1] },
  });
}

function placeNameLayers() {
  return [
    nameLayer("neighborhood-name", "place", {
      minzoom: 12,
      filter: hasClass("suburb", "quarter", "neighbourhood", "hamlet", "isolated_dwelling"),
      font: FONTS.medium,
      size: 13,
    }),
    nameLayer("city-name", "place", {
      maxzoom: 15,
      filter: hasClass("city", "town", "village"),
      font: FONTS.bold,
      size: [
        "interpolate",
        ["linear"],
        ["zoom"],
        8,
        ["match", ["get", "class"], "city", 16, 12],
        14,
        ["match", ["get", "class"], "city", 24, 17],
      ],
      layout: { "symbol-sort-key": ["get", "rank"] },
    }),
  ];
}

function foundPlaceLayers() {
  const opacity = ["case", ["get", "isSelected"], 1, FOUND_PLACE_OPACITY];
  const [pinLayer, foundNameLayer] = pinLayers("found-place", "found-places");
  return [
    { ...pinLayer, paint: { "icon-opacity": opacity } },
    { ...foundNameLayer, paint: { ...foundNameLayer.paint, "text-opacity": opacity } },
  ];
}

function atlasLayers() {
  const levelColor = ["match", ["get", "level"], "regional", COLORS.highwayEdge, COLORS.metro];
  return [
    {
      id: "atlas-page-outline",
      type: "line",
      source: "atlas-pages",
      paint: {
        "line-color": levelColor,
        "line-width": ["match", ["get", "level"], "regional", 3, 2],
      },
    },
    {
      id: "atlas-page-number",
      type: "symbol",
      source: "atlas-page-numbers",
      layout: {
        "text-field": ["get", "number"],
        "text-font": FONTS.bold,
        "text-size": ["match", ["get", "level"], "regional", 22, 16],
        "text-allow-overlap": true,
      },
      paint: {
        "text-color": levelColor,
        "text-halo-color": COLORS.textHalo,
        "text-halo-width": 2,
      },
    },
    {
      id: "drawn-area",
      type: "fill",
      source: "drawn-area",
      paint: { "fill-color": COLORS.metro, "fill-opacity": 0.15, "fill-outline-color": COLORS.metro },
    },
  ];
}

function pinLayers(idPrefix, source) {
  return [
    {
      id: `${idPrefix}-pin`,
      type: "symbol",
      source,
      layout: {
        "icon-image": ["get", "pin"],
        "icon-anchor": "bottom",
        "icon-allow-overlap": true,
        "icon-ignore-placement": true,
      },
    },
    {
      id: `${idPrefix}-name`,
      type: "symbol",
      source,
      minzoom: 11,
      layout: {
        "text-field": ["get", "name"],
        "text-font": FONTS.bold,
        "text-size": 14,
        "text-anchor": "top",
        "text-offset": [0, 0.3],
        "text-max-width": 9,
      },
      paint: {
        "text-color": COLORS.text,
        "text-halo-color": COLORS.textHalo,
        "text-halo-width": 2,
      },
    },
  ];
}
