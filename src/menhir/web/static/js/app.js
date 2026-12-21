import { deleteMap, listMaps, readSettings, retryBuild } from "./api.js";
import { followBuild } from "./build-view.js";
import { confirmAction } from "./confirm-dialog.js";
import { connectLayerPanel, readVisibleGroups } from "./layer-panel.js";
import { setVisibleGroups, showMap } from "./map-view.js";
import { showMapsMenu } from "./maps-menu.js";
import { exportPlaces } from "./places-export.js";
import { loadMessages, message } from "./messages.js";
import { connectNewMapDialog, openNewMapDialog } from "./new-map-dialog.js";
import {
  connectSettingsDialog,
  openSettingsDialog,
  rememberHiddenLayers,
} from "./settings-dialog.js";
import { closePlaces, connectPlaces, openPlaces } from "./places.js";

const VIEW_IDS = ["map", "welcome", "build", "build-failure"];
const layerPanel = document.getElementById("layer-panel");

let currentProject = null;
let currentMap = null;

async function start() {
  const settings = await readSettings();
  await loadMessages(settings.language);
  connectSettingsDialog(settings, reportErrors);
  connectLayerPanel(layerPanel, settings.hidden_layer_groups, (visibleGroups, hiddenGroups) => {
    setVisibleGroups(currentMap, visibleGroups);
    reportErrors(() => rememberHiddenLayers(hiddenGroups));
  });
  document.getElementById("open-settings").addEventListener("click", () => {
    document.getElementById("maps-menu").hidePopover();
    openSettingsDialog();
  });
  connectPlaces(reportErrors);
  connectNewMapDialog((mapProject) => reportErrors(() => openProject(mapProject)));
  for (const button of document.querySelectorAll("[data-action=new-map]")) {
    button.addEventListener("click", () => {
      document.getElementById("maps-menu").hidePopover();
      openNewMapDialog();
    });
  }
  for (const button of document.querySelectorAll("[data-export-format]")) {
    button.addEventListener("click", () => {
      document.getElementById("maps-menu").hidePopover();
      reportErrors(() => exportPlaces(currentProject.id, button.dataset.exportFormat));
    });
  }
  // The × at the top of a panel does the same as the close button at its bottom.
  for (const button of document.querySelectorAll("[data-closes]")) {
    button.addEventListener("click", () => document.getElementById(button.dataset.closes).click());
  }
  onClick("cancel-build", () => removeAfterConfirmation(currentProject, "cancel_build"));
  onClick("delete-failed-map", () => removeAfterConfirmation(currentProject, "delete_map"));
  onClick("retry-build", async () => {
    await retryBuild(currentProject.id);
    await openProject(currentProject);
  });
  await reportErrors(openSomeProject);
}

async function openSomeProject() {
  const mapProjects = await listMaps();
  const projectToOpen = mapProjects.find(({ status }) => status === "ready") ?? mapProjects[0];
  if (projectToOpen) {
    await openProject(projectToOpen);
    return;
  }
  closeCurrentProject();
  await refreshMapsMenu();
  document.getElementById("map-name").textContent = message("maps.open");
  showView("welcome");
}

async function openProject(mapProject) {
  closeCurrentProject();
  currentProject = mapProject;
  document.getElementById("map-name").textContent = mapProject.name;
  document.title = `${mapProject.name} - Menhir`;
  const mapProjects = await refreshMapsMenu();
  const { status } = mapProjects.find(({ id }) => id === mapProject.id) ?? mapProject;
  if (currentProject !== mapProject) {
    return;
  }
  document.getElementById("export-places").hidden = status !== "ready";
  if (status === "ready") {
    showView("map");
    const container = document.getElementById("map");
    currentMap = showMap(container, mapProject, readVisibleGroups(layerPanel));
    await openPlaces(currentMap, mapProject);
  } else {
    await showBuild(mapProject);
  }
}

async function showBuild(mapProject) {
  showView("build");
  const build = await followBuild(mapProject.id, () => currentProject === mapProject);
  if (build?.status === "ready") {
    await openProject(mapProject);
  } else if (build?.status === "failed") {
    const reason = message(`build.failure.${build.failure}`);
    document.getElementById("build-failure-reason").textContent = reason;
    showView("build-failure");
    await refreshMapsMenu();
  }
}

function closeCurrentProject() {
  closePlaces();
  currentMap?.remove();
  currentMap = null;
  currentProject = null;
  document.getElementById("export-places").hidden = true;
  document.title = "Menhir";
}

async function refreshMapsMenu() {
  const mapProjects = await listMaps();
  showMapsMenu(mapProjects, currentProject?.id, {
    onOpen: (mapProject) => reportErrors(() => openProject(mapProject)),
    onDelete: (mapProject) => {
      reportErrors(() => removeAfterConfirmation(mapProject, "delete_map"));
    },
  });
  return mapProjects;
}

async function removeAfterConfirmation(mapProject, messageGroup) {
  const isConfirmed = await confirmAction({
    title: message(`${messageGroup}.title`, { name: mapProject.name }),
    text: message(`${messageGroup}.text`),
    confirmLabel: message(`${messageGroup}.confirm`),
  });
  if (!isConfirmed) {
    return;
  }
  const isOpen = mapProject.id === currentProject?.id;
  if (isOpen) {
    closeCurrentProject();
  }
  await deleteMap(mapProject.id);
  await (isOpen ? openSomeProject() : refreshMapsMenu());
}

function showView(viewId) {
  for (const id of VIEW_IDS) {
    document.getElementById(id).hidden = id !== viewId;
  }
  layerPanel.hidden = viewId !== "map";
}

function onClick(id, action) {
  document.getElementById(id).addEventListener("click", () => reportErrors(action));
}

async function reportErrors(action) {
  const notice = document.getElementById("notice");
  notice.hidden = true;
  try {
    await action();
  } catch (error) {
    console.error(error);
    notice.textContent = message(error.messageKey ?? "error.unexpected");
    notice.hidden = false;
  }
}

// Lets the app know that this page is open. See open_pages.py.
new EventSource("/api/open-page");

start();
