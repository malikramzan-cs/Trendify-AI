"""
TrendifyAI — FastAPI Application Factory
Creates the FastAPI app, configures CORS, registers routes, and seeds admin.

► Committee: Open this file to change CORS settings, middleware, or app startup behavior.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import init_db, get_db
from app.models.user import User
from app.utils.security import hash_password as get_password_hash
from app.state import load_models

# Import route modules
from app.routes import auth_routes, admin_routes, trend_routes, poster_routes, description_routes, health_routes


def seed_admin():
    """Create default admin user if not exists."""
    db = next(get_db())
    admin = db.query(User).filter(User.email == "admin@trendify.ai").first()
    if not admin:
        print("Seeding default admin user...")
        admin = User(
            email="admin@trendify.ai",
            full_name="System Admin",
            hashed_password=get_password_hash("admin321"),
            is_admin=True,
            is_verified=True
        )
        db.add(admin)
        db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load models on startup
    load_models()
    yield


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    # Initialize database
    init_db()
    seed_admin()

    app = FastAPI(lifespan=lifespan)

    # Enable CORS for the Vite frontend
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Register all route modules
    app.include_router(health_routes.router)
    app.include_router(auth_routes.router)
    app.include_router(admin_routes.router)
    app.include_router(trend_routes.router)
    app.include_router(poster_routes.router)
    app.include_router(description_routes.router)

    return app


# Create the app instance (used by uvicorn)
app = create_app()
