const KNOWN_ERRORS = new Set([
  "another_atlas_is_being_made",
  "another_map_is_being_built",
  "atlas_not_found",
  "area_too_large",
  "city_search_unavailable",
  "map_not_found",
  "map_not_ready",
  "online_search_unavailable",
  "place_not_found",
  "place_outside_map",
  "print_area_outside_map",
  "too_many_print_areas",
]);

export class ApiError extends Error {
  constructor(code) {
    super(code);
    this.messageKey = `error.${code}`;
  }
}

async function send(method, path, body) {
  let response;
  try {
    response = await fetch(path, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError("app_unreachable");
  }
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}));
    throw new ApiError(KNOWN_ERRORS.has(detail) ? detail : "unexpected");
  }
  return response.status === 204 ? null : response.json();
}

export const listMaps = () => send("GET", "/api/maps");
export const createMap = (newMap) => send("POST", "/api/maps", newMap);
export const deleteMap = (mapId) => send("DELETE", `/api/maps/${mapId}`);
export const readBuild = (mapId) => send("GET", `/api/maps/${mapId}/build`);
export const retryBuild = (mapId) => send("POST", `/api/maps/${mapId}/build`);
export const updateMap = (mapId) => send("POST", `/api/maps/${mapId}/update`);
export const cancelUpdate = (mapId) => send("DELETE", `/api/maps/${mapId}/build`);
export const readMapData = (mapId) => send("GET", `/api/maps/${mapId}/data`);

export const listPlaces = (mapId) => send("GET", `/api/maps/${mapId}/points`);
export const createPlace = (mapId, place) => send("POST", `/api/maps/${mapId}/points`, place);
export const updatePlace = (placeId, place) => send("PUT", `/api/points/${placeId}`, place);
export const deletePlace = (placeId) => send("DELETE", `/api/points/${placeId}`);

export function searchPlaces(mapId, options) {
  return send("GET", `/api/maps/${mapId}/found-places?${new URLSearchParams(options)}`);
}

export function acceptPlaces(mapId, places) {
  return send("POST", `/api/maps/${mapId}/accepted-places`, places);
}

const withFormat = (format) => `print_format=${encodeURIComponent(format)}`;
export const previewAtlas = (mapId, format) =>
  send("GET", `/api/maps/${mapId}/atlas?${withFormat(format)}`);
export const createPrintArea = (mapId, area) => send("POST", `/api/maps/${mapId}/print-areas`, area);
export const updatePrintArea = (areaId, area) => send("PUT", `/api/print-areas/${areaId}`, area);
export const deletePrintArea = (areaId) => send("DELETE", `/api/print-areas/${areaId}`);
export const makeAtlasPdf = (mapId, format) =>
  send("POST", `/api/maps/${mapId}/atlas/pdf?${withFormat(format)}`);
export const readAtlasPdf = (mapId, format) =>
  send("GET", `/api/maps/${mapId}/atlas/pdf/progress?${withFormat(format)}`);
export const cancelAtlasPdf = (mapId) => send("DELETE", `/api/maps/${mapId}/atlas/pdf/progress`);
export const openAtlasPdf = (mapId, format) =>
  send("POST", `/api/maps/${mapId}/atlas/pdf/open?${withFormat(format)}`);
export const readSettings = () => send("GET", "/api/settings");
export const saveSettings = (settings) => send("PUT", "/api/settings", settings);

export function searchCities(name, language) {
  const parameters = new URLSearchParams({ name, language });
  return send("GET", `/api/cities?${parameters}`);
}

export const removeEverything = () => send("POST", "/api/remove-everything");

// The file to save and the name the server suggests for it.
export async function readPlacesFile(mapId, format) {
  let response;
  try {
    response = await fetch(placesFileAddress(mapId, format));
  } catch {
    throw new ApiError("app_unreachable");
  }
  if (!response.ok) {
    throw new ApiError(response.status === 404 ? "map_not_found" : "unexpected");
  }
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const fileName = decodeURIComponent(disposition.split("UTF-8''")[1] ?? `places.${format}`);
  return { fileName, text: await response.text() };
}

export const placesFileAddress = (mapId, format) => `/api/maps/${mapId}/points/export/${format}`;
