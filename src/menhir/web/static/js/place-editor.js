import { Marker } from "/static/vendor/maplibre-gl-6.23.0/maplibre-gl.mjs";
import { formatCoordinates, parseCoordinates } from "./coordinates.js";
import { message } from "./messages.js";
import { PLACE_COLORS, PLACE_ICONS, drawPin, iconAddress } from "./place-pin.js";

const panel = document.getElementById("place-editor");
const form = document.getElementById("place-form");
const nameInput = document.getElementById("place-name");
const coordinatesInput = document.getElementById("place-coordinates");
const notesInput = document.getElementById("place-notes");
const notice = document.getElementById("place-notice");

let map = null;
let draftPin = null;
let finishEditing = null;

export function connectPlaceEditor() {
  createChoices("place-icons", "icon", PLACE_ICONS, (icon) => {
    const image = document.createElement("img");
    image.src = iconAddress(icon);
    image.alt = message(`icon.${icon}`);
    image.title = image.alt;
    return image;
  });
  createChoices("place-colors", "color", Object.keys(PLACE_COLORS), (colorName) => {
    const swatch = document.createElement("span");
    swatch.className = "color-swatch";
    swatch.style.backgroundColor = PLACE_COLORS[colorName];
    swatch.role = "img";
    swatch.ariaLabel = message(`color.${colorName}`);
    swatch.title = swatch.ariaLabel;
    return swatch;
  });
  form.addEventListener("change", (event) => {
    if (event.target.type === "radio") {
      showDraftPin();
    }
  });
  coordinatesInput.addEventListener("input", () => {
    coordinatesInput.setCustomValidity("");
    showDraftPin();
  });
  form.addEventListener("submit", save);
  document.getElementById("cancel-place").addEventListener("click", closePlaceEditor);
}

// savePlace receives the edited place and may throw an error to keep the editor open.
export function openPlaceEditor(currentMap, place, savePlace, onClosed) {
  closePlaceEditor();
  map = currentMap;
  finishEditing = { savePlace, onClosed };
  const titleKey = place ? "place.edit.title" : "place.new.title";
  document.getElementById("place-editor-title").textContent = message(titleKey);
  fillForm(place);
  notice.textContent = "";
  panel.hidden = false;
  map.getCanvas().classList.add("choosing-location");
  map.on("click", moveDraftToClick);
  showDraftPin();
  nameInput.focus();
}

export function closePlaceEditor() {
  if (!map) {
    return;
  }
  map.off("click", moveDraftToClick);
  map.getCanvas().classList.remove("choosing-location");
  draftPin?.remove();
  draftPin = null;
  map = null;
  panel.hidden = true;
  const { onClosed } = finishEditing;
  finishEditing = null;
  onClosed();
}

function fillForm(place) {
  form.reset();
  coordinatesInput.setCustomValidity("");
  const color = place?.details.color ?? PLACE_COLORS.red;
  const colorName = Object.keys(PLACE_COLORS).find((name) => PLACE_COLORS[name] === color);
  form.elements.icon.value = place?.details.icon ?? PLACE_ICONS[0];
  form.elements.color.value = colorName;
  if (place) {
    nameInput.value = place.details.name;
    notesInput.value = place.details.notes;
    coordinatesInput.value = formatCoordinates(place.latitude, place.longitude);
  }
}

function readDetails() {
  return {
    name: nameInput.value,
    icon: form.elements.icon.value,
    color: PLACE_COLORS[form.elements.color.value],
    notes: notesInput.value,
  };
}

async function save(event) {
  event.preventDefault();
  const location = parseCoordinates(coordinatesInput.value);
  if (!location) {
    coordinatesInput.setCustomValidity(message("place.coordinates.invalid"));
    coordinatesInput.reportValidity();
    return;
  }
  const saveButton = document.getElementById("save-place");
  saveButton.disabled = true;
  try {
    await finishEditing.savePlace({ details: readDetails(), ...location });
    closePlaceEditor();
  } catch (error) {
    console.error(error);
    notice.textContent = message(error.messageKey ?? "error.unexpected");
  } finally {
    saveButton.disabled = false;
  }
}

function moveDraftToClick(event) {
  setLocation(event.lngLat);
  showDraftPin();
}

function setLocation({ lat, lng }) {
  coordinatesInput.value = formatCoordinates(lat, lng);
  coordinatesInput.setCustomValidity("");
}

async function showDraftPin() {
  const location = parseCoordinates(coordinatesInput.value);
  const { icon, color } = readDetails();
  const pinImage = await drawPin(icon, color);
  draftPin?.remove();
  draftPin = null;
  // The editor may have been closed while the pin was being drawn.
  if (!location || !map) {
    return;
  }
  draftPin = new Marker({ element: pinImage, anchor: "bottom", draggable: true })
    .setLngLat([location.longitude, location.latitude])
    .addTo(map);
  draftPin.on("dragend", (event) => setLocation(event.target.getLngLat()));
}

function createChoices(containerId, name, values, createPicture) {
  const options = values.map((value) => {
    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = name;
    radio.value = value;
    const option = document.createElement("label");
    option.append(radio, createPicture(value));
    return option;
  });
  document.getElementById(containerId).replaceChildren(...options);
}
