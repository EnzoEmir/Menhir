import { createMap, searchCities } from "./api.js";
import { language, message } from "./messages.js";

const dialog = document.getElementById("new-map-dialog");
const searchForm = document.getElementById("city-search");
const cityInput = document.getElementById("city-name");
const notice = document.getElementById("new-map-notice");
const mapForm = document.getElementById("new-map-form");
const results = document.getElementById("city-results");
const marginInput = document.getElementById("margin");
const nameInput = document.getElementById("new-map-name");
const createButton = document.getElementById("create-map");

let foundCities = [];

export function connectNewMapDialog(onCreated) {
  searchForm.addEventListener("submit", (event) => {
    event.preventDefault();
    showErrors(showSearchResults);
  });
  results.addEventListener("change", showSelectedCity);
  marginInput.addEventListener("input", showSize);
  mapForm.addEventListener("submit", (event) => {
    event.preventDefault();
    showErrors(async () => {
      const mapProject = await createMap({
        name: nameInput.value,
        city_area: selectedCity().area,
        margin_km: marginInput.valueAsNumber,
      });
      dialog.close();
      onCreated(mapProject);
    });
  });
  document.getElementById("close-new-map").addEventListener("click", () => dialog.close());
}

export function openNewMapDialog() {
  searchForm.reset();
  mapForm.reset();
  notice.textContent = "";
  showMapForm(false);
  dialog.showModal();
  cityInput.focus();
}

async function showSearchResults() {
  showMapForm(false);
  notice.textContent = message("new_map.searching");
  foundCities = await searchCities(cityInput.value, language());
  if (foundCities.length === 0) {
    notice.textContent = message("new_map.no_results");
    return;
  }
  notice.textContent = "";
  results.replaceChildren(...foundCities.map(createCityOption));
  showSelectedCity();
  showMapForm(true);
}

function showMapForm(isShown) {
  mapForm.hidden = !isShown;
  createButton.disabled = !isShown;
}

async function showErrors(action) {
  const submitButtons = [createButton, searchForm.querySelector("[type=submit]")];
  for (const button of submitButtons) {
    button.disabled = true;
  }
  try {
    await action();
  } catch (error) {
    console.error(error);
    notice.textContent = message(error.messageKey ?? "error.unexpected");
  } finally {
    for (const button of submitButtons) {
      button.disabled = button === createButton && mapForm.hidden;
    }
  }
}

function createCityOption(city, position) {
  const radio = document.createElement("input");
  radio.type = "radio";
  radio.name = "city";
  radio.value = position;
  radio.checked = position === 0;

  const cityName = document.createElement("span");
  cityName.textContent = city.name;

  const citySize = document.createElement("small");
  citySize.textContent = message("new_map.result_size", {
    width: Math.round(city.width_km),
    height: Math.round(city.height_km),
  });

  const option = document.createElement("label");
  option.append(radio, cityName, citySize);
  return option;
}

function selectedCity() {
  return foundCities[Number(results.querySelector("input:checked").value)];
}

function showSelectedCity() {
  nameInput.value = selectedCity().name.split(",")[0];
  showSize();
}

function showSize() {
  const margin = marginInput.valueAsNumber;
  const city = selectedCity();
  document.getElementById("margin-value").textContent = message("new_map.margin_value", { margin });
  document.getElementById("total-size").textContent = message("new_map.total_size", {
    width: Math.round(city.width_km + 2 * margin),
    height: Math.round(city.height_km + 2 * margin),
  });
}
