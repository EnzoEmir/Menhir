// Lays out the atlas PDF around the map images drawn by renderer.py.
import { readSettings } from "./api.js";
import { THEMES } from "./map-style.js";
import { formatNumber, loadMessages, message } from "./messages.js";

const ATTRIBUTION = "© OpenMapTiles © OpenStreetMap contributors";
const SVG = "http://www.w3.org/2000/svg";
const NICE_SCALE_BAR_METERS = [
  10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000, 20000, 25000, 50000,
];
const MAX_SCALE_BAR_MM = 40;
// Labels of narrower squares would overlap their neighbors.
const MIN_LABELED_SQUARE_MM = 4;
const ARROW_DIRECTIONS = { north: 0, east: 90, south: 180, west: 270 };
// The pages of the list of places have no map, only the footer of the sheets.
const PLACES_LAYOUT = { margin_mm: 10, footer_mm: 18 };

async function buildAtlas() {
  const settings = await readSettings();
  await loadMessages(settings.language);
  const atlas = await (await fetch("/print-atlas/data")).json();
  const theme = THEMES[settings.print_style];
  const isWallMap = atlas.format === "wall_map";
  document.body.append(createIndexSheet(atlas, theme));
  if (isWallMap) {
    document.body.append(
      createAssemblySheet(atlas),
      ...atlas.sheets.map((sheet) => createWallMapSheet(sheet, atlas)),
    );
  } else {
    document.body.append(...atlas.sheets.map((sheet) => createSheet(sheet, atlas.map_name, theme)));
  }
  // The list of places is measured as it is laid out, so it needs the final font.
  await document.fonts.load('800 8pt "Overpass"');
  addPlacesIndex(atlas.places, atlas.map_name, atlas.sheets.length + 1, isWallMap);
  await document.fonts.ready;
  await Promise.all(Array.from(document.images, (image) => image.decode()));
  document.body.dataset.ready = "yes";
}

function createSheet(sheet, mapName, theme) {
  const { layout } = sheet;
  const section = createElement("section", `sheet ${sheet.orientation}`);
  const frame = createMapFrame(layout, `/print-atlas/sheets/${sheet.number}`);
  frame.append(createGridLines(sheet.grid, layout));
  for (const [direction, pageNumber] of Object.entries(sheet.neighbors)) {
    frame.append(createContinuation(direction, pageNumber));
  }
  section.append(frame, ...createGridLabels(sheet.grid, layout));

  const about = createElement("div");
  about.append(createElement("div", "map-name", mapName));
  if (sheet.overview_page) {
    about.append(
      createElement("div", "", message("atlas.overview_page", { page: sheet.overview_page })),
    );
  }
  about.append(createElement("div", "credits", ATTRIBUTION));
  const footer = createFooter(layout);
  footer.append(
    about,
    createLegend(theme),
    createScale(sheet.scale),
    createNorthArrow(),
    createElement("div", "page-number", String(sheet.number)),
  );
  section.append(footer);
  return section;
}

function createIndexSheet(atlas, theme) {
  const { layout } = atlas.index;
  const section = createElement("section", "sheet landscape index");
  const title = createElement("h1", "", atlas.map_name);
  title.append(createElement("span", "", message("atlas.index_title")));
  title.style.left = `${layout.margin_mm}mm`;
  title.style.top = `${layout.margin_mm - 7}mm`;
  const frame = createMapFrame(layout, "/print-atlas/sheets/index");

  const notes = createElement("div", "index-notes");
  notes.style.left = `${layout.margin_mm}mm`;
  notes.style.right = `${layout.margin_mm}mm`;
  notes.style.bottom = `${layout.margin_mm}mm`;
  notes.style.height = `${layout.footer_mm - 4}mm`;
  const howTo = createElement("div");
  howTo.append(
    createElement(
      "h2",
      "",
      message(atlas.format === "wall_map" ? "wall_map.how_to_title" : "atlas.how_to_title"),
    ),
    createElement(
      "p",
      "",
      message(atlas.format === "wall_map" ? "wall_map.how_to_sheets" : "atlas.how_to_sheets"),
    ),
    createElement("p", "", message("atlas.how_to_squares")),
    createElement("p", "credits", ATTRIBUTION),
  );
  const legend = createElement("div");
  legend.append(createElement("h2", "", message("atlas.legend")), createLegend(theme));
  notes.append(howTo, legend);
  section.append(title, frame, notes);
  return section;
}

