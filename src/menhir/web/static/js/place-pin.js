export const PLACE_ICONS = [
  "home",
  "heart",
  "star",
  "marker",
  "residential-community",
  "suitcase",
  "school",
  "hospital",
  "doctor",
  "pharmacy",
  "veterinary",
  "grocery",
  "fuel",
  "police",
  "fire-station",
  "drinking-water",
  "shelter",
  "bank",
  "place-of-worship",
  "parking",
  "bus",
  "telephone",
];

// Dark enough for the white icon to stand out on all of them.
export const PLACE_COLORS = {
  red: "#c0392b",
  orange: "#c2570c",
  green: "#2e7d32",
  teal: "#00796b",
  blue: "#1565c0",
  purple: "#7b3fa0",
  pink: "#c2185b",
  gray: "#4a5559",
};

// Drawn larger than shown, to stay sharp on dense screens and on paper.
export const PIN_PIXEL_RATIO = 4;

const PIN_WIDTH = 32;
const PIN_HEIGHT = 40;
const ICON_SIZE = 17;
const EDGE_WIDTH = 2;

export function iconAddress(icon) {
  return `/static/vendor/maki-8.2.0/${icon}.svg`;
}

export async function drawPin(icon, color) {
  const iconImage = await loadWhiteIcon(icon);
  const canvas = document.createElement("canvas");
  canvas.width = PIN_WIDTH * PIN_PIXEL_RATIO;
  canvas.height = PIN_HEIGHT * PIN_PIXEL_RATIO;
  canvas.style.width = `${PIN_WIDTH}px`;
  canvas.style.height = `${PIN_HEIGHT}px`;

  const context = canvas.getContext("2d");
  context.scale(PIN_PIXEL_RATIO, PIN_PIXEL_RATIO);
  tracePin(context);
  context.fillStyle = color;
  context.fill();
  context.lineWidth = EDGE_WIDTH;
  context.strokeStyle = "#ffffff";
  context.stroke();
  const iconOffset = (PIN_WIDTH - ICON_SIZE) / 2;
  context.drawImage(iconImage, iconOffset, iconOffset, ICON_SIZE, ICON_SIZE);
  return canvas;
}

function tracePin(context) {
  const center = PIN_WIDTH / 2;
  const radius = center - EDGE_WIDTH / 2;
  const tipHalfAngle = Math.PI / 5;
  context.beginPath();
  context.arc(center, center, radius, Math.PI / 2 + tipHalfAngle, Math.PI / 2 - tipHalfAngle);
  context.lineTo(center, PIN_HEIGHT - EDGE_WIDTH);
  context.closePath();
}

async function loadWhiteIcon(icon) {
  const blackIcon = new Image();
  blackIcon.src = iconAddress(icon);
  await blackIcon.decode();
  const canvas = document.createElement("canvas");
  canvas.width = ICON_SIZE * PIN_PIXEL_RATIO;
  canvas.height = ICON_SIZE * PIN_PIXEL_RATIO;
  const context = canvas.getContext("2d");
  context.drawImage(blackIcon, 0, 0, canvas.width, canvas.height);
  context.globalCompositeOperation = "source-in";
  context.fillStyle = "#ffffff";
  context.fillRect(0, 0, canvas.width, canvas.height);
  return canvas;
}
