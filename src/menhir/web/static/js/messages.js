let messages = {};
let currentLanguage = "en";

export async function loadMessages(language) {
  const response = await fetch(`/i18n/${language}.json`);
  messages = await response.json();
  currentLanguage = language;
  document.documentElement.lang = language;
  for (const element of document.querySelectorAll("[data-message]")) {
    element.textContent = message(element.dataset.message);
  }
  // Buttons that show only an icon still need a name for screen readers and a tooltip.
  for (const element of document.querySelectorAll("[data-message-label]")) {
    element.setAttribute("aria-label", message(element.dataset.messageLabel));
    element.title = element.getAttribute("aria-label");
  }
}

export function message(key, values = {}) {
  const text = messages[key];
  if (text === undefined) {
    throw new Error(`missing message: ${key}`);
  }
  return text.replace(/\{(\w+)\}/g, (_, name) => values[name]);
}

// Picks the message for "1 sheet" or "2 sheets", following the grammar of the language.
export function countMessage(key, count, values = {}) {
  const pluralForm = new Intl.PluralRules(currentLanguage).select(count);
  const formKey = `${key}.${pluralForm}` in messages ? `${key}.${pluralForm}` : `${key}.other`;
  return message(formKey, { count, ...values });
}

export function language() {
  return currentLanguage;
}

// Uses the decimal separator of the language, like 1.5 in English and 1,5 in Portuguese.
// isoDate is a day like "2026-12-18", shown as a date in the language of the interface.
export function formatDate(isoDate) {
  // In UTC, so that the day does not move to the day before in time zones behind it.
  const format = { dateStyle: "long", timeZone: "UTC" };
  return new Date(isoDate).toLocaleDateString(currentLanguage, format);
}

export function formatNumber(number, decimals) {
  const format = { minimumFractionDigits: decimals, maximumFractionDigits: decimals };
  return number.toLocaleString(currentLanguage, format);
}