// The list fills as many pages as it needs, so each page is filled before the next is made.
function addPlacesIndex(places, mapName, firstPageNumber, isWallMap) {
  let pageNumber = firstPageNumber;
  let columns = null;
  for (const place of places) {
    const entry = createPlaceEntry(place, isWallMap);
    if (columns) {
      columns.append(entry);
    }
    if (!columns || overflows(columns)) {
      columns = addPlacesPage(mapName, pageNumber, pageNumber === firstPageNumber, isWallMap);
      pageNumber += 1;
      columns.append(entry);
    }
  }
}

function addPlacesPage(mapName, pageNumber, isFirst, isWallMap) {
  const section = createElement("section", "sheet portrait places");
  if (isFirst) {
    const title = createElement("h1", "", message("atlas.places_title"));
    const howTo = message(isWallMap ? "wall_map.places_how_to" : "atlas.places_how_to");
    section.append(title, createElement("p", "places-how-to", howTo));
  }
  const columns = createElement("div", `places-columns${isFirst ? " first" : ""}`);
  const about = createElement("div");
  about.append(
    createElement("div", "map-name", mapName),
    createElement("div", "credits", ATTRIBUTION),
  );
  const footer = createFooter(PLACES_LAYOUT);
  footer.append(about, createElement("div", "page-number", String(pageNumber)));
  section.append(columns, footer);
  document.body.append(section);
  return columns;
}

// On a wall map the sheets disappear into one map, so only the square matters.
function createPlaceEntry(place, isWallMap) {
  const entry = createElement("div", "place");
  entry.append(createElement("span", "place-name", place.name), createElement("span", "place-leader"));
  if (!isWallMap) {
    entry.append(createElement("span", "place-page", String(place.page)));
  }
  entry.append(createElement("span", "place-square", place.square));
  return entry;
}

// Past its last column, the list grows sideways into columns that do not fit the page.
function overflows(columns) {
  return columns.scrollWidth > columns.clientWidth + 1;
}

function createAssemblySheet(atlas) {
  const section = createElement("section", "sheet portrait assembly");
  section.append(createElement("h1", "", message("wall_map.assembly_title")));
  const steps = createElement("ol", "assembly-steps");
  for (const step of ["order", "cut", "overlap", "glue"]) {
    steps.append(createElement("li", "", message(`wall_map.step_${step}`)));
  }
  section.append(steps);
  const firstSheets = atlas.areas.map(({ first_page: page }) => atlas.sheets[page - 1]);
  atlas.areas.forEach((area, position) => {
    section.append(createAssemblyPlan(area, firstSheets[position].layout, atlas.overlap_mm));
  });
  section.append(createElement("p", "credits", ATTRIBUTION));
  return section;
}

// The sheets of one area as numbered boxes, in the order they go on the wall.
function createAssemblyPlan(area, layout, overlapMm) {
  const { map_width_mm: sheetWidth, map_height_mm: sheetHeight } = layout;
  const widthCm = (area.columns * sheetWidth - (area.columns - 1) * overlapMm) / 10;
  const heightCm = (area.rows * sheetHeight - (area.rows - 1) * overlapMm) / 10;
  const plan = createElement("div", "assembly-plan");
  const name =
    area.level === "regional"
      ? message("wall_map.overview_plan", { scale: formatNumber(area.scale, 0) })
      : message("wall_map.detail_plan", {
          number: area.detail_number,
          scale: formatNumber(area.scale, 0),
        });
  const size = message("wall_map.plan_size", {
    rows: area.rows,
    columns: area.columns,
    width: formatNumber(widthCm, 0),
    height: formatNumber(heightCm, 0),
  });
  const title = createElement("h2", "", name);
  title.append(createElement("span", "", size));
  // Small enough for the plan to fit across the page and not take it all.
  const boxScale = Math.min(170 / (area.columns * sheetWidth), 80 / (area.rows * sheetHeight), 0.12);
  const boxes = createElement("div", "assembly-boxes");
  boxes.style.gridTemplateColumns = `repeat(${area.columns}, ${sheetWidth * boxScale}mm)`;
  boxes.style.gridAutoRows = `${sheetHeight * boxScale}mm`;
  for (let offset = 0; offset < area.rows * area.columns; offset += 1) {
    boxes.append(createElement("span", "", String(area.first_page + offset)));
  }
  plan.append(title, boxes);
  return plan;
}

