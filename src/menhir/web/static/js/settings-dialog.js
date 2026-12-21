import { saveSettings } from "./api.js";
import { message } from "./messages.js";

const dialog = document.getElementById("settings-dialog");
const form = document.getElementById("settings-form");
const languageSelect = document.getElementById("settings-language");

let currentSettings = null;

export function connectSettingsDialog(settings) {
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
}

export function openSettingsDialog() {
  languageSelect.value = currentSettings.language;
  document.getElementById("settings-notice").textContent = "";
  dialog.showModal();
}

export function currentPrintStyle() {
  return currentSettings.print_style;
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
