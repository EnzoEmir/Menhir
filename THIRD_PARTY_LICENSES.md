# Third-party licenses

Components used by Menhir and their licenses. Only the ones under "Included in this repository" are part of it. The others are downloaded during setup.

## Included in this repository

Stored in `src/menhir/web/static/vendor/`, each one next to its license file.

| Component | License | Used for |
| --- | --- | --- |
| [MapLibre GL JS](https://github.com/maplibre/maplibre-gl-js) 6.23.0 | BSD-3-Clause | Interactive map |
| [PMTiles](https://github.com/protomaps/PMTiles) 4.5.0, bundles [fflate](https://github.com/101arrowz/fflate) (MIT) | BSD-3-Clause | Reading the local map file |
| [Maki](https://github.com/mapbox/maki) 8.2.0 icons | CC0-1.0 | Icons of the places |
| [Overpass](https://github.com/RedHatOfficial/Overpass) font | OFL-1.1 | Interface and map text |

## Development tools

| Component | License | Used for |
| --- | --- | --- |
| [uv](https://github.com/astral-sh/uv) and uv_build | MIT OR Apache-2.0 | Environment management and package build |
| [Ruff](https://github.com/astral-sh/ruff) | MIT | Linting and formatting |
| [pytest](https://github.com/pytest-dev/pytest) | MIT | Tests |
| [colorama](https://github.com/tartley/colorama) | BSD-3-Clause | pytest dependency |
| [iniconfig](https://github.com/pytest-dev/iniconfig) | MIT | pytest dependency |
| [packaging](https://github.com/pypa/packaging) | Apache-2.0 OR BSD-2-Clause | pytest dependency |
| [pluggy](https://github.com/pytest-dev/pluggy) | MIT | pytest dependency |
| [Pygments](https://github.com/pygments/pygments) | BSD-2-Clause | pytest dependency |
| [actions/checkout](https://github.com/actions/checkout) | MIT | Continuous integration |
| [setup-uv](https://github.com/astral-sh/setup-uv) | MIT | Continuous integration |

## Runtime

| Component | License | Used for |
| --- | --- | --- |
| [Python](https://www.python.org/) | PSF-2.0 | Language runtime |
| [httpx2](https://github.com/pydantic/httpx2) | BSD-3-Clause | City search and data downloads |
| [httpcore2](https://github.com/pydantic/httpx2) | BSD-3-Clause | httpx2 dependency |
| [truststore](https://github.com/sethmlarson/truststore) | MIT | httpx2 dependency |
| [anyio](https://github.com/agronholm/anyio) | MIT | httpx2 dependency |
| [certifi](https://github.com/certifi/python-certifi) | MPL-2.0 | pyosmium dependency |
| [h11](https://github.com/python-hyper/h11) | MIT | httpx2 dependency |
| [idna](https://github.com/kjd/idna) | BSD-3-Clause | httpx2 dependency |
| [typing_extensions](https://github.com/python/typing_extensions) | PSF-2.0 | httpx2 dependency |
| [Shapely](https://github.com/shapely/shapely) | BSD-3-Clause, bundles [GEOS](https://libgeos.org/) (LGPL-2.1) | Geometry |
| [NumPy](https://github.com/numpy/numpy) | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | Shapely dependency |
| [pyosmium](https://github.com/osmcode/pyosmium) | BSD-2-Clause | Reading and clipping OpenStreetMap data |
| [requests](https://github.com/psf/requests) | Apache-2.0 | pyosmium dependency |
| [urllib3](https://github.com/urllib3/urllib3) | MIT | pyosmium dependency |
| [charset-normalizer](https://github.com/jawah/charset_normalizer) | MIT | pyosmium dependency |
| [FastAPI](https://github.com/fastapi/fastapi) | MIT | Local server |
| [Starlette](https://github.com/Kludex/starlette) | BSD-3-Clause | FastAPI dependency |
| [Pydantic and pydantic-core](https://github.com/pydantic/pydantic) | MIT | FastAPI dependency |
| [annotated-types](https://github.com/annotated-types/annotated-types) | MIT | FastAPI dependency |
| [annotated-doc](https://github.com/fastapi/annotated-doc) | MIT | FastAPI dependency |
| [typing-inspection](https://github.com/pydantic/typing-inspection) | MIT | FastAPI dependency |
| [OpenTelemetry API](https://github.com/open-telemetry/opentelemetry-python) | Apache-2.0 | FastAPI dependency, turned off in Menhir |
| [Uvicorn](https://github.com/Kludex/uvicorn) | BSD-3-Clause | Local server |
| [click](https://github.com/pallets/click) | BSD-3-Clause | Uvicorn dependency |
| [pywebview](https://github.com/r0x0r/pywebview) | BSD-3-Clause | App window on Windows |
| [pythonnet](https://github.com/pythonnet/pythonnet) | MIT | pywebview dependency |
| [clr-loader](https://github.com/pythonnet/clr-loader) | MIT | pywebview dependency |
| [cffi](https://github.com/python-cffi/cffi) | MIT-0 | pywebview dependency |
| [pycparser](https://github.com/eliben/pycparser) | BSD-3-Clause | pywebview dependency |
| [bottle](https://github.com/bottlepy/bottle) | MIT | pywebview dependency |
| [proxy_tools](https://github.com/jtushman/proxy_tools) | MIT | pywebview dependency |
| [Playwright](https://github.com/microsoft/playwright-python) | Apache-2.0 | Drawing the atlas sheets, and interface tests |
| [greenlet](https://github.com/python-greenlet/greenlet) | MIT AND PSF-2.0 | Playwright dependency |

## External tools

Downloaded from their official releases into `tools/` and run as separate programs. Menhir does not distribute them.

| Component | License | Used for |
| --- | --- | --- |
| [Eclipse Temurin](https://adoptium.net/) (Java runtime) | GPL-2.0 with Classpath Exception | Running Planetiler |
| [Planetiler](https://github.com/onthegomap/planetiler) | Apache-2.0 | Vector map generation |
| [Chromium](https://www.chromium.org/) headless shell | BSD-3-Clause | Drawing the atlas sheets and making the PDF, downloaded by Playwright on first use |

## Online services

| Service | Terms | Used for |
| --- | --- | --- |
| [Nominatim](https://nominatim.org/) | [Usage policy](https://operations.osmfoundation.org/policies/nominatim/), data under ODbL | City search |
| [Geofabrik](https://download.geofabrik.de/) | Data under ODbL | OpenStreetMap regional extracts |
| [Overpass API](https://overpass-api.de/) | [Usage policy](https://dev.overpass-api.de/overpass-doc/en/preface/commons.html), data under ODbL | Optional online search for the latest places |

## Map schema and shapes

| Component | License | Used for |
| --- | --- | --- |
| [OpenMapTiles schema](https://openmaptiles.org/schema/) | CC-BY-4.0, requires the credit "© OpenMapTiles" on every map | Structure of the generated map |
| [Natural Earth](https://www.naturalearthdata.com/) | Public domain | Low zoom shapes, downloaded by Planetiler |
| OpenStreetMap water polygons and lake centerlines | ODbL | Sea and lake names, downloaded by Planetiler |
