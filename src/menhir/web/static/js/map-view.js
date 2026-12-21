import * as maplibregl from "/static/vendor/maplibre-gl-6.23.0/maplibre-gl.mjs";
import { message } from "./messages.js";
import {
  PLACE_LAYER_IDS,
  belongsToVisibleGroups,
  createMapStyle,
  createPlaceFilter,
} from "./map-style.js";

const EDGE_MARGIN_DEGREES = 0.05;

maplibregl.addProtocol("pmtiles", new pmtiles.Protocol().tile);

export function showMap(container, mapProject, visibleGroups) {
  const { south, west, north, east } = mapProject.bounding_box;
  const tilesUrl = `${location.origin}/api/maps/${mapProject.id}/map.pmtiles`;
  const map = new maplibregl.Map({
    container,
    style: createMapStyle(tilesUrl, visibleGroups),
    bounds: [west, south, east, north],
    maxBounds: [
      west - EDGE_MARGIN_DEGREES,
      south - EDGE_MARGIN_DEGREES,
      east + EDGE_MARGIN_DEGREES,
      north + EDGE_MARGIN_DEGREES,
    ],
    maxZoom: 19,
    dragRotate: false,
    pitchWithRotate: false,
    attributionControl: { compact: false },
    locale: {
      "NavigationControl.ZoomIn": message("map.zoom_in"),
      "NavigationControl.ZoomOut": message("map.zoom_out"),
      "AttributionControl.ToggleAttribution": message("map.attribution"),
    },
  });
  map.touchZoomRotate.disableRotation();
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "bottom-right");
  map.addControl(new maplibregl.ScaleControl({ maxWidth: 160 }));
  return map;
}

export function setVisibleGroups(map, visibleGroups) {
  // The style can only be changed after it loads.
  if (!map.isStyleLoaded()) {
    map.once("idle", () => setVisibleGroups(map, visibleGroups));
    return;
  }
  for (const layer of map.getStyle().layers) {
    const visibility = belongsToVisibleGroups(layer, visibleGroups) ? "visible" : "none";
    map.setLayoutProperty(layer.id, "visibility", visibility);
  }
  for (const layerId of PLACE_LAYER_IDS) {
    map.setFilter(layerId, createPlaceFilter(visibleGroups));
  }
}
