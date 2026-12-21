import { PIN_PIXEL_RATIO, drawPin } from "./place-pin.js";

// Pins of the black and white theme: the icon tells places apart, not the color.
const MONO_PIN_COLOR = "#1b1b1b";

// The last pins asked for in each source, to ignore older requests that finish later.
const latestPins = new Map();

export function showPlaces(map, places) {
  const pins = places.map((place) => ({
    ...place,
    properties: { group: place.category ?? "places" },
  }));
  return showPins(map, "places", pins);
}

export function showFoundPlaces(map, foundPlaces, selectedPlace) {
  const pins = foundPlaces.map((foundPlace) => ({
    ...foundPlace,
    properties: { isSelected: foundPlace === selectedPlace },
  }));
  return showPins(map, "found-places", pins);
}

// openPlace receives the id of the clicked pin.
export function onPinClick(map, layerId, openPlace) {
  const showPointer = () => {
    map.getCanvas().style.cursor = "pointer";
  };
  const hidePointer = () => {
    map.getCanvas().style.cursor = "";
  };
  const open = (event) => openPlace(event.features[0].properties.id);
  map.on("click", layerId, open);
  map.on("mouseenter", layerId, showPointer);
  map.on("mouseleave", layerId, hidePointer);
}

async function showPins(map, sourceId, pins) {
  latestPins.set(sourceId, pins);
  await Promise.all(
    pins.flatMap(({ details: { icon, color } }) => [
      addPinImage(map, icon, color),
      addPinImage(map, icon, MONO_PIN_COLOR),
    ]),
  );
  // The map may have been closed while the pins were being drawn.
  if (latestPins.get(sourceId) !== pins || !map.getStyle()) {
    return;
  }
  map.getSource(sourceId).setData({ type: "FeatureCollection", features: pins.map(createFeature) });
}

async function addPinImage(map, icon, color) {
  const imageId = pinImageId(icon, color);
  if (map.getStyle() && map.hasImage(imageId)) {
    return;
  }
  const canvas = await drawPin(icon, color);
  const pixels = canvas.getContext("2d").getImageData(0, 0, canvas.width, canvas.height);
  if (!map.getStyle()) {
    return;
  }
  // Checked again because another place with the same pin may have added it meanwhile.
  if (!map.hasImage(imageId)) {
    map.addImage(imageId, pixels, { pixelRatio: PIN_PIXEL_RATIO });
  }
}

function createFeature({ id, details, latitude, longitude, properties }) {
  return {
    type: "Feature",
    geometry: { type: "Point", coordinates: [longitude, latitude] },
    properties: {
      id,
      name: details.name,
      pin: pinImageId(details.icon, details.color),
      monoPin: pinImageId(details.icon, MONO_PIN_COLOR),
      ...properties,
    },
  };
}

function pinImageId(icon, color) {
  return `pin-${icon}-${color}`;
}
