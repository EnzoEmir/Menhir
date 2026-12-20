const DECIMAL_PLACES = 6;
const COORDINATES_PATTERN = /^\s*(-?\d+(?:\.\d+)?)\s*[,;\s]\s*(-?\d+(?:\.\d+)?)\s*$/;

export function formatCoordinates(latitude, longitude) {
  return `${latitude.toFixed(DECIMAL_PLACES)}, ${longitude.toFixed(DECIMAL_PLACES)}`;
}

// Accepts "latitude, longitude", the format that other map apps copy. Returns null if invalid.
export function parseCoordinates(text) {
  const match = text.match(COORDINATES_PATTERN);
  if (!match) {
    return null;
  }
  const [latitude, longitude] = [Number(match[1]), Number(match[2])];
  const isInsideWorld = Math.abs(latitude) <= 90 && Math.abs(longitude) <= 180;
  return isInsideWorld ? { latitude, longitude } : null;
}
