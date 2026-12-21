// The outline and number of each sheet, to draw on the map.
export function sheetFrameFeatures(frames) {
  const outlines = [];
  const numbers = [];
  for (const { number, level, area } of frames) {
    const { south, west, north, east } = area;
    const properties = { level, number: String(number) };
    const corners = [
      [west, south],
      [east, south],
      [east, north],
      [west, north],
      [west, south],
    ];
    outlines.push({
      type: "Feature",
      geometry: { type: "Polygon", coordinates: [corners] },
      properties,
    });
    const center = [(west + east) / 2, (south + north) / 2];
    numbers.push({ type: "Feature", geometry: { type: "Point", coordinates: center }, properties });
  }
  return {
    outlines: { type: "FeatureCollection", features: outlines },
    numbers: { type: "FeatureCollection", features: numbers },
  };
}
