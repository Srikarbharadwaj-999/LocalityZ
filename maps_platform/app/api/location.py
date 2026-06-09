from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.database import get_db
from app.models.user import User
from app.services.auth import get_current_user
from app.services.location import LocationService
from app.schemas.location import (
    PlaceSearchResponse,
    SavedPlaceCreate,
    SavedPlaceResponse,
    RouteResponse
)

router = APIRouter(prefix="/locations", tags=["Location Intelligence"])


@router.get("/search", response_model=List[PlaceSearchResponse])
async def search_location(
    query: str = Query(..., min_length=1),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Search coordinates or locations by place name, city or address term.
    Logs query coordinates to database locations history.
    """
    return await LocationService.search_places(db, query, current_user.id)


@router.get("/route", response_model=RouteResponse)
async def get_route(
    start_lat: float = Query(..., ge=-90.0, le=90.0),
    start_lon: float = Query(..., ge=-180.0, le=180.0),
    end_lat: float = Query(..., ge=-90.0, le=90.0),
    end_lon: float = Query(..., ge=-180.0, le=180.0),
    current_user: User = Depends(get_current_user)
):
    """
    Calculates driving directions between two points on the map.
    """
    return await LocationService.calculate_route(start_lat, start_lon, end_lat, end_lon)


@router.post("/save", response_model=SavedPlaceResponse, status_code=status.HTTP_201_CREATED)
async def save_place(
    place_data: SavedPlaceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Saves a place coordinates as bookmark.
    """
    return await LocationService.save_place(
        db,
        current_user.id,
        place_data.place_name,
        place_data.latitude,
        place_data.longitude
    )


@router.get("/saved", response_model=List[SavedPlaceResponse])
async def get_saved_places(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns list of all user's bookmarks.
    """
    return await LocationService.get_saved_places(db, current_user.id)


@router.put("/saved/{place_id}", response_model=SavedPlaceResponse)
async def update_saved_place(
    place_id: int,
    place_data: SavedPlaceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Updates details of an existing bookmark.
    """
    updated = await LocationService.update_saved_place(
        db,
        place_id,
        current_user.id,
        place_data.place_name,
        place_data.latitude,
        place_data.longitude
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bookmark not found or access denied."
        )
    return updated


@router.delete("/saved/{place_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_saved_place(
    place_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Deletes a saved place bookmark.
    """
    success = await LocationService.delete_saved_place(db, place_id, current_user.id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bookmark not found or access denied."
        )
    return None
