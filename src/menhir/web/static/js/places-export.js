// Saves the places of a map as a file for a phone map app.
import { placesFileAddress, readPlacesFile } from "./api.js";

export async function exportPlaces(mapId, format) {
  // In the Windows window, desktop.py asks where to save it. In a browser, it is a download.
  const windowApi = window.pywebview?.api;
  if (windowApi) {
    const { fileName, text } = await readPlacesFile(mapId, format);
    await windowApi.save_text_file(fileName, text);
    return;
  }
  const link = document.createElement("a");
  link.href = placesFileAddress(mapId, format);
  link.download = "";
  link.click();
}
