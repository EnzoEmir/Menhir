# Menhir

**English** | [Português (Brasil)](README.pt-BR.md)

Menhir builds your own offline map of a city, to use on screen and on paper. Download the city once, mark the places that matter to you, and print it as a wall map or a street atlas that works without internet, power or a phone.

![The map of a city with places marked on it](docs/screenshots/en/map.jpg)

## What it does

- **Offline city map.** Pick a city and Menhir downloads its OpenStreetMap data and turns it into a map. This is the only step that needs internet. After that, the map works fully offline.
- **Your own places.** Mark home, family, meeting points and anything else, with a name, icon, color and notes.
- **Place search.** Find hospitals, pharmacies, supermarkets, police stations and more around a point, then choose which ones to keep. It searches the downloaded data, or the latest data online if you ask.
- **Wall map on A4 sheets.** Sheets that you cut and glue into one large map, with a plan of where each sheet goes, a 1 km grid across the whole map and an index of your places.
- **Street atlas on A4 paper.** An overview of the whole area and street-level pages of the parts you choose, with a page index, a 1 km grid, arrows to the next pages and an index of your places. Both print in color or black and white.
- **Up-to-date data.** Update a map with the latest OpenStreetMap data whenever you want, without losing your places.
- **Places on your phone.** Export your places for [Organic Maps](https://organicmaps.app/) (KML) or [OsmAnd](https://osmand.net/) (GPX).
- **English and Portuguese**, on screen and on paper.

Menhir runs on Windows 11 and on 64-bit Linux.

## Why "Menhir"?

A menhir is a stone raised by prehistoric people to mark a place. It is the oldest and most offline map marker there is.

## Install

No administrator rights are needed, and everything stays inside the project folder except for the menu shortcut. Download or clone this repository, open a terminal in its folder and run one command.

Windows 11, in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
```

Linux (Intel or AMD, 64-bit):

```bash
bash scripts/install.sh
```

Then open Menhir from the Start Menu or the applications menu. On Windows it opens in its own window. On Linux it opens in your web browser.

Plan for about 1 GB of disk space for the app and its tools, plus a few hundred MB for each region you download. If you move the folder, run the install command again.

## How to use

### Create a map

Open the maps menu, at the top left, and choose **New map**. Type the name of a city, check the area it covers and add a margin around it if you like. Menhir downloads the data and draws the map. The first time, this also downloads the tools that draw maps, so it can take a while.

### Add your places

Choose **Add place** and click on the map, or type the coordinates copied from another map app. Click a place to see it, edit it or delete it. **Layers**, at the top right, turns streets, names, water, green areas, metro and each kind of place on and off.

### Find places

Choose **Find places**, pick what to look for, the point to search around and how far away. The circle on the map shows the area being searched. Add the results you want to keep, one by one or all at once.

![Searching for hospitals around a place](docs/screenshots/en/search.jpg)

### Print the map

Choose **Print**. Every numbered rectangle on the map is an A4 sheet. The overview covers the whole map at a small scale. Draw street-level areas over the parts you want in detail, like your neighborhood. Then choose **Create PDF** and print it.

![Planning the printed sheets](docs/screenshots/en/print.jpg)

By default you get a wall map: sheets that you cut and glue into one large map for each area. The PDF starts with a plan of where each sheet goes. Each sheet has a large sheet number, cut marks and a striped strip that the next sheet covers, so the map lines up across the joins. The 1 km grid runs across the whole map, and the index of places gives the square of each place.

To carry the map instead, change **Format** to **Atlas (booklet)**. Each sheet then has a 1 km grid with letters and numbers that are the same on every sheet, arrows to the neighbor sheets, a scale bar, a legend and the page of the overview that shows it. The first page is an index of all sheets, and the last pages list your places with their page and square.

<img src="docs/screenshots/en/atlas.jpg" alt="A street-level sheet of the printed atlas" width="480">

### Take your places to your phone

Open the maps menu and choose **For Organic Maps (KML)** or **For OsmAnd (GPX)**. Send the file to your phone and open it with the app.

### Update the map

OpenStreetMap changes every day. To get the latest streets and places, open the maps menu and choose **Update map data**. The menu shows the date of the data you have. Your places, print areas and settings stay as they are, and if the update fails, the map keeps its previous data.

## Privacy

Your maps and places stay on your computer, in the `data` folder of the project. Menhir only goes online to:

- find a city by its name, with [Nominatim](https://nominatim.org/);
- download the map data of a region, from [Geofabrik](https://download.geofabrik.de/);
- download its tools the first time they are needed;
- search for the latest places online, only when you tick that option. The search area is sent to the [Overpass API](https://overpass-api.de/).

The app only listens on your own computer (`127.0.0.1`).

## Uninstall

In Menhir, open **Settings** and choose **Remove everything**. Menhir closes and deletes your maps, places and atlases, its settings, the tools it downloaded and the menu shortcut. Then delete the project folder.

Or close the app and run the command for your system. It asks before deleting your maps and places.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\uninstall.ps1
```

```bash
bash scripts/uninstall.sh
```

## Development

You need [uv](https://docs.astral.sh/uv/). Run these commands in PowerShell, from the project root:

```powershell
$env:UV_PYTHON_INSTALL_DIR = "$PWD\tools\python"
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\tools\playwright"
uv sync
uv run playwright install --only-shell chromium
uv run pytest
uv run ruff check
uv run ruff format --check
```

The first two lines keep the downloaded Python and test browser inside the project folder. The tests only use a small invented town, so they need no internet.

The app is a Python package (`src/menhir`): `core` does the map work with no interface, `api` is a local FastAPI server, and `web` is the interface, plain HTML, CSS and JavaScript with [MapLibre GL JS](https://maplibre.org/). Maps are drawn with [Planetiler](https://github.com/onthegomap/planetiler) in the [OpenMapTiles](https://openmaptiles.org/) schema, and the atlas is drawn by Chromium through [Playwright](https://playwright.dev/python/).

## License and credits

Menhir is available under the [MIT License](LICENSE). Third-party components are listed in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the Open Database License (ODbL). Map structure © [OpenMapTiles](https://openmaptiles.org/), under CC-BY 4.0. This repository does not include map data files. The screenshots show OpenStreetMap data, credited in each image. The places marked in them are public landmarks, used only as examples.
