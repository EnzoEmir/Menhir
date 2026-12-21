const PATTERN_SIZE = 12;
// Drawn larger than shown, to stay sharp when printed.
const PATTERN_PIXEL_RATIO = 4;

const DRAW_PATTERN = {
  // Diagonal lines, the usual sign for water on black and white maps.
  "pattern-lines": (context) => {
    context.lineWidth = 0.7;
    context.beginPath();
    for (const offset of [-PATTERN_SIZE, 0, PATTERN_SIZE]) {
      context.moveTo(offset, PATTERN_SIZE);
      context.lineTo(offset + PATTERN_SIZE, 0);
    }
    context.stroke();
  },
  "pattern-dots": (context) => drawDots(context, [[3, 3]], 0.8),
  "pattern-dense-dots": (context) => drawDots(context, [[3, 3], [9, 9]], 1),
};

export const PATTERN_IDS = Object.keys(DRAW_PATTERN);

export function drawPattern(imageId) {
  const canvas = document.createElement("canvas");
  canvas.width = PATTERN_SIZE * PATTERN_PIXEL_RATIO;
  canvas.height = PATTERN_SIZE * PATTERN_PIXEL_RATIO;
  const context = canvas.getContext("2d");
  context.scale(PATTERN_PIXEL_RATIO, PATTERN_PIXEL_RATIO);
  context.fillStyle = "#000000";
  context.strokeStyle = "#000000";
  DRAW_PATTERN[imageId](context);
  const pixels = context.getImageData(0, 0, canvas.width, canvas.height);
  return { pixels, pixelRatio: PATTERN_PIXEL_RATIO };
}

function drawDots(context, positions, radius) {
  for (const [x, y] of positions) {
    context.beginPath();
    context.arc(x, y, radius, 0, 2 * Math.PI);
    context.fill();
  }
}
