# Menhir

**English** | [Português (Brasil)](README.pt-BR.md)

Menhir is a desktop app for building your own offline map of a city, to use on screen and on paper.

> **Status:** early development. There is no usable version yet.

## Planned features

- Download and process OpenStreetMap data for one city. This is the only step that needs internet.
- Browse an interactive map that works fully offline.
- Add your own places, with name, icon, color and notes.
- Search for hospitals, pharmacies, supermarkets and more, and choose which ones to keep.
- Print a street atlas on A4 sheets.
- Export your places to mobile map apps (KML and GPX).

Menhir targets Windows 11 and Linux.

## Why "Menhir"?

A menhir is a stone raised by prehistoric people to mark a place. It is the oldest and most offline map marker there is.

## Install

No administrator rights are needed, and everything stays inside the project folder except for the shortcut. Download or clone this repository, open a terminal in its folder and run one command.

Windows 11, in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
```

Linux (Intel or AMD, 64-bit):

```bash
bash scripts/install.sh
```

Then open Menhir from the Start Menu or the applications menu. On Linux it opens in your web browser.

If you move the folder, run the command again.

## Uninstall

Close the app and run the command for your system. It asks before deleting your maps and places.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\uninstall.ps1
```

```bash
bash scripts/uninstall.sh
```

Then delete the project folder.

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

The first two lines keep the downloaded Python and test browser inside the project folder.

## License

Menhir is available under the [MIT License](LICENSE). Third-party components are listed in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the Open Database License (ODbL). This repository does not include any map data.
