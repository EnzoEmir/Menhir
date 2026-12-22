import { removeEverything, saveSettings } from "./api.js";
import { confirmAction } from "./confirm-dialog.js";
import { message } from "./messages.js";

const dialog = document.getElementById("settings-dialog");
const form = document.getElementById("settings-form");
const languageSelect = document.getElementById("settings-language");

let currentSettings = null;

export function connectSettingsDialog(settings, reportErrors) {
  currentSettings = settings;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const notice = document.getElementById("settings-notice");
    try {
      await saveSettings({ ...currentSettings, language: languageSelect.value });
      // Reloading is the simplest way to show every text in the new language.
      location.reload();
    } catch (error) {
      console.error(error);
      notice.textContent = message(error.messageKey ?? "error.unexpected");
    }
  });
  document.getElementById("close-settings").addEventListener("click", () => dialog.close());
  document.getElementById("remove-everything").addEventListener("click", () => {
    dialog.close();
    reportErrors(removeAfterConfirmation);
  });
}

async function removeAfterConfirmation() {
  const isConfirmed = await confirmAction({
    title: message("remove_everything.question"),
    text: message("remove_everything.text"),
    confirmLabel: message("remove_everything.confirm"),
  });
  if (!isConfirmed) {
    return;
  }
  await removeEverything();
  // The window closes by itself. A browser tab cannot, so it says what happened.
  const farewell = document.createElement("main");
  farewell.className = "farewell";
  const title = document.createElement("h1");
  title.textContent = message("remove_everything.done");
  const text = document.createElement("p");
  text.textContent = message("remove_everything.finish");
  farewell.append(title, text);
  document.body.replaceChildren(farewell);
}

export function openSettingsDialog() {
  languageSelect.value = currentSettings.language;
  document.getElementById("settings-notice").textContent = "";
  dialog.showModal();
}

export function currentPrintStyle() {
  return currentSettings.print_style;
}

export function currentPrintFormat() {
  return currentSettings.print_format;
}

export async function rememberPrintFormat(printFormat) {
  currentSettings = { ...currentSettings, print_format: printFormat };
  await saveSettings(currentSettings);
}

export async function rememberPrintStyle(printStyle) {
  currentSettings = { ...currentSettings, print_style: printStyle };
  await saveSettings(currentSettings);
}

// Keeps the layers that the person turned off, to show the map the same way next time.
export async function rememberHiddenLayers(hiddenLayerGroups) {
  currentSettings = { ...currentSettings, hidden_layer_groups: hiddenLayerGroups };
  await saveSettings(currentSettings);
}
