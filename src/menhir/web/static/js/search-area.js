// The circle of a place search, drawn on the map while the search panel is open.
// The same sphere as distance_in_km in geography.py, which decides what the search finds.
const EARTH_RADIUS_KM = 6371;
const CIRCLE_POINTS = 96;
const NO_AREA = { type: "FeatureCollection", features: [] };

// center is { latitude, longitude }. Hides the circle when the radius is not a valid one.
export function showSearchArea(map, center, radiusKm) {
  const area = radiusKm > 0 ? circleAround(center, radiusKm) : NO_AREA;
  map.getSource("search-area")?.setData(area);
}

export function hideSearchArea(map) {
  map.getSource("search-area")?.setData(NO_AREA);
}

// Measured on the ground like the search on the server, so the edge is where results stop.
export function circleAround({ latitude, longitude }, radiusKm) {
  const angularRadius = radiusKm / EARTH_RADIUS_KM;
  const centerLatitude = toRadians(latitude);
  const centerLongitude = toRadians(longitude);
  const ring = [];
  for (let step = 0; step <= CIRCLE_POINTS; step += 1) {
    const bearing = (2 * Math.PI * step) / CIRCLE_POINTS;
    const pointLatitude = Math.asin(
      Math.sin(centerLatitude) * Math.cos(angularRadius) +
        Math.cos(centerLatitude) * Math.sin(angularRadius) * Math.cos(bearing),
    );
    const pointLongitude =
      centerLongitude +
      Math.atan2(
        Math.sin(bearing) * Math.sin(angularRadius) * Math.cos(centerLatitude),
        Math.cos(angularRadius) - Math.sin(centerLatitude) * Math.sin(pointLatitude),
      );
    ring.push([toDegrees(pointLongitude), toDegrees(pointLatitude)]);
  }
  return { type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: [ring] } };
}

const toRadians = (degrees) => (degrees * Math.PI) / 180;
const toDegrees = (radians) => (radians * 180) / Math.PI;
