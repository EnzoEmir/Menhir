let messages = {};

export async function loadMessages(language) {
  const response = await fetch(`/i18n/${language}.json`);
  messages = await response.json();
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
