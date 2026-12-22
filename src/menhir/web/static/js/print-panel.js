import { createPrintArea, deletePrintArea, previewAtlas, updatePrintArea } from "./api.js";
import { LngLatBounds } from "/static/vendor/maplibre-gl-6.23.0/maplibre-gl.mjs";
import { startDrawingArea, stopDrawingArea } from "./area-drawing.js";
import { sheetFrameFeatures } from "./atlas-frames.js";
import { connectAtlasPdf, hideAtlasPdf, showAtlasPdf } from "./atlas-pdf.js";
import { useTheme } from "./map-view.js";
import { countMessage, formatNumber, message } from "./messages.js";
import {
  currentPrintFormat,
  currentPrintStyle,
  rememberPrintFormat,
  rememberPrintStyle,
} from "./settings-dialog.js";

const panel = document.getElementById("print-panel");
const overviewFields = document.getElementById("overview-fields");
const detailList = document.getElementById("detail-areas");
const notice = document.getElementById("print-notice");

// Everything about the atlas on screen, or null when the panel is closed.
let printing = null;

const styleSelect = document.getElementById("print-style");
const formatSelect = document.getElementById("print-format");

export function connectPrintPanel() {
  formatSelect.addEventListener("change", () => {
    showFormatHint();
    showAtlasPdf(printing.mapId, formatSelect.value);
    showErrors(async () => {
      await rememberPrintFormat(formatSelect.value);
      await refreshPreview();
    });
  });
  styleSelect.addEventListener("change", () => {
    useTheme(printing.map, styleSelect.value);
    showErrors(() => rememberPrintStyle(styleSelect.value));
  });
  document.getElementById("draw-detail-area").addEventListener("click", drawDetailArea);
  document.getElementById("use-screen-area").addEventListener("click", () => {
    showErrors(() => addDetailArea(visibleBounds(printing.map)));
  });
  document.getElementById("close-print").addEventListener("click", closePrintPanel);
  connectAtlasPdf(showErrors);
}

export async function openPrintPanel({ map, mapId, mapArea, onClosed }) {
  printing = { map, mapId, onClosed, preview: null };
  notice.textContent = "";
  panel.hidden = false;
  // The map shows how the paper will look while the panel is open.
  styleSelect.value = currentPrintStyle();
  formatSelect.value = currentPrintFormat();
  showFormatHint();
  useTheme(map, styleSelect.value);
  showAtlasPdf(mapId, formatSelect.value);
  // Shows the whole map beside the panel, where the overview pages are.
  const panelRight = panel.getBoundingClientRect().right;
  const padding = { top: 20, bottom: 20, right: 20, left: panelRight + 20 };
  map.fitBounds(mapArea, { padding, duration: 0 });
  await refreshPreview();
}

export function closePrintPanel() {
  if (!printing) {
    return;
  }
  const { map, onClosed } = printing;
  stopDrawingArea(map);
  printing = null;
  hideAtlasPdf();
  panel.hidden = true;
  showPageGrid(map, []);
  useTheme(map, "screen");
  onClosed();
}

async function refreshPreview() {
  const currentPrinting = printing;
  const preview = await previewAtlas(currentPrinting.mapId, formatSelect.value);
  if (printing !== currentPrinting) {
    return;
  }
  printing.preview = preview;
  const [overview, ...details] = preview.areas;
  overviewFields.replaceChildren(...createAreaFields(overview, preview.regional_scales));
  detailList.replaceChildren(
    ...details.map((detail, position) => createDetailItem(detail, position, preview)),
  );
  document.getElementById("no-detail-areas").hidden = details.length > 0;
  const sheetCount = preview.areas.reduce((total, area) => total + area.pages.length, 0);
  document.getElementById("sheet-count").textContent = countMessage("print.sheet_count", sheetCount);
  showPageGrid(printing.map, preview.areas);
}

