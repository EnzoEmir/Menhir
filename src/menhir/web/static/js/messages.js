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
export function formatNumber(number, decimals) {
  const format = { minimumFractionDigits: decimals, maximumFractionDigits: decimals };
  return number.toLocaleString(currentLanguage, format);
}
