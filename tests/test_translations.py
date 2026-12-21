import json
import re

import pytest

from menhir.api.app import TRANSLATIONS_DIRECTORY, WEB_DIRECTORY
from menhir.api.atlas_builder import AtlasFailure
from menhir.api.map_builder import BuildFailure
from menhir.core.map_build import BuildStage
from menhir.core.models import LANGUAGES, MapStatus
from menhir.core.poi_categories import PoiCategory

ENGLISH = json.loads((TRANSLATIONS_DIRECTORY / "en.json").read_text(encoding="utf-8"))
TRANSLATIONS = {
    language: json.loads((TRANSLATIONS_DIRECTORY / f"{language}.json").read_text(encoding="utf-8"))
    for language in LANGUAGES
}
PLACEHOLDER = re.compile(r"\{(\w+)\}")
API_ERRORS = (WEB_DIRECTORY / "static" / "js" / "api.js").read_text(encoding="utf-8")
API_ERRORS = API_ERRORS[API_ERRORS.index("KNOWN_ERRORS") : API_ERRORS.index("]);")]
PAGE = (WEB_DIRECTORY / "index.html").read_text(encoding="utf-8")
SCRIPTS = "".join(
    script.read_text(encoding="utf-8") for script in (WEB_DIRECTORY / "static" / "js").glob("*.js")
)


def test_every_message_in_the_interface_exists() -> None:
    used_keys = set(re.findall(r'data-message="([^"]+)"', PAGE))
    used_keys |= set(re.findall(r'message\("([^"]+)"', SCRIPTS))
    for counted_key in re.findall(r'countMessage\("([^"]+)"', SCRIPTS):
        used_keys |= {f"{counted_key}.one", f"{counted_key}.other"}
    used_keys |= {f"build.failure.{failure}" for failure in BuildFailure}
    used_keys |= {f"build.stage.{stage}" for stage in BuildStage}
    used_keys |= {f"pdf.failure.{failure}" for failure in AtlasFailure}
    used_keys |= {f"maps.status.{status}" for status in MapStatus if status != MapStatus.READY}
    used_keys |= {f"category.{category}" for category in PoiCategory}
    used_keys |= {f"category.one.{category}" for category in PoiCategory}
    used_keys |= {f"error.{code}" for code in re.findall(r'"([a-z_]+)"', API_ERRORS)}

    assert used_keys - ENGLISH.keys() == set()


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_language_has_every_message_with_the_same_blanks(language: str) -> None:
    translation = TRANSLATIONS[language]

    assert translation.keys() == ENGLISH.keys()
    for key, english_text in ENGLISH.items():
        assert set(PLACEHOLDER.findall(translation[key])) == set(PLACEHOLDER.findall(english_text))
        assert translation[key].strip(), key
