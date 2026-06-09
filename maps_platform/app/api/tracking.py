from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.database import get_db
from app.models.user import User
from app.services.auth import get_current_user
from app.services.tracking import TrackingService
from app.schemas.location import TrackingUpdate
from app.websocket.tracking_socket import manager

router = APIRouter(prefix="/tracking", tags=["Real-time Tracking"])


@router.post("/update", status_code=status.HTTP_201_CREATED)
async def update_location(
    update_data: TrackingUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    HTTP POST update for user coordinates. Saves location and broadcasts via Websockets.
    """
    logged_loc = await TrackingService.record_movement(
        db=db,
        user_id=current_user.id,
        latitude=update_data.latitude,
        longitude=update_data.longitude
    )

    # Broadcast update to active sockets
    await manager.broadcast({
        "type": "location_update",
        "user_id": current_user.id,
        "full_name": current_user.full_name,
        "email": current_user.email,
        "latitude": update_data.latitude,
        "longitude": update_data.longitude,
        "recorded_at": logged_loc.timestamp.isoformat()
    })

    return {
        "id": logged_loc.id,
        "latitude": logged_loc.latitude,
        "longitude": logged_loc.longitude,
        "timestamp": logged_loc.timestamp.isoformat()
    }


@router.get("/history")
async def get_tracking_history(
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns user tracking coordinate history logs.
    """
    history = await TrackingService.get_movement_history(db, current_user.id, limit=limit)
    return [
        {
            "id": h.id,
            "latitude": h.latitude,
            "longitude": h.longitude,
            "timestamp": h.timestamp.isoformat()
        }
        for h in history
    ]


@router.get("/active")
async def get_active_users(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns the latest locations of all active tracked users for initial map layers.
    """
    return await TrackingService.get_active_users_locations(db)
