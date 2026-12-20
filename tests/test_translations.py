import json
import re

from menhir.api.app import TRANSLATIONS_DIRECTORY, WEB_DIRECTORY
from menhir.api.map_builder import BuildFailure
from menhir.core.map_build import BuildStage
from menhir.core.models import MapStatus
from menhir.core.poi_categories import PoiCategory

ENGLISH = json.loads((TRANSLATIONS_DIRECTORY / "en.json").read_text(encoding="utf-8"))
PAGE = (WEB_DIRECTORY / "index.html").read_text(encoding="utf-8")
SCRIPTS = "".join(
    script.read_text(encoding="utf-8") for script in (WEB_DIRECTORY / "static" / "js").glob("*.js")
)


def test_every_message_in_the_interface_exists() -> None:
    used_keys = set(re.findall(r'data-message="([^"]+)"', PAGE))
    used_keys |= set(re.findall(r'message\("([^"]+)"', SCRIPTS))
    used_keys |= {f"build.failure.{failure}" for failure in BuildFailure}
    used_keys |= {f"build.stage.{stage}" for stage in BuildStage}
    used_keys |= {f"maps.status.{status}" for status in MapStatus if status != MapStatus.READY}
    used_keys |= {f"category.{category}" for category in PoiCategory}
    used_keys |= {f"category.one.{category}" for category in PoiCategory}

    assert used_keys - ENGLISH.keys() == set()
