import { cancelAtlasPdf, makeAtlasPdf, openAtlasPdf, readAtlasPdf } from "./api.js";
import { message } from "./messages.js";

const MILLISECONDS_BETWEEN_UPDATES = 700;

const progressBar = document.getElementById("pdf-progress");
const status = document.getElementById("pdf-status");
const makeButton = document.getElementById("make-pdf");
const cancelButton = document.getElementById("cancel-pdf");
const openButton = document.getElementById("open-pdf");

// The map whose atlas is shown, or null when the print panel is closed.
let shownMapId = null;

export function connectAtlasPdf(showErrors) {
  makeButton.addEventListener("click", () => {
    showErrors(async () => {
      await makeAtlasPdf(shownMapId);
      followProgress(shownMapId);
    });
  });
  cancelButton.addEventListener("click", () => showErrors(() => cancelAtlasPdf(shownMapId)));
  openButton.addEventListener("click", () => showErrors(() => openAtlasPdf(shownMapId)));
}

export function showAtlasPdf(mapId) {
  shownMapId = mapId;
  followProgress(mapId);
}

export function hideAtlasPdf() {
  shownMapId = null;
}

async function followProgress(mapId) {
  while (shownMapId === mapId) {
    const progress = await readAtlasPdf(mapId);
    if (shownMapId !== mapId) {
      return;
    }
    showProgress(progress);
    const isWorking = ["installing_browser", "drawing_sheets"].includes(progress.stage);
    if (!isWorking) {
      return;
    }
    await new Promise((resolve) => setTimeout(resolve, MILLISECONDS_BETWEEN_UPDATES));
  }
}

function showProgress({ stage, drawn_sheets: drawn, total_sheets: total, failure, has_pdf: hasPdf }) {
  const isWorking = ["installing_browser", "drawing_sheets"].includes(stage);
  makeButton.hidden = isWorking;
  cancelButton.hidden = !isWorking;
  openButton.hidden = isWorking || !hasPdf;
  makeButton.textContent = message(hasPdf ? "pdf.make_again" : "pdf.make");
  progressBar.hidden = !isWorking;
  if (stage === "drawing_sheets" && total) {
    progressBar.value = drawn / total;
  } else {
    progressBar.removeAttribute("value");
  }
  if (stage === "installing_browser") {
    status.textContent = message("pdf.installing_browser");
  } else if (stage === "drawing_sheets") {
    status.textContent = message("pdf.drawing", { drawn, total });
  } else if (stage === "failed") {
    status.textContent = message(`pdf.failure.${failure}`);
  } else if (stage === "ready") {
    status.textContent = message("pdf.ready");
  } else {
    status.textContent = "";
  }
}