function createWallMapSheet(sheet, atlas) {
  const { layout, row, column, rows, columns } = sheet;
  const section = createElement("section", `sheet ${sheet.orientation} wall-map`);
  const frame = createMapFrame(layout, `/print-atlas/sheets/${sheet.number}`);
  frame.append(createGridLines(sheet.grid, layout));
  const hasNeighborBelow = row < rows - 1;
  const hasNeighborRight = column < columns - 1;
  const label = createSheetLabel(sheet, atlas.areas[sheet.area_number - 1]);
  // The strip that the next sheet covers: what is written there disappears once glued.
  if (hasNeighborBelow) {
    frame.append(createGlueStrip("bottom", atlas.overlap_mm, label));
  }
  if (hasNeighborRight) {
    frame.append(createGlueStrip("right", atlas.overlap_mm, hasNeighborBelow ? null : label));
  }
  if (!hasNeighborBelow && !hasNeighborRight) {
    frame.append(createCornerBox(sheet, atlas.map_name, label));
  }
  section.append(frame);
  section.append(...createOuterGridLabels(sheet));
  section.append(...createCutMarks(layout, row > 0, column > 0));
  return section;
}

function areaName(area) {
  return area.level === "regional"
    ? message("wall_map.overview_name")
    : message("wall_map.detail_name", { number: area.detail_number });
}

// Big enough to find the right sheet in a pile, with the number the assembly plan shows.
function createSheetLabel(sheet, area) {
  const label = createElement("div", "sheet-label");
  const number = createElement("div", "sheet-number");
  number.append(
    createElement("span", "", message("wall_map.sheet")),
    createElement("strong", "", String(sheet.number)),
  );
  const place = createElement("div", "sheet-place");
  place.append(
    createElement("span", "", areaName(area)),
    createElement(
      "span",
      "",
      message("wall_map.sheet_place", { row: sheet.row + 1, column: sheet.column + 1 }),
    ),
  );
  label.append(number, place);
  return label;
}

function createGlueStrip(side, overlapMm, label) {
  const strip = createElement("div", `glue-strip ${side}`);
  strip.style[side === "bottom" ? "height" : "width"] = `${overlapMm}mm`;
  if (label) {
    strip.append(label);
  }
  const text = createElement("span");
  text.append(createElement("strong", "", message("wall_map.glue_strip")));
  if (label) {
    text.append(` · ${ATTRIBUTION}`);
  }
  strip.append(text);
  return strip;
}

// Scale, north and credits, in the corner of the finished map.
function createCornerBox(sheet, mapName, label) {
  const box = createElement("div", "corner-box");
  const about = createElement("div");
  about.append(
    createElement("div", "map-name", mapName),
    createElement("div", "credits", ATTRIBUTION),
  );
  box.append(label, about, createScale(sheet.scale), createNorthArrow());
  return box;
}

// Grid labels only around the finished map, where no other sheet covers them.
function createOuterGridLabels(sheet) {
  const { grid, layout, row, column, rows, columns } = sheet;
  const margin = layout.margin_mm;
  const labels = [];
  const squareColumns = squaresBetween(grid.first_column_label, grid.columns, layout.map_width_mm);
  for (const { center, label } of squareColumns) {
    if (row === 0) {
      labels.push(placeLabel(label, margin + center, margin - 2.5));
    }
    if (row === rows - 1) {
      labels.push(placeLabel(label, margin + center, margin + layout.map_height_mm + 2.5));
    }
  }
  const squareRows = squaresBetween(grid.first_row_label, grid.rows, layout.map_height_mm);
  for (const { center, label } of squareRows) {
    if (column === 0) {
      labels.push(placeLabel(label, margin - 3, margin + center));
    }
    if (column === columns - 1) {
      labels.push(placeLabel(label, margin + layout.map_width_mm + 3, margin + center));
    }
  }
  return labels;
}

// Short lines in the white edge, on the line where the sheet is cut.
function createCutMarks(layout, cutsTop, cutsLeft) {
  const { margin_mm: margin, map_width_mm: width, map_height_mm: height } = layout;
  const paperWidth = width + 2 * margin;
  const paperHeight = height + 2 * margin;
  const svg = createSvg("svg", {
    class: "cut-marks",
    viewBox: `0 0 ${paperWidth} ${paperHeight}`,
  });
  const markLength = margin - 2;
  if (cutsLeft) {
    svg.append(
      createSvg("line", { x1: margin, y1: 0, x2: margin, y2: markLength }),
      createSvg("line", { x1: margin, y1: paperHeight, x2: margin, y2: paperHeight - markLength }),
    );
  }
  if (cutsTop) {
    svg.append(
      createSvg("line", { x1: 0, y1: margin, x2: markLength, y2: margin }),
      createSvg("line", { x1: paperWidth, y1: margin, x2: paperWidth - markLength, y2: margin }),
    );
  }
  const marks = [svg];
  if (cutsLeft || cutsTop) {
    // In the corner, where no grid label goes.
    const label = createElement("span", "cut-label", message("wall_map.cut"));
    label.style.left = "3.5mm";
    label.style.top = "3.5mm";
    marks.push(label);
  }
  return marks;
}

