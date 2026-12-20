import * as maplibregl from "/static/vendor/maplibre-gl-6.23.0/maplibre-gl.mjs";
import { createMapStyle } from "./map-style.js";

const EDGE_MARGIN_DEGREES = 0.05;

maplibregl.addProtocol("pmtiles", new pmtiles.Protocol().tile);

export function showMap(container, mapProject) {
  const { south, west, north, east } = mapProject.bounding_box;
  const tilesUrl = `${location.origin}/api/maps/${mapProject.id}/map.pmtiles`;
  const map = new maplibregl.Map({
    container,
    style: createMapStyle(tilesUrl),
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
  });
  map.touchZoomRotate.disableRotation();
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }));
  map.addControl(new maplibregl.ScaleControl({ maxWidth: 160 }));
  return map;
}