function createDetailItem(detail, position, preview) {
  const title = document.createElement("h4");
  title.textContent = message("print.detail_name", { number: position + 1 });
  const deleteButton = document.createElement("button");
  deleteButton.type = "button";
  deleteButton.textContent = message("print.delete_area");
  deleteButton.setAttribute(
    "aria-label",
    message("print.delete_area_named", { name: title.textContent }),
  );
  deleteButton.addEventListener("click", () => {
    showErrors(async () => {
      await deletePrintArea(detail.print_area.id);
      await refreshPreview();
    });
  });
  const header = document.createElement("div");
  header.className = "detail-header";
  header.append(title, deleteButton);

  const group = document.createElement("li");
  group.setAttribute("aria-label", title.textContent);
  group.append(header, ...createAreaFields(detail, preview.detail_scales));
  return group;
}

function createAreaFields(plannedArea, scales) {
  const { print_area: printArea, pages, has_too_many_pages: hasTooManyPages } = plannedArea;
  const scaleSelect = createSelect(
    "print.scale",
    scales.map((scale) => [scale, message("print.scale_value", { scale: formatNumber(scale, 0) })]),
    printArea.scale,
  );
  const orientationSelect = createSelect(
    "print.orientation",
    ["portrait", "landscape"].map((orientation) => [orientation, message(`print.${orientation}`)]),
    printArea.orientation,
  );
  const saveChange = () => {
    showErrors(async () => {
      await updatePrintArea(printArea.id, {
        bounding_box: printArea.bounding_box,
        scale: Number(scaleSelect.select.value),
        orientation: orientationSelect.select.value,
      });
      await refreshPreview();
    });
  };
  scaleSelect.select.addEventListener("change", saveChange);
  orientationSelect.select.addEventListener("change", saveChange);

  const pageCount = document.createElement("p");
  pageCount.className = hasTooManyPages ? "form-error" : "page-count";
  pageCount.textContent = hasTooManyPages
    ? message("print.too_many_pages")
    : countMessage("print.page_count", pages.length);
  return [scaleSelect.field, orientationSelect.field, pageCount];
}

function createSelect(labelKey, options, selectedValue) {
  const select = document.createElement("select");
  select.id = `print-field-${crypto.randomUUID()}`;
  for (const [value, text] of options) {
    select.append(new Option(text, value, false, String(value) === String(selectedValue)));
  }
  const label = document.createElement("label");
  label.htmlFor = select.id;
  label.textContent = message(labelKey);
  const field = document.createElement("div");
  field.className = "print-field";
  field.append(label, select);
  return { field, select };
}

function showFormatHint() {
  const hint = document.getElementById("print-format-hint");
  hint.textContent = message(`print.format.${formatSelect.value}.hint`);
}

// The part of the map that is not under the panel.
export function visibleBounds(map) {
  const panelRight = panel.getBoundingClientRect().right;
  const { width, height } = map.getContainer().getBoundingClientRect();
  return new LngLatBounds(map.unproject([panelRight, height]), map.unproject([width, 0]));
}

function drawDetailArea() {
  notice.textContent = message("print.drawing_hint");
  startDrawingArea(printing.map, (bounds) => {
    notice.textContent = "";
    if (bounds) {
      showErrors(() => addDetailArea(bounds));
    }
  });
}

async function addDetailArea(bounds) {
  await createPrintArea(printing.mapId, {
    bounding_box: {
      south: bounds.getSouth(),
      west: bounds.getWest(),
      north: bounds.getNorth(),
      east: bounds.getEast(),
    },
  });
  await refreshPreview();
}

function showPageGrid(map, plannedAreas) {
  const frames = plannedAreas.flatMap(({ print_area: printArea, pages }) =>
    pages.map(({ number, area }) => ({ number, level: printArea.level, area })),
  );
  const { outlines, numbers } = sheetFrameFeatures(frames);
  map.getSource("atlas-pages")?.setData(outlines);
  map.getSource("atlas-page-numbers")?.setData(numbers);
}

async function showErrors(action) {
  notice.textContent = "";
  try {
    await action();
  } catch (error) {
    console.error(error);
    notice.textContent = message(error.messageKey ?? "error.unexpected");
  }
}
