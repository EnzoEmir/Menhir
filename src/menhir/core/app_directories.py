from dataclasses import dataclass
from pathlib import Path

from menhir.core.models import PrintFormat

PROJECT_ROOT = Path(__file__).parents[3]


@dataclass(frozen=True)
class AppDirectories:
    """Where the app keeps its files. Everything lives under a single root folder."""

    root: Path = PROJECT_ROOT

    @property
    def tools(self) -> Path:
        return self.root / "tools"

    @property
    def data(self) -> Path:
        return self.root / "data"

    @property
    def database_file(self) -> Path:
        return self.data / "menhir.db"

    @property
    def extracts_cache(self) -> Path:
        return self.data / "cache" / "geofabrik"

    @property
    def tile_sources_cache(self) -> Path:
        return self.data / "cache" / "planetiler"

    @property
    def print_browser(self) -> Path:
        return self.tools / "playwright"

    @property
    def window_storage(self) -> Path:
        return self.data / "window"

    @property
    def log_file(self) -> Path:
        return self.data / "menhir.log"

    def map_directory(self, map_project_id: int) -> Path:
        return self.data / "maps" / str(map_project_id)

    def map_build_directory(self, map_project_id: int) -> Path:
        # The finished map stays untouched until the new one is done.
        return self.map_directory(map_project_id) / "building"

    def clipped_extract(self, map_project_id: int) -> Path:
        return self.map_directory(map_project_id) / "area.osm.pbf"

    def tiles_file(self, map_project_id: int) -> Path:
        return self.map_directory(map_project_id) / "map.pmtiles"

    def atlas_file(
        self, map_project_id: int, print_format: PrintFormat = PrintFormat.ATLAS
    ) -> Path:
        name = "atlas.pdf" if print_format is PrintFormat.ATLAS else "wall-map.pdf"
        return self.map_directory(map_project_id) / name
