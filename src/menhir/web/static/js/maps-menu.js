import { message } from "./messages.js";

const menu = document.getElementById("maps-menu");

export function showMapsMenu(mapProjects, currentMapId, { onOpen, onDelete }) {
  const items = mapProjects.map((mapProject) => {
    const item = document.createElement("li");
    item.append(
      createOpenButton(mapProject, mapProject.id === currentMapId, onOpen),
      createDeleteButton(mapProject, onDelete),
    );
    return item;
  });
  document.getElementById("maps-list").replaceChildren(...items);
}

function createOpenButton(mapProject, isCurrent, onOpen) {
  const openButton = createMenuButton("open-map", () => onOpen(mapProject));
  openButton.textContent = mapProject.name;
  if (isCurrent) {
    openButton.setAttribute("aria-current", "true");
  }
  if (mapProject.status !== "ready") {
    const status = document.createElement("small");
    status.textContent = message(`maps.status.${mapProject.status}`);
    openButton.append(status);
  }
  return openButton;
}

function createDeleteButton(mapProject, onDelete) {
  const deleteButton = createMenuButton("delete-map", () => onDelete(mapProject));
  const label = message("maps.delete", { name: mapProject.name });
  deleteButton.setAttribute("aria-label", label);
  deleteButton.title = label;
  return deleteButton;
}

function createMenuButton(className, onClick) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = className;
  button.addEventListener("click", () => {
    menu.hidePopover();
    onClick();
  });
  return button;
}
