import { PIN_PIXEL_RATIO, drawPin } from "./place-pin.js";

export async function showPlaces(map, places) {
  await Promise.all(places.map((place) => addPinImage(map, place.details)));
  // The map may have been closed while the pins were being drawn.
  if (!map.getStyle()) {
    return;
  }
  map.getSource("places").setData({ type: "FeatureCollection", features: places.map(createFeature) });
}

export function onPlaceClick(map, openPlace) {
  map.on("click", "place-pin", (event) => openPlace(event.features[0].properties.id));
  map.on("mouseenter", "place-pin", () => {
    map.getCanvas().style.cursor = "pointer";
  });
  map.on("mouseleave", "place-pin", () => {
    map.getCanvas().style.cursor = "";
  });
}

async function addPinImage(map, { icon, color }) {
  const imageId = pinImageId(icon, color);
  if (map.hasImage(imageId)) {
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

function createFeature({ id, details, latitude, longitude }) {
  return {
    type: "Feature",
    geometry: { type: "Point", coordinates: [longitude, latitude] },
    properties: { id, name: details.name, pin: pinImageId(details.icon, details.color) },
  };
}

function pinImageId(icon, color) {
  return `pin-${icon}-${color}`;
}
