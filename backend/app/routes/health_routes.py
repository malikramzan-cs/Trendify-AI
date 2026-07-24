"""
TrendifyAI — Health & Stats Routes
Root, health check, stats, and history endpoints.

► Committee: Open this file to change health/stats/history API endpoints.
"""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.poster import Poster
from app.models.description import Description
from app import state

router = APIRouter(tags=["Health & Stats"])


@router.get("/")
async def root():
    return {"message": "TrendifyAI Backend is running", "api_base": "/api"}


@router.get("/api/health")
async def health_check():
    from app.services.trend_service import get_engine_source_names
    return JSONResponse({
        "status": "ok",
        "device": state.device,
        "models": {
            "image_pipeline": state.product_pipeline is not None,
            "sd_inpainting": state.pipe is not None,
            "llm": state.llm_model is not None,
        },
        "trend_sources": get_engine_source_names(),
    })


@router.get("/api/stats")
async def get_stats():
    return JSONResponse({
        "posters_generated": state.usage_stats["posters_generated"],
        "descriptions_generated": state.usage_stats["descriptions_generated"],
        "models_loaded": {
            "image_pipeline": state.product_pipeline is not None,
            "sd_inpainting": state.pipe is not None,
            "llm": state.llm_model is not None,
        },
        "device": state.device,
    })


@router.get("/api/history/posters")
async def get_poster_history(db: Session = Depends(get_db)):
    posters = db.query(Poster).order_by(Poster.created_at.desc()).limit(10).all()
    return posters


@router.get("/api/history/descriptions")
async def get_description_history(db: Session = Depends(get_db)):
    descs = db.query(Description).order_by(Description.created_at.desc()).limit(10).all()
    return descs
