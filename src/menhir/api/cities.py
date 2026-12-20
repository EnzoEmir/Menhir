from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from menhir.core.geocoding import CityGeocoder, GeocodingError
from menhir.core.geography import size_in_km
from menhir.core.models import BoundingBox


class FoundCity(BaseModel):
    name: str
    area: BoundingBox
    width_km: float
    height_km: float


def create_cities_router(geocoder: CityGeocoder) -> APIRouter:
    router = APIRouter()

    @router.get("/api/cities")
    def search_cities(name: str, language: str) -> list[FoundCity]:
        try:
            candidates = geocoder.search(name, language)
        except GeocodingError as error:
            raise HTTPException(503, "city_search_unavailable") from error
        found_cities = []
        for candidate in candidates:
            width_km, height_km = size_in_km(candidate.bounding_box)
            found_cities.append(
                FoundCity(
                    name=candidate.name,
                    area=candidate.bounding_box,
                    width_km=width_km,
                    height_km=height_km,
                )
            )
        return found_cities

    return router
