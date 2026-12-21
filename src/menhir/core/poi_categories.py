import re
import unicodedata
from collections.abc import Mapping
from enum import StrEnum

# Keys that can put a place in a category. Everything else in the OSM file is skipped early.
CATEGORY_KEYS = ("amenity", "healthcare", "shop")


class PoiCategory(StrEnum):
    EMERGENCY = "emergency"
    HEALTH_POST = "health_post"
    CLINIC = "clinic"
    PHARMACY = "pharmacy"
    SUPERMARKET = "supermarket"
    FUEL_STATION = "fuel_station"
    POLICE = "police"
    FIRE_STATION = "fire_station"
    # Found by a free search, and not in any of the categories above.
    OTHER = "other"


HEALTH_CATEGORIES = {PoiCategory.EMERGENCY, PoiCategory.HEALTH_POST, PoiCategory.CLINIC}


CATEGORY_BY_TAG = {
    ("amenity", "hospital"): PoiCategory.EMERGENCY,
    ("amenity", "clinic"): PoiCategory.CLINIC,
    ("amenity", "doctors"): PoiCategory.CLINIC,
    ("amenity", "pharmacy"): PoiCategory.PHARMACY,
    ("amenity", "fuel"): PoiCategory.FUEL_STATION,
    ("amenity", "police"): PoiCategory.POLICE,
    ("amenity", "fire_station"): PoiCategory.FIRE_STATION,
    ("healthcare", "hospital"): PoiCategory.EMERGENCY,
    ("healthcare", "clinic"): PoiCategory.CLINIC,
    ("healthcare", "centre"): PoiCategory.CLINIC,
    ("healthcare", "doctor"): PoiCategory.CLINIC,
    ("healthcare", "laboratory"): PoiCategory.CLINIC,
    ("healthcare", "pharmacy"): PoiCategory.PHARMACY,
    ("shop", "supermarket"): PoiCategory.SUPERMARKET,
}

# In Brazil, the tags do not tell urgent care (UPA) and health posts (UBS) apart from private
# clinics and hospitals, but the names do. Elsewhere, the tags alone decide.
NAMED_CATEGORIES = (
    (re.compile(r"\bupa\b|\bpronto[ -]?(socorro|atendimento)\b"), PoiCategory.EMERGENCY),
    (
        re.compile(
            r"\bubs\b|\bunidade basica\b|\b(posto|centro) de saude\b|\b(clinica|saude) da familia\b"
        ),
        PoiCategory.HEALTH_POST,
    ),
)


def category_of(tags: Mapping[str, str]) -> PoiCategory | None:
    category = _category_by_tag(tags)
    if category not in HEALTH_CATEGORIES:
        return category
    category = _category_by_name(tags.get("name", "")) or category
    # A hospital that says it has no emergency room is of no use in an emergency.
    if category is PoiCategory.EMERGENCY and tags.get("emergency") == "no":
        return PoiCategory.CLINIC
    return category


def _category_by_tag(tags: Mapping[str, str]) -> PoiCategory | None:
    # In this order, so that a pharmacy inside a hospital, which has both tags, stays a pharmacy.
    for key in CATEGORY_KEYS:
        category = CATEGORY_BY_TAG.get((key, tags.get(key, "")))
        if category:
            return category
    return None


def _category_by_name(name: str) -> PoiCategory | None:
    plain_name = _without_accents(name).casefold()
    for pattern, category in NAMED_CATEGORIES:
        if pattern.search(plain_name):
            return category
    return None


def _without_accents(text: str) -> str:
    decomposed_text = unicodedata.normalize("NFKD", text)
    return "".join(letter for letter in decomposed_text if not unicodedata.combining(letter))
