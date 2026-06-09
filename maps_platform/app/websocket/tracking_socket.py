import logging
from typing import Dict, Set
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select
from app.database.database import AsyncSessionLocal
from app.models.user import User
from app.services.auth import AuthService
from app.services.tracking import TrackingService

logger = logging.getLogger(__name__)

router = APIRouter()


class WebSocketConnectionManager:
    def __init__(self):
        # Map user_id to active WebSocket instances
        self.active_connections: Dict[int, Set[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, user_id: int):
        await websocket.accept()
        if user_id not in self.active_connections:
            self.active_connections[user_id] = set()
        self.active_connections[user_id].add(websocket)
        logger.info(f"User {user_id} WebSocket connected.")

    def disconnect(self, websocket: WebSocket, user_id: int):
        if user_id in self.active_connections:
            self.active_connections[user_id].discard(websocket)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
        logger.info(f"User {user_id} WebSocket disconnected.")

    async def broadcast(self, message: dict):
        dead_connections = []
        for user_id, sockets in list(self.active_connections.items()):
            for ws in list(sockets):
                try:
                    await ws.send_json(message)
                except Exception:
                    dead_connections.append((user_id, ws))
                    
        for user_id, ws in dead_connections:
            self.disconnect(ws, user_id)


manager = WebSocketConnectionManager()


async def get_websocket_user(websocket: WebSocket) -> User | None:
    """
    WebSocket authentication parsing the JWT token from URL query string or cookies.
    """
    token = websocket.query_params.get("token")
    if not token:
        token = websocket.cookies.get("access_token")
        
    if not token:
        return None
        
    payload = AuthService.decode_token(token)
    if not payload or not payload.get("sub"):
        return None
        
    user_id = int(payload["sub"])
    async with AsyncSessionLocal() as session:
        query = select(User).where(User.id == user_id)
        result = await session.execute(query)
        return result.scalar_one_or_none()


@router.websocket("/ws/location")
async def websocket_location_endpoint(websocket: WebSocket):
    """
    WS client coordinate updates loop. Receives, persists, and broadcasts locations.
    """
    user = await get_websocket_user(websocket)
    if not user:
        logger.warning("WebSocket credentials rejected.")
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await manager.connect(websocket, user.id)

    try:
        while True:
            # Expect payload: {"latitude": float, "longitude": float}
            data = await websocket.receive_json()
            lat = data.get("latitude")
            lon = data.get("longitude")

            if lat is not None and lon is not None:
                # Log to locations database table
                async with AsyncSessionLocal() as db:
                    logged_loc = await TrackingService.record_movement(
                        db=db,
                        user_id=user.id,
                        latitude=float(lat),
                        longitude=float(lon)
                    )
                    await db.commit()

                # Broadcast to all users
                await manager.broadcast({
                    "type": "location_update",
                    "user_id": user.id,
                    "full_name": user.full_name,
                    "email": user.email,
                    "latitude": float(lat),
                    "longitude": float(lon),
                    "recorded_at": logged_loc.timestamp.isoformat()
                })
    except WebSocketDisconnect:
        manager.disconnect(websocket, user.id)
    except Exception as e:
        logger.error(f"WebSocket session error for user {user.id}: {str(e)}")
        manager.disconnect(websocket, user.id)
