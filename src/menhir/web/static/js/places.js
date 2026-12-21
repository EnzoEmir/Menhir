import { createPlace, deletePlace, listPlaces, updatePlace } from "./api.js";
import { confirmAction } from "./confirm-dialog.js";
import { message } from "./messages.js";
import { closePlaceCard, connectPlaceCard, openPlaceCard } from "./place-card.js";
import { closePlaceEditor, connectPlaceEditor, openPlaceEditor } from "./place-editor.js";
import {
  closePlaceSearch,
  connectPlaceSearch,
  openPlaceSearch,
  selectFoundPlacesByPin,
} from "./place-search.js";
import { onPinClick, showPlaces } from "./places-layer.js";
import { closePrintPanel, connectPrintPanel, openPrintPanel } from "./print-panel.js";

const tools = document.getElementById("place-tools");

// Everything about the places of the map on screen, or null when no map is open.
let session = null;
let reportErrors = null;

export function connectPlaces(reportErrorsOf) {
  reportErrors = reportErrorsOf;
  connectPlaceCard();
  connectPlaceEditor();
  connectPlaceSearch();
  connectPrintPanel();
  document.getElementById("add-place").addEventListener("click", () => editPlace(null));
  document.getElementById("find-places").addEventListener("click", findPlaces);
  document.getElementById("print-atlas").addEventListener("click", printAtlas);
}

export async function openPlaces(map, mapProject) {
  const { id: mapId, bounding_box: area } = mapProject;
  const mapArea = [area.west, area.south, area.east, area.north];
  session = { map, mapId, mapArea, places: [], isPanelOpen: false };
  const openedSession = session;
  const [places] = await Promise.all([listPlaces(mapId), map.once("load")]);
  if (session !== openedSession) {
    return;
  }
  onPinClick(map, "place-pin", (placeId) => {
    if (!session.isPanelOpen) {
      showCard(session.places.find(({ id }) => id === placeId));
    }
  });
  selectFoundPlacesByPin(map);
  await changePlaces(places);
  tools.hidden = false;
}

export function closePlaces() {
  session = null;
  closePlaceEditor();
  closePlaceSearch();
  closePrintPanel();
  closePlaceCard();
  tools.hidden = true;
}

function changePlaces(places) {
  session.places = places;
  // Only offers to hide the categories that this map has.
  const categories = new Set(places.map(({ category }) => category));
  for (const option of document.querySelectorAll("[data-category]")) {
    option.hidden = !categories.has(option.dataset.category);
  }
  return showPlaces(session.map, places);
}

function openPanel() {
  closePlaceCard();
  tools.hidden = true;
  session.isPanelOpen = true;
}

function panelClosed(map) {
  // The panel also closes when the person leaves the map.
  if (session?.map === map) {
    session.isPanelOpen = false;
    tools.hidden = false;
    showPlaces(map, session.places);
  }
}

function findPlaces() {
  const { map, mapId, places } = session;
  openPanel();
  openPlaceSearch({
    map,
    mapId,
    places,
    onAccepted: (savedPlaces) => changePlaces([...session.places, ...savedPlaces]),
    onClosed: () => panelClosed(map),
  });
}

function printAtlas() {
  const { map, mapId, mapArea } = session;
  openPanel();
  reportErrors(() => {
    return openPrintPanel({ map, mapId, mapArea, onClosed: () => panelClosed(map) });
  });
}

function showCard(place) {
  openPlaceCard(place, {
    onEdit: () => editPlace(place),
    onDelete: () => reportErrors(() => removePlace(place)),
  });
}

function editPlace(place) {
  const { map, mapId } = session;
  openPanel();
  // The pin being edited is replaced by a movable one.
  showPlaces(map, session.places.filter((otherPlace) => otherPlace !== place));

  const savePlace = async (editedPlace) => {
    const savedPlace = place
      ? await updatePlace(place.id, editedPlace)
      : await createPlace(mapId, editedPlace);
    changePlaces([...session.places.filter(({ id }) => id !== savedPlace.id), savedPlace]);
  };
  openPlaceEditor(map, place, savePlace, () => panelClosed(map));
}

async function removePlace(place) {
  const isConfirmed = await confirmAction({
    title: message("delete_place.title", { name: place.details.name }),
    text: message("delete_place.text"),
    confirmLabel: message("delete_place.confirm"),
  });
  if (!isConfirmed) {
    return;
  }
  await deletePlace(place.id);
  closePlaceCard();
  await changePlaces(session.places.filter(({ id }) => id !== place.id));
}
