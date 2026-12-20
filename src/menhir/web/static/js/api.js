const KNOWN_ERRORS = new Set([
  "another_map_is_being_built",
  "area_too_large",
  "city_search_unavailable",
  "map_not_found",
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

export function searchCities(name) {
  const parameters = new URLSearchParams({ name, language: navigator.language });
  return send("GET", `/api/cities?${parameters}`);
}
