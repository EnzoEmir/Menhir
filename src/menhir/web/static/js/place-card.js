import { formatCoordinates } from "./coordinates.js";

const card = document.getElementById("place-card");

let currentActions = null;

export function connectPlaceCard() {
  document.getElementById("edit-place").addEventListener("click", () => currentActions.onEdit());
  document.getElementById("delete-place").addEventListener("click", () => {
    currentActions.onDelete();
  });
  document.getElementById("close-place-card").addEventListener("click", closePlaceCard);
}

export function openPlaceCard(place, actions) {
  currentActions = actions;
  document.getElementById("place-card-name").textContent = place.details.name;
  const notes = document.getElementById("place-card-notes");
  notes.textContent = place.details.notes;
  notes.hidden = !place.details.notes;
  document.getElementById("place-card-coordinates").textContent = formatCoordinates(
    place.latitude,
    place.longitude,
  );
  card.hidden = false;
}

export function closePlaceCard() {
  card.hidden = true;
}
