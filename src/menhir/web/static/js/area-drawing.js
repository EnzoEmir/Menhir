import { LngLatBounds } from "/static/vendor/maplibre-gl-6.23.0/maplibre-gl.mjs";

const NO_AREA = { type: "FeatureCollection", features: [] };

// The drawing in progress, or null.
let drawing = null;

// Lets the person drag a rectangle on the map. onFinished receives its bounds, or null if
// the drawing was cancelled with Escape.
export function startDrawingArea(map, onFinished) {
  stopDrawingArea(map);
  const canvas = map.getCanvasContainer();
  drawing = { map, onFinished, start: null };
  map.dragPan.disable();
  canvas.classList.add("drawing-area");

  drawing.onMouseDown = (event) => {
    drawing.start = event.lngLat;
  };
  drawing.onMouseMove = (event) => {
    if (drawing.start) {
      showArea(map, new LngLatBounds(drawing.start, drawing.start).extend(event.lngLat));
    }
  };
  drawing.onMouseUp = (event) => {
    if (!drawing.start) {
      return;
    }
    const bounds = new LngLatBounds(drawing.start, drawing.start).extend(event.lngLat);
    finish(bounds.getNorth() > bounds.getSouth() && bounds.getEast() > bounds.getWest() ? bounds : null);
  };
  drawing.onKeyDown = (event) => {
    if (event.key === "Escape") {
      finish(null);
    }
  };
  map.on("mousedown", drawing.onMouseDown);
  map.on("mousemove", drawing.onMouseMove);
  map.on("mouseup", drawing.onMouseUp);
  document.addEventListener("keydown", drawing.onKeyDown);
}

export function stopDrawingArea(map) {
  if (!drawing || drawing.map !== map) {
    return;
  }
  map.off("mousedown", drawing.onMouseDown);
  map.off("mousemove", drawing.onMouseMove);
  map.off("mouseup", drawing.onMouseUp);
  document.removeEventListener("keydown", drawing.onKeyDown);
  map.getCanvasContainer().classList.remove("drawing-area");
  map.dragPan.enable();
  map.getSource("drawn-area")?.setData(NO_AREA);
  drawing = null;
}

function finish(bounds) {
  const { map, onFinished } = drawing;
  stopDrawingArea(map);
  onFinished(bounds);
}

function showArea(map, bounds) {
  const corners = [
    bounds.getSouthWest().toArray(),
    bounds.getSouthEast().toArray(),
    bounds.getNorthEast().toArray(),
    bounds.getNorthWest().toArray(),
    bounds.getSouthWest().toArray(),
  ];
  map.getSource("drawn-area").setData({
    type: "Feature",
    geometry: { type: "Polygon", coordinates: [corners] },
    properties: {},
  });
}
