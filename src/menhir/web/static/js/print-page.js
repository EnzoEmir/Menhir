// Draws the map of one atlas sheet at a time, for the PDF. Driven by renderer.py.
import { Map, addProtocol } from "/static/vendor/maplibre-gl-6.23.0/maplibre-gl.mjs";
import { listPlaces, readSettings } from "./api.js";
import { sheetFrameFeatures } from "./atlas-frames.js";
import { CATEGORY_PINS } from "./place-categories.js";
import { createMapStyle, layerGroups } from "./map-style.js";
import { PATTERN_IDS, drawPattern } from "./print-patterns.js";
import { showPlaces } from "./places-layer.js";

const parameters = new URLSearchParams(location.search);
const mapId = Number(parameters.get("map"));

addProtocol("pmtiles", new pmtiles.Protocol().tile);

async function prepareMap() {
  const settings = await readSettings();
  const allGroups = [...layerGroups(), "places", ...Object.keys(CATEGORY_PINS)];
  const visibleGroups = new Set(
    allGroups.filter((group) => !settings.hidden_layer_groups.includes(group)),
  );
  const tilesUrl = `${location.origin}/api/maps/${mapId}/map.pmtiles`;
  const map = new Map({
    container: "print-map",
    style: createMapStyle(tilesUrl, visibleGroups, settings.print_style),
    interactive: false,
    attributionControl: false,
    // Labels must not be halfway through appearing when the sheet is captured.
    fadeDuration: 0,
    maxZoom: 22,
  });
  await map.once("load");
  for (const patternId of PATTERN_IDS) {
    const { pixels, pixelRatio } = drawPattern(patternId);
    map.addImage(patternId, pixels, { pixelRatio });
  }
  await showPlaces(map, await listPlaces(mapId));
  return map;
}

const mapReady = prepareMap();

window.menhirPrint = {
  // Resolves once the sheet is completely drawn.
  // frames: the sheets to outline on this one, for the index page.
  async showSheet({ south, west, north, east, widthMm, heightMm, frames }) {
    const map = await mapReady;
    const { outlines, numbers } = sheetFrameFeatures(frames);
    map.getSource("atlas-pages").setData(outlines);
    map.getSource("atlas-page-numbers").setData(numbers);
    const container = map.getContainer();
    container.style.width = `${widthMm}mm`;
    container.style.height = `${heightMm}mm`;
    map.resize();
    const drawn = map.once("idle");
    map.fitBounds([west, south, east, north], { duration: 0, padding: 0 });
    await drawn;
  },
};
