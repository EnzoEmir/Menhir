import { acceptPlaces, searchPlaces } from "./api.js";
import { formatNumber, message } from "./messages.js";
import { createDetails } from "./place-categories.js";
import { onPinClick, showFoundPlaces } from "./places-layer.js";
import { hideSearchArea, showSearchArea } from "./search-area.js";

const SCREEN_CENTER = "screen";
const OTHER_CATEGORY = "other";

const panel = document.getElementById("place-search");
const form = document.getElementById("place-search-form");
const originSelect = document.getElementById("search-origin");
const notice = document.getElementById("search-notice");
const resultList = document.getElementById("found-places");
const acceptAllButton = document.getElementById("accept-all");

// Everything about the search on screen, or null when the panel is closed.
let search = null;

export function connectPlaceSearch() {
  form.elements.category.addEventListener("change", showTextField);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    showErrors(findPlaces);
  });
  acceptAllButton.addEventListener("click", () => showErrors(() => accept(search.foundPlaces)));
  form.elements.radius.addEventListener("input", drawSearchArea);
  originSelect.addEventListener("change", drawSearchArea);
  document.getElementById("close-search").addEventListener("click", closePlaceSearch);
}

export function selectFoundPlacesByPin(map) {
  onPinClick(map, "found-place-pin", (osmId) => {
    const foundPlace = search?.foundPlaces.find(({ id }) => id === osmId);
    if (foundPlace) {
      select(foundPlace);
      itemOf(foundPlace).scrollIntoView({ block: "nearest" });
    }
  });
}

// onAccepted receives the places that were just saved.
export function openPlaceSearch({ map, mapId, places, onAccepted, onClosed }) {
  search = { map, mapId, places, onAccepted, onClosed, foundPlaces: [], acceptedCount: 0 };
  showOrigins(places);
  // The center of the screen moves with the map, and the circle with it.
  map.on("move", drawSearchArea);
  drawSearchArea();
  notice.textContent = "";
  showResults();
  panel.hidden = false;
  form.elements.category.focus();
}

export function closePlaceSearch() {
  if (!search) {
    return;
  }
  const { map, onClosed } = search;
  search = null;
  panel.hidden = true;
  map.off("move", drawSearchArea);
  hideSearchArea(map);
  showFoundPlaces(map, []);
  onClosed();
}

function showOrigins(places) {
  const previousOrigin = originSelect.value;
  const options = [new Option(message("search.origin.screen"), SCREEN_CENTER)];
  for (const { id, category, details } of places) {
    if (!category) {
      options.push(new Option(details.name, id));
    }
  }
  originSelect.replaceChildren(...options);
  if (options.some(({ value }) => value === previousOrigin)) {
    originSelect.value = previousOrigin;
  }
}

async function findPlaces() {
  const currentSearch = search;
  currentSearch.foundPlaces = [];
  currentSearch.acceptedCount = 0;
  showResults();
  const searchingKey = form.elements.online.checked ? "search.searching_online" : "search.searching";
  notice.textContent = message(searchingKey);
  const { places, total_count: totalCount } = await searchPlaces(currentSearch.mapId, {
    ...readWhatToFind(),
    ...readOrigin(),
    radius_km: form.elements.radius.value,
    max_results: form.elements.maximum.value,
    online: form.elements.online.checked,
  });
  if (search !== currentSearch) {
    return;
  }
  search.foundPlaces = places.map((place) => ({
    ...place,
    id: place.osm_id,
    details: createDetails(place),
  }));
  showResults();
  showResultCount(places.length, totalCount);
}

function showTextField() {
  const isFreeSearch = form.elements.category.value === OTHER_CATEGORY;
  document.getElementById("search-text-field").hidden = !isFreeSearch;
  form.elements.text.required = isFreeSearch;
  if (isFreeSearch) {
    form.elements.text.focus();
  }
}

function readWhatToFind() {
  const category = form.elements.category.value;
  return category === OTHER_CATEGORY ? { text: form.elements.text.value } : { category };
}

function drawSearchArea() {
  if (search) {
    showSearchArea(search.map, readOrigin(), Number(form.elements.radius.value));
  }
}

function readOrigin() {
  const origin = search.places.find(({ id }) => String(id) === originSelect.value);
  if (origin) {
    return { latitude: origin.latitude, longitude: origin.longitude };
  }
  const { lat, lng } = search.map.getCenter();
  return { latitude: lat, longitude: lng };
}

function showResultCount(shownCount, totalCount) {
  let key = "search.found";
  if (totalCount === 0) {
    key = "search.nothing_found";
  } else if (shownCount < totalCount) {
    key = "search.found_more";
  }
  notice.textContent = message(key, { shown: shownCount, total: totalCount });
}

async function accept(acceptedPlaces) {
  const currentSearch = search;
  const savedPlaces = await acceptPlaces(
    currentSearch.mapId,
    acceptedPlaces.map(({ osm_id, category, details, latitude, longitude }) => ({
      osm_id,
      category,
      details,
      latitude,
      longitude,
    })),
  );
  if (search !== currentSearch) {
    return;
  }
  search.acceptedCount += acceptedPlaces.length;
  search.onAccepted(savedPlaces);
  finishReview(acceptedPlaces);
}

function finishReview(reviewedPlaces) {
  const reviewed = new Set(reviewedPlaces);
  search.foundPlaces = search.foundPlaces.filter((foundPlace) => !reviewed.has(foundPlace));
  showResults();
  if (search.foundPlaces.length === 0) {
    notice.textContent = message("search.finished", { count: search.acceptedCount });
  }
}

function showResults() {
  resultList.replaceChildren(...search.foundPlaces.map(createResultItem));
  acceptAllButton.hidden = search.foundPlaces.length === 0;
  showFoundPlaces(search.map, search.foundPlaces);
}

function select(foundPlace) {
  for (const item of resultList.children) {
    item.classList.toggle("selected", item === itemOf(foundPlace));
  }
  showFoundPlaces(search.map, search.foundPlaces, foundPlace);
}

function itemOf(foundPlace) {
  return resultList.children[search.foundPlaces.indexOf(foundPlace)];
}

function createResultItem(foundPlace) {
  const { details, distance_km: distance, address } = foundPlace;
  const distanceText = message("search.distance", { distance: formatNumber(distance, 1) });

  const showButton = createButton("show-result", details.name, () => {
    select(foundPlace);
    search.map.easeTo({ center: [foundPlace.longitude, foundPlace.latitude] });
  });
  const description = document.createElement("small");
  description.textContent = address ? `${distanceText}, ${address}` : distanceText;
  showButton.append(description);

  const acceptButton = createButton("", message("search.accept"), () => {
    showErrors(() => accept([foundPlace]));
  });
  const skipButton = createButton("", message("search.skip"), () => finishReview([foundPlace]));
  acceptButton.setAttribute("aria-label", message("search.accept_one", details));
  skipButton.setAttribute("aria-label", message("search.skip_one", details));

  const item = document.createElement("li");
  item.append(showButton, acceptButton, skipButton);
  return item;
}

function createButton(className, text, onClick) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = className;
  button.textContent = text;
  button.addEventListener("click", onClick);
  return button;
}

async function showErrors(action) {
  const buttons = panel.querySelectorAll("button:not(#close-search)");
  for (const button of buttons) {
    button.disabled = true;
  }
  try {
    await action();
  } catch (error) {
    console.error(error);
    notice.textContent = message(error.messageKey ?? "error.unexpected");
  } finally {
    for (const button of buttons) {
      button.disabled = false;
    }
  }
}
