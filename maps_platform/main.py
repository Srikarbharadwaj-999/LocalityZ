import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, Request, status
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.database import engine, get_db, Base
from app.models.user import User
from app.models.location import Location
from app.models.saved_place import SavedPlace
from app.services.auth import AuthService

# APIRouter imports
from app.api.auth import router as auth_router
from app.api.location import router as location_router
from app.api.tracking import router as tracking_router
from app.websocket.tracking_socket import router as socket_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Auto-initialize database tables on launch
    logger.info("Initializing database schemas...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database schemas fully synced.")
    yield
    # Dispose connection pool on shutdown
    await engine.dispose()
    logger.info("Connection pool disposed.")


app = FastAPI(
    title="Localityz Platform",
    description="Minimalist Location Intelligence Platform inspired by Google Maps.",
    version="1.0.0",
    lifespan=lifespan
)

# Mount static and template managers (located inside app/ relative to the root run)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

# Include Routers
app.include_router(auth_router)
app.include_router(location_router)
app.include_router(tracking_router)
app.include_router(socket_router)


# --- Root Portal Page View (Dynamic Guest / User Rendering) ---

@app.get("/", response_class=HTMLResponse)
async def home_portal(request: Request, db: AsyncSession = Depends(get_db)):
    """
    Renders index.html. Decodes browser cookies to dynamically switch between
    the Authentication Portal (Guest) and the Maps Dashboard (User).
    """
    token = request.cookies.get("access_token")
    user = None
    
    if token:
        payload = AuthService.decode_token(token)
        if payload and payload.get("sub"):
            try:
                user_id = int(payload["sub"])
                query = select(User).where(User.id == user_id)
                result = await db.execute(query)
                user = result.scalar_one_or_none()
            except Exception:
                pass
                
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"user": user}
    )
