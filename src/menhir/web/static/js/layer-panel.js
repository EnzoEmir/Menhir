export function connectLayerPanel(panel, hiddenGroups, onChange) {
  for (const checkbox of layerCheckboxes(panel)) {
    checkbox.checked = !hiddenGroups.includes(checkbox.value);
  }
  panel.addEventListener("change", () => onChange(readVisibleGroups(panel), readHiddenGroups(panel)));
}

function readHiddenGroups(panel) {
  return layerCheckboxes(panel)
    .filter((checkbox) => !checkbox.checked)
    .map((checkbox) => checkbox.value);
}

function layerCheckboxes(panel) {
  return Array.from(panel.querySelectorAll("input[name=layer-group]"));
}

export function readVisibleGroups(panel) {
  const checkedBoxes = panel.querySelectorAll("input[name=layer-group]:checked");
  return new Set(Array.from(checkedBoxes, (checkbox) => checkbox.value));
}
