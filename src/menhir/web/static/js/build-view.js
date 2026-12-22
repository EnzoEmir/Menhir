import { readBuild } from "./api.js";
import { message } from "./messages.js";

const MILLISECONDS_BETWEEN_UPDATES = 1000;
const BYTES_PER_MEGABYTE = 1_000_000;

let isShowingUpdate = false;

// An update keeps the previous map, so cancelling it must not delete the map.
export function isFollowingUpdate() {
  return isShowingUpdate;
}

// Shows the progress until the build ends. Returns null if isStillOnScreen says to stop earlier.
export async function followBuild(mapId, isStillOnScreen) {
  showKind(false);
  showProgress({ stage: "installing_tools" });
  while (isStillOnScreen()) {
    const build = await readBuild(mapId);
    if (!isStillOnScreen()) {
      return null;
    }
    if (build.status !== "processing") {
      return build;
    }
    showKind(build.is_update);
    if (build.progress) {
      showProgress(build.progress);
    }
    await new Promise((resolve) => setTimeout(resolve, MILLISECONDS_BETWEEN_UPDATES));
  }
  return null;
}

function showKind(isUpdate) {
  isShowingUpdate = isUpdate;
  const prefix = isUpdate ? "update" : "build";
  document.getElementById("build-title").textContent = message(`${prefix}.title`);
  document.getElementById("build-hint").textContent = message(`${prefix}.hint`);
  document.getElementById("cancel-build").textContent = message(`${prefix}.cancel`);
}

function showProgress({ stage, downloaded_bytes: downloadedBytes, total_bytes: totalBytes }) {
  let state = "done";
  for (const stageItem of document.querySelectorAll("[data-stage]")) {
    if (stageItem.dataset.stage === stage) {
      stageItem.dataset.state = "current";
      stageItem.setAttribute("aria-current", "step");
      state = "waiting";
    } else {
      stageItem.dataset.state = state;
      stageItem.removeAttribute("aria-current");
    }
  }
  showDownload(downloadedBytes, totalBytes);
}

function showDownload(downloadedBytes, totalBytes) {
  const progressBar = document.getElementById("build-progress");
  const progressText = document.getElementById("build-progress-text");
  if (!totalBytes) {
    // Without a value, the bar shows that work is going on, but not how much is left.
    progressBar.removeAttribute("value");
    progressText.textContent = "";
    return;
  }
  progressBar.value = downloadedBytes / totalBytes;
  progressText.textContent = message("build.downloaded", {
    downloaded: Math.round(downloadedBytes / BYTES_PER_MEGABYTE),
    total: Math.round(totalBytes / BYTES_PER_MEGABYTE),
  });
}
