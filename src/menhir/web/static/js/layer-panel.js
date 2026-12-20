export function connectLayerPanel(panel, onChange) {
  panel.hidden = false;
  panel.addEventListener("change", () => onChange(readVisibleGroups(panel)));
}

export function readVisibleGroups(panel) {
  const checkedBoxes = panel.querySelectorAll("input[name=layer-group]:checked");
  return new Set(Array.from(checkedBoxes, (checkbox) => checkbox.value));
}
