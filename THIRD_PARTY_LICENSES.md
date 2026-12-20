# Third-party licenses

Components used by Menhir and their licenses. None of them are included in this repository: they are downloaded during setup.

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
| [httpx](https://github.com/encode/httpx) | BSD-3-Clause | City search and data downloads |
| [httpcore](https://github.com/encode/httpcore) | BSD-3-Clause | httpx dependency |
| [anyio](https://github.com/agronholm/anyio) | MIT | httpx dependency |
| [certifi](https://github.com/certifi/python-certifi) | MPL-2.0 | httpx dependency |
| [h11](https://github.com/python-hyper/h11) | MIT | httpx dependency |
| [idna](https://github.com/kjd/idna) | BSD-3-Clause | httpx dependency |
| [typing_extensions](https://github.com/python/typing_extensions) | PSF-2.0 | httpx dependency |
| [Shapely](https://github.com/shapely/shapely) | BSD-3-Clause, bundles [GEOS](https://libgeos.org/) (LGPL-2.1) | Geometry |
| [NumPy](https://github.com/numpy/numpy) | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | Shapely dependency |
| [pyosmium](https://github.com/osmcode/pyosmium) | BSD-2-Clause | Reading and clipping OpenStreetMap data |
| [requests](https://github.com/psf/requests) | Apache-2.0 | pyosmium dependency |
| [urllib3](https://github.com/urllib3/urllib3) | MIT | pyosmium dependency |
| [charset-normalizer](https://github.com/jawah/charset_normalizer) | MIT | pyosmium dependency |

## External tools

Downloaded from their official releases into `tools/` and run as separate programs. Menhir does not distribute them.

| Component | License | Used for |
| --- | --- | --- |
| [Eclipse Temurin](https://adoptium.net/) (Java runtime) | GPL-2.0 with Classpath Exception | Running Planetiler |
| [Planetiler](https://github.com/onthegomap/planetiler) | Apache-2.0 | Vector map generation |

## Online services

| Service | Terms | Used for |
| --- | --- | --- |
| [Nominatim](https://nominatim.org/) | [Usage policy](https://operations.osmfoundation.org/policies/nominatim/), data under ODbL | City search |
| [Geofabrik](https://download.geofabrik.de/) | Data under ODbL | OpenStreetMap regional extracts |

## Map schema and shapes

| Component | License | Used for |
| --- | --- | --- |
| [OpenMapTiles schema](https://openmaptiles.org/schema/) | CC-BY-4.0, requires the credit "© OpenMapTiles" on every map | Structure of the generated map |
| [Natural Earth](https://www.naturalearthdata.com/) | Public domain | Low zoom shapes, downloaded by Planetiler |
| OpenStreetMap water polygons and lake centerlines | ODbL | Sea and lake names, downloaded by Planetiler |