function createMapFrame(layout, imageAddress) {
  const frame = createElement("div", "map-frame");
  frame.style.left = `${layout.margin_mm}mm`;
  frame.style.top = `${layout.margin_mm}mm`;
  frame.style.width = `${layout.map_width_mm}mm`;
  frame.style.height = `${layout.map_height_mm}mm`;
  const image = createElement("img");
  image.src = imageAddress;
  image.alt = "";
  frame.append(image);
  return frame;
}

function createFooter(layout) {
  const footer = createElement("footer");
  footer.style.left = `${layout.margin_mm}mm`;
  footer.style.right = `${layout.margin_mm}mm`;
  footer.style.bottom = `${layout.margin_mm}mm`;
  footer.style.height = `${layout.footer_mm - 2}mm`;
  return footer;
}

function createGridLines(grid, layout) {
  const { map_width_mm: width, map_height_mm: height } = layout;
  const svg = createSvg("svg", { class: "grid", viewBox: `0 0 ${width} ${height}` });
  for (const { position } of grid.columns) {
    const x = position * width;
    svg.append(createSvg("line", { x1: x, y1: 0, x2: x, y2: height }));
  }
  for (const { position } of grid.rows) {
    const y = position * height;
    svg.append(createSvg("line", { x1: 0, y1: y, x2: width, y2: y }));
  }
  return svg;
}

// Letters above the map and numbers to its left, in the middle of each square.
function createGridLabels(grid, layout) {
  const labels = [];
  const columns = squaresBetween(grid.first_column_label, grid.columns, layout.map_width_mm);
  // Only above the map, since the footer is below it.
  for (const { center, label } of columns) {
    labels.push(placeLabel(label, layout.margin_mm + center, layout.margin_mm - 2.5));
  }
  const rows = squaresBetween(grid.first_row_label, grid.rows, layout.map_height_mm);
  for (const { center, label } of rows) {
    labels.push(
      placeLabel(label, layout.margin_mm - 3, layout.margin_mm + center),
      placeLabel(label, layout.margin_mm + layout.map_width_mm + 3, layout.margin_mm + center),
    );
  }
  return labels;
}

function squaresBetween(firstLabel, lines, lengthMm) {
  const starts = [0, ...lines.map(({ position }) => position)];
  const ends = [...lines.map(({ position }) => position), 1];
  const labels = [firstLabel, ...lines.map(({ label }) => label)];
  return labels
    .map((label, position) => ({
      label,
      sizeMm: (ends[position] - starts[position]) * lengthMm,
      center: ((starts[position] + ends[position]) / 2) * lengthMm,
    }))
    .filter(({ sizeMm }) => sizeMm >= MIN_LABELED_SQUARE_MM);
}

function placeLabel(text, leftMm, topMm) {
  const label = createElement("span", "grid-label", text);
  label.style.left = `${leftMm}mm`;
  label.style.top = `${topMm}mm`;
  return label;
}

function createContinuation(direction, pageNumber) {
  const box = createElement("span", `continues ${direction}`);
  const arrow = createSvg("svg", { viewBox: "0 0 10 10" });
  arrow.append(
    createSvg("path", {
      d: "M5 0 10 9H0Z",
      transform: `rotate(${ARROW_DIRECTIONS[direction]} 5 5)`,
    }),
  );
  box.append(arrow, message("atlas.page", { page: pageNumber }));
  return box;
}

function createScale(scale) {
  const metersPerMm = scale / 1000;
  const barMeters = NICE_SCALE_BAR_METERS.filter((meters) => meters / metersPerMm <= MAX_SCALE_BAR_MM)
    .at(-1);
  const barMm = barMeters / metersPerMm;
  const svg = createSvg("svg", { viewBox: `0 0 ${barMm + 1} 4`, width: `${barMm + 1}mm` });
  svg.append(
    createSvg("rect", { x: 0.5, y: 1, width: barMm / 2, height: 1.6, fill: "#000000" }),
    createSvg("rect", {
      x: 0.5,
      y: 1,
      width: barMm,
      height: 1.6,
      fill: "none",
      stroke: "#000000",
      "stroke-width": 0.3,
    }),
  );
  const distance =
    barMeters >= 1000
      ? message("atlas.kilometers", { distance: formatNumber(barMeters / 1000, barMeters % 1000 ? 1 : 0) })
      : message("atlas.meters", { distance: barMeters });
  const scaleText = message("print.scale_value", { scale: formatNumber(scale, 0) });
  const ends = createElement("div", "scale-ends");
  ends.style.width = `${barMm + 1}mm`;
  ends.append(createElement("span", "", "0"), createElement("span", "", distance));
  const block = createElement("div", "scale");
  block.append(svg, ends, scaleText);
  return block;
}

