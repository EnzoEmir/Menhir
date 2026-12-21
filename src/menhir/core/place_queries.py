import re
import unicodedata
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from menhir.core.poi_categories import (
    CATEGORY_BY_TAG,
    CATEGORY_KEYS,
    HEALTH_CATEGORIES,
    PoiCategory,
    category_of,
)

# Keys that mark something as a place worth finding, unlike a street or a river.
PLACE_KEYS = (
    "amenity",
    "shop",
    "healthcare",
    "tourism",
    "leisure",
    "office",
    "craft",
    "emergency",
)
NAME_KEYS = ("name", "brand", "operator")
TAG_PATTERN = re.compile(r"^([a-z0-9_:]+)=([^=\"\\]+)$")
ANY_VALUE = "*"
SIMILAR_LETTERS = {
    "a": "aáàâãä",
    "e": "eéèêë",
    "i": "iíìîï",
    "o": "oóòôõö",
    "u": "uúùûü",
    "c": "cç",
    "n": "nñ",
}


@dataclass(frozen=True)
class PlaceQuery:
    """What to look for, both in the downloaded file and online."""

    # Only objects with at least one key of each group can match. The others are skipped early.
    key_groups: tuple[tuple[str, ...], ...]
    # Returns the category of the matching places, or None for the others.
    category_for: Callable[[Mapping[str, str]], PoiCategory | None]
    # Overpass filters for the same places. Each one is searched separately.
    overpass_filters: tuple[str, ...]


def query_for_category(category: PoiCategory) -> PlaceQuery:
    # The name decides among the health categories, so all their tags must be read.
    related = HEALTH_CATEGORIES if category in HEALTH_CATEGORIES else {category}
    tags = [tag for tag, tag_category in CATEGORY_BY_TAG.items() if tag_category in related]
    return PlaceQuery(
        key_groups=(CATEGORY_KEYS,),
        category_for=lambda tags: category if category_of(tags) is category else None,
        overpass_filters=tuple(f'["{key}"="{value}"]' for key, value in tags),
    )


def query_for_text(text: str) -> PlaceQuery:
    """Search by a part of the name, or by an OSM tag written as key=value (value * for any)."""
    tag = TAG_PATTERN.match(text.strip())
    if tag:
        return _query_for_tag(tag[1], tag[2].strip())
    return _query_for_name(text)


def _query_for_tag(key: str, value: str) -> PlaceQuery:
    def category_for(tags: Mapping[str, str]) -> PoiCategory | None:
        if key not in tags or value not in (ANY_VALUE, tags[key]):
            return None
        return _category_or_other(tags)

    overpass_filter = f'["{key}"]' if value == ANY_VALUE else f'["{key}"="{value}"]'
    return PlaceQuery(((key,),), category_for, (overpass_filter,))


def _query_for_name(text: str) -> PlaceQuery:
    searched_words = _simplify(text)

    def category_for(tags: Mapping[str, str]) -> PoiCategory | None:
        names = (_simplify(tags.get(key, "")) for key in NAME_KEYS)
        if not any(searched_words in name for name in names):
            return None
        return _category_or_other(tags)

    name_pattern = _accent_tolerant_pattern(searched_words)
    place_keys = "|".join(PLACE_KEYS)
    name_keys = "|".join(NAME_KEYS)
    overpass_filter = f'[~"^({place_keys})$"~"."][~"^({name_keys})$"~"{name_pattern}",i]'
    return PlaceQuery((PLACE_KEYS, NAME_KEYS), category_for, (overpass_filter,))


def _category_or_other(tags: Mapping[str, str]) -> PoiCategory:
    return category_of(tags) or PoiCategory.OTHER


def _simplify(text: str) -> str:
    decomposed_text = unicodedata.normalize("NFKD", text.casefold())
    letters = "".join(letter for letter in decomposed_text if not unicodedata.combining(letter))
    return " ".join(letters.split())


def _accent_tolerant_pattern(words: str) -> str:
    """Overpass compares names exactly, so "farmacia" must also match "Farmácia"."""
    pattern_parts = []
    for letter in words:
        if letter in SIMILAR_LETTERS:
            pattern_parts.append(f"[{SIMILAR_LETTERS[letter]}]")
        elif letter.isalnum() or letter == " ":
            pattern_parts.append(letter)
        else:
            pattern_parts.append(".")
    return "".join(pattern_parts)
