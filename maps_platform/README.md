# Localityz - Location Intelligence Platform

A lightweight, production-ready location intelligence platform inspired by Google Maps, built using Python (FastAPI), SQLAlchemy (async), WebSockets, and Leaflet.js.

The application adheres to a clean, phased development strategy, isolating Database Configurations, SQLAlchemy Models, Business Services, API controllers, and client-side templates in a highly compact codebase.

---

## Directory Layout

```
maps_platform/
├── app/
│   ├── api/                  # FastAPI router endpoints
│   │   ├── auth.py
│   │   ├── location.py
│   │   └── tracking.py
│   ├── database/             # Database connection setup
│   │   └── database.py
│   ├── models/               # SQLAlchemy async models
│   │   ├── user.py
│   │   ├── location.py
│   │   └── saved_place.py
│   ├── schemas/              # Pydantic validation schemas
│   │   ├── auth.py
│   │   ├── location.py
│   │   └── user.py
│   ├── services/             # Core business logic
│   │   ├── auth.py
│   │   ├── location.py
│   │   └── tracking.py
│   ├── websocket/           # WebSocket real-time connection handler
│   │   └── tracking_socket.py
│   ├── templates/            # Jinja2 views
│   │   └── index.html        # Single-Page SPA Dashboard (dynamic Auth/Map)
│   └── static/               # Client-side static resources
│       ├── app.js
│       └── style.css
├── main.py                  # FastAPI central configuration startup
├── .env                      # Local environment configurations
├── requirements.txt          # Third-party dependency definitions
└── README.md                # Setup documentation
```

---

## Required Features & Technical Stack

- 🔐 **Authentication**: User Registration, Login, JWT session tokens, Logout, Profile extraction. Secure JWT cookie injection for seamless HTML view access.
- 🗺️ **Interactive Maps**: CartoDB Dark matter maps, geocoding place search via OSM Nominatim API, drag-and-drop marker routing via OSRM, and local geometrical math fallbacks.
- 📍 **Saved Favorites**: Bookmark points, rename landmarks, and pan/zoom center.
- 📡 **Telemetry Tracking**: Real-time position watch (via HTML5 Geolocation or telemetry drift simulation) and broadcast updates over WebSockets, drawing path breadcrumbs on screen.

---

## Local Setup & Quickstart

### 1. Requirements Installation
Create a Python 3.12 virtual environment and run pip installation:
```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Database Creation & Configuration
- Create a PostgreSQL database called `maps_platform`.
- Set your credentials inside the local `.env` file:
```env
DATABASE_URL=postgresql+asyncpg://postgres:yourpassword@localhost:5432/maps_platform
JWT_SECRET=super_secret_signing_key_here
```
- **Local SQLite Fallback**: If you prefer to run locally without a running Postgres server, simply update your `.env` to point to a local SQLite database file:
```env
DATABASE_URL=sqlite+aiosqlite:///./maps.db
```

### 3. Startup Server Run
Launch the FastAPI uvicorn daemon:
```bash
uvicorn main:app --reload
```
The server will automatically generate database tables on startup. Open [http://localhost:8000/](http://localhost:8000/) in your web browser.

---

## Endpoints Guide

### Auth Routes
- `POST /register`: Registers a user (`full_name`, `email`, `password`).
- `POST /login`: Authenticates user, sets `access_token` session cookie.
- `GET /profile`: Fetches profile details.
- `POST /logout`: Clears authorization session cookies.

### Geodata Routes
- `GET /locations/search`: Geocodes places and logs searches in history.
- `GET /locations/route`: Computes distances and path coordinates.
- `POST /locations/save`: Saves bookmark.
- `GET /locations/saved`: Lists bookmarks.
- `PUT /locations/saved/{id}`: Renames bookmark.
- `DELETE /locations/saved/{id}`: Deletes bookmark.

### Telemetry Routes
- `POST /tracking/update`: Updates user coordinate and broadcasts.
- `GET /tracking/history`: Fetches coordinates path history.
- `GET /tracking/active`: Fetches active coordinates of online users.
- `WS /ws/location`: Telemetry channel stream.