function createNorthArrow() {
  const svg = createSvg("svg", { class: "north-arrow", viewBox: "0 0 20 30" });
  svg.append(
    createSvg("path", { d: "M10 0 18 22 10 17 2 22Z", fill: "#000000" }),
    createSvg("text", {
      x: 10,
      y: 30,
      "text-anchor": "middle",
      "font-size": 9,
      "font-weight": 800,
    }),
  );
  svg.lastChild.textContent = message("atlas.north");
  return svg;
}

function createLegend(theme) {
  const legend = createElement("div", "legend");
  const roads = [
    ["atlas.legend.highway", theme.highway, theme.highwayEdge, 1.8],
    ["atlas.legend.main_road", theme.primaryRoad, theme.mainRoadEdge, 1.4],
    ["atlas.legend.street", theme.minorRoad, theme.minorRoadEdge, 1],
  ];
  for (const [key, fill, edge, width] of roads) {
    legend.append(legendItem(key, roadSample(fill, edge, width)));
  }
  legend.append(
    legendItem("atlas.legend.metro", lineSample(theme.metro, 0.9, theme.metroDashes)),
    legendItem("atlas.legend.railway", lineSample(theme.railway, 0.5, [2, 1])),
    legendItem("atlas.legend.water", areaSample(theme.water, theme.waterEdge, theme.patterns.water)),
    legendItem("atlas.legend.green", areaSample(theme.wood, theme.wood, theme.patterns.wood)),
    legendItem("atlas.legend.square", lineSample("#737373", 0.3, null)),
  );
  return legend;
}

function legendItem(key, sample) {
  const item = createElement("div", "legend-item");
  item.append(sample, message(key));
  return item;
}

function roadSample(fill, edge, width) {
  const svg = createSvg("svg", { viewBox: "0 0 14 6" });
  svg.append(
    createSvg("line", { x1: 0, y1: 3, x2: 14, y2: 3, stroke: edge, "stroke-width": width + 0.6 }),
    createSvg("line", { x1: 0, y1: 3, x2: 14, y2: 3, stroke: fill, "stroke-width": width }),
  );
  return svg;
}

function lineSample(color, width, dashes) {
  const svg = createSvg("svg", { viewBox: "0 0 14 6" });
  const line = createSvg("line", { x1: 0, y1: 3, x2: 14, y2: 3, stroke: color, "stroke-width": width });
  if (dashes) {
    line.setAttribute("stroke-dasharray", dashes.map((dash) => dash * width * 2).join(" "));
  }
  svg.append(line);
  return svg;
}

function areaSample(fill, edge, pattern) {
  const svg = createSvg("svg", { viewBox: "0 0 14 6" });
  // A pattern replaces the color on the map, so the sample must not show the color either.
  const background = pattern ? "#ffffff" : fill;
  svg.append(
    createSvg("rect", {
      x: 0.3,
      y: 0.3,
      width: 13.4,
      height: 5.4,
      fill: background,
      stroke: edge,
      "stroke-width": 0.3,
    }),
  );
  if (pattern === "pattern-lines") {
    for (let x = -6; x < 14; x += 2) {
      svg.append(createSvg("line", { x1: x, y1: 6, x2: x + 6, y2: 0, stroke: "#000000", "stroke-width": 0.2 }));
    }
  } else if (pattern) {
    for (let x = 1.5; x < 14; x += 3) {
      for (let y = 1.5; y < 6; y += 3) {
        svg.append(createSvg("circle", { cx: x, cy: y, r: 0.35, fill: "#000000" }));
      }
    }
  }
  return svg;
}

function createElement(tagName, className = "", text = "") {
  const element = document.createElement(tagName);
  element.className = className;
  element.textContent = text;
  return element;
}

function createSvg(tagName, attributes) {
  const element = document.createElementNS(SVG, tagName);
  for (const [name, value] of Object.entries(attributes)) {
    element.setAttribute(name, value);
  }
  return element;
}

buildAtlas();
