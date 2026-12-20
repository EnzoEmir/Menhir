import { createPlace, deletePlace, listPlaces, updatePlace } from "./api.js";
import { confirmAction } from "./confirm-dialog.js";
import { message } from "./messages.js";
import { closePlaceCard, connectPlaceCard, openPlaceCard } from "./place-card.js";
import { closePlaceEditor, connectPlaceEditor, openPlaceEditor } from "./place-editor.js";
import { onPlaceClick, showPlaces } from "./places-layer.js";

const addButton = document.getElementById("add-place");

// Everything about the places of the map on screen, or null when no map is open.
let session = null;
let reportErrors = null;

export function connectPlaces(reportErrorsOf) {
  reportErrors = reportErrorsOf;
  connectPlaceCard();
  connectPlaceEditor();
  addButton.addEventListener("click", () => editPlace(null));
}

export async function openPlaces(map, mapId) {
  session = { map, mapId, places: [], isEditing: false };
  const openedSession = session;
  const [places] = await Promise.all([listPlaces(mapId), map.once("load")]);
  if (session !== openedSession) {
    return;
  }
  session.places = places;
  onPlaceClick(map, (placeId) => {
    if (!session.isEditing) {
      showCard(session.places.find(({ id }) => id === placeId));
    }
  });
  await showPlaces(map, places);
  addButton.hidden = false;
}

export function closePlaces() {
  session = null;
  closePlaceEditor();
  closePlaceCard();
  addButton.hidden = true;
}

function showCard(place) {
  openPlaceCard(place, {
    onEdit: () => editPlace(place),
    onDelete: () => reportErrors(() => removePlace(place)),
  });
}

function editPlace(place) {
  const { map, mapId } = session;
  closePlaceCard();
  addButton.hidden = true;
  session.isEditing = true;
  // The pin being edited is replaced by a movable one.
  showPlaces(map, session.places.filter((otherPlace) => otherPlace !== place));

  const savePlace = async (editedPlace) => {
    const savedPlace = place
      ? await updatePlace(place.id, editedPlace)
      : await createPlace(mapId, editedPlace);
    session.places = [...session.places.filter(({ id }) => id !== savedPlace.id), savedPlace];
  };
  openPlaceEditor(map, place, savePlace, () => {
    if (session?.map === map) {
      session.isEditing = false;
      addButton.hidden = false;
      showPlaces(map, session.places);
    }
  });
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
  session.places = session.places.filter(({ id }) => id !== place.id);
  await showPlaces(session.map, session.places);
}
