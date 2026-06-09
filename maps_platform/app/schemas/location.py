from typing import List
from pydantic import BaseModel, Field


class PlaceSearchResponse(BaseModel):
    name: str
    latitude: float
    longitude: float


class SavedPlaceCreate(BaseModel):
    place_name: str = Field(..., min_length=1, max_length=255)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)


class SavedPlaceResponse(BaseModel):
    id: int
    user_id: int
    place_name: str
    latitude: float
    longitude: float

    class Config:
        from_attributes = True


class RouteResponse(BaseModel):
    distance_km: float
    duration_mins: float
    coordinates: List[List[float]]  # [lon, lat] for Leaflet
    source: str


class TrackingUpdate(BaseModel):
    latitude: float
    longitude: float

