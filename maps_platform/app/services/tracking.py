from datetime import datetime
from typing import Any, List, Sequence
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.location import Location
from app.models.user import User


class TrackingService:
    @staticmethod
    async def record_movement(db: AsyncSession, user_id: int, latitude: float, longitude: float) -> Location:
        """
        Saves user's real-time coordinate to the locations database table.
        """
        movement = Location(
            latitude=latitude,
            longitude=longitude,
            address="Live Tracking Update",
            user_id=user_id
        )
        db.add(movement)
        await db.flush()
        return movement

    @staticmethod
    async def get_movement_history(db: AsyncSession, user_id: int, limit: int = 100) -> Sequence[Location]:
        """
        Retrieves user's breadcrumb coordinate history.
        """
        query = (
            select(Location)
            .where(Location.user_id == user_id)
            .order_by(Location.id.desc())
            .limit(limit)
        )
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def get_active_users_locations(db: AsyncSession) -> List[dict]:
        """
        Returns the latest tracking point for all users.
        Uses database-agnostic ANSI SQL for SQLite/Postgres compatibility.
        """
        query = text(
            "SELECT id, user_id, latitude, longitude, address, timestamp "
            "FROM locations t1 "
            "WHERE id = ("
            "    SELECT MAX(id) "
            "    FROM locations t2 "
            "    WHERE t2.user_id = t1.user_id"
            ")"
        )
        result = await db.execute(query)
        active_list = []
        for row in result.all():
            # Retrieve username
            user_query = select(User).where(User.id == row.user_id)
            user_res = await db.execute(user_query)
            user = user_res.scalar_one_or_none()
            
            timestamp_val = row.timestamp
            if isinstance(timestamp_val, str):
                try:
                    timestamp_val = datetime.fromisoformat(timestamp_val)
                except ValueError:
                    pass

            if user:
                active_list.append({
                    "user_id": user.id,
                    "full_name": user.full_name,
                    "email": user.email,
                    "latitude": row.latitude,
                    "longitude": row.longitude,
                    "recorded_at": timestamp_val.isoformat() if hasattr(timestamp_val, "isoformat") else str(timestamp_val)
                })
        return active_list
