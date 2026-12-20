import { showMap } from "./map-view.js";

async function openFirstReadyMap() {
  const response = await fetch("/api/maps");
  if (!response.ok) {
    throw new Error(`the map list answered ${response.status}`);
  }
  const mapProjects = await response.json();
  const readyMap = mapProjects.find((mapProject) => mapProject.status === "ready");
  if (!readyMap) {
    showNotice("no-map-message");
    return;
  }
  showMapName(readyMap.name);
  showMap(document.getElementById("map"), readyMap);
}

function showMapName(name) {
  const namePlate = document.getElementById("map-name");
  namePlate.textContent = name;
  namePlate.hidden = false;
  document.title = `${name} - Menhir`;
}

function showNotice(messageId) {
  const notice = document.getElementById("notice");
  notice.textContent = document.getElementById(messageId).content.textContent;
  notice.hidden = false;
}

openFirstReadyMap().catch((error) => {
  console.error(error);
  showNotice("load-error-message");
});
