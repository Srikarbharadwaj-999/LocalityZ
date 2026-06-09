import math
import random
import logging
from typing import Any, List, Sequence
import httpx
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.saved_place import SavedPlace
from app.models.location import Location

logger = logging.getLogger(__name__)


class LocationService:
    @staticmethod
    async def search_places(db: AsyncSession, query: str, user_id: int) -> List[dict]:
        """
        Queries OSM Nominatim for places. Logs the top match to the locations table.
        """
        results = []
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                headers = {"User-Agent": "LocalityzMaps/2.0 (contact@localityz.example)"}
                res = await client.get(
                    "https://nominatim.openstreetmap.org/search",
                    params={"q": query, "format": "json", "limit": 8},
                    headers=headers
                )
                if res.status_code == 200:
                    for item in res.json():
                        results.append({
                            "name": item.get("display_name"),
                            "latitude": float(item.get("lat")),
                            "longitude": float(item.get("lon"))
                        })
        except Exception as e:
            logger.warning(f"Nominatim lookup failed: {str(e)}. Using local fallback.")

        # Fallback simulation
        if not results:
            results = LocationService._get_fallback_places(query)

        # Log first result to database search logs
        if results:
            top_match = results[0]
            try:
                log_record = Location(
                    latitude=top_match["latitude"],
                    longitude=top_match["longitude"],
                    address=top_match["name"],
                    user_id=user_id
                )
                db.add(log_record)
                await db.flush()
            except Exception as e:
                logger.error(f"Error logging location search: {str(e)}")

        return results

    @staticmethod
    async def calculate_route(start_lat: float, start_lon: float, end_lat: float, end_lon: float) -> dict:
        """
        Retrieves routing geometry from OSRM. Falls back to straight-line interpolation if down.
        """
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                url = f"https://router.project-osrm.org/route/v1/driving/{start_lon},{start_lat};{end_lon},{end_lat}"
                res = await client.get(url, params={"overview": "full", "geometries": "geojson"})
                if res.status_code == 200:
                    data = res.json()
                    if data.get("routes"):
                        route = data["routes"][0]
                        return {
                            "distance_km": round(route.get("distance", 0.0) / 1000.0, 2),
                            "duration_mins": round(route.get("duration", 0.0) / 60.0, 1),
                            "coordinates": route.get("geometry", {}).get("coordinates", []),
                            "source": "OSRM Routing"
                        }
        except Exception as e:
            logger.warning(f"OSRM service failed: {str(e)}. Activating offline math fallback.")

        # Math fallback
        return LocationService._math_route_fallback(start_lat, start_lon, end_lat, end_lon)

    @staticmethod
    async def save_place(db: AsyncSession, user_id: int, place_name: str, latitude: float, longitude: float) -> SavedPlace:
        """
        Creates a saved bookmark.
        """
        bookmark = SavedPlace(
            user_id=user_id,
            place_name=place_name,
            latitude=latitude,
            longitude=longitude
        )
        db.add(bookmark)
        await db.flush()
        return bookmark

    @staticmethod
    async def get_saved_places(db: AsyncSession, user_id: int) -> Sequence[SavedPlace]:
        """
        Lists bookmarks.
        """
        query = select(SavedPlace).where(SavedPlace.user_id == user_id).order_by(SavedPlace.id.desc())
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def delete_saved_place(db: AsyncSession, place_id: int, user_id: int) -> bool:
        """
        Deletes a bookmark.
        """
        query = delete(SavedPlace).where(SavedPlace.id == place_id, SavedPlace.user_id == user_id)
        result = await db.execute(query)
        return result.rowcount > 0

    @staticmethod
    async def update_saved_place(db: AsyncSession, place_id: int, user_id: int, place_name: str, latitude: float, longitude: float) -> SavedPlace | None:
        """
        Edits a bookmark.
        """
        query = select(SavedPlace).where(SavedPlace.id == place_id, SavedPlace.user_id == user_id)
        result = await db.execute(query)
        bookmark = result.scalar_one_or_none()
        if bookmark:
            bookmark.place_name = place_name
            bookmark.latitude = latitude
            bookmark.longitude = longitude
            db.add(bookmark)
            await db.flush()
        return bookmark

    @staticmethod
    def _get_fallback_places(query: str) -> List[dict]:
        query_lower = query.lower()
        mock_places = [
            {"name": "New York, USA", "latitude": 40.7128, "longitude": -74.0060},
            {"name": "Central Park, New York, NY", "latitude": 40.7829, "longitude": -73.9654},
            {"name": "Times Square, New York, NY", "latitude": 40.7580, "longitude": -73.9855},
            {"name": "London, UK", "latitude": 51.5074, "longitude": -0.1278},
            {"name": "Tower Bridge, London, UK", "latitude": 51.5055, "longitude": -0.0754},
            {"name": "Paris, France", "latitude": 48.8566, "longitude": 2.3522},
            {"name": "Eiffel Tower, Paris, France", "latitude": 48.8584, "longitude": 2.2945},
            {"name": "Tokyo, Japan", "latitude": 35.6762, "longitude": 139.6503}
        ]
        
        matches = [p for p in mock_places if query_lower in p["name"].lower()]
        if not matches:
            # Deterministic coordinate hash generation
            hash_val = sum(ord(c) for c in query)
            lat = 40.0 + (hash_val % 100) / 20.0
            lon = -74.0 - (hash_val % 150) / 20.0
            matches.append({
                "name": f"'{query}' (Calculated Point)",
                "latitude": lat,
                "longitude": lon
            })
        return matches

    @staticmethod
    def _math_route_fallback(start_lat: float, start_lon: float, end_lat: float, end_lon: float) -> dict:
        # Haversine formula
        R = 6371.0
        lat1, lon1 = math.radians(start_lat), math.radians(start_lon)
        lat2, lon2 = math.radians(end_lat), math.radians(end_lon)
        dlat, dlon = lat2 - lat1, lon2 - lon1
        
        a = math.sin(dlat / 2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        distance_km = round(R * c, 2)
        
        # Assume average velocity of 50 km/h
        duration_mins = round((distance_km / 50.0) * 60.0, 1)
        if duration_mins < 1:
            duration_mins = 1.0
            
        # Dotted straight line interpolation with minor noise
        steps = max(5, int(distance_km * 0.2))
        steps = min(steps, 40)
        coords = []
        for i in range(steps + 1):
            t = i / steps
            y = start_lat + (end_lat - start_lat) * t
            x = start_lon + (end_lon - start_lon) * t
            if 0 < i < steps:
                y += (random.random() - 0.5) * 0.002
                x += (random.random() - 0.5) * 0.002
            coords.append([x, y])
            
        return {
            "distance_km": distance_km,
            "duration_mins": duration_mins,
            "coordinates": coords,
            "source": "Offline Math Fallback"
        }
