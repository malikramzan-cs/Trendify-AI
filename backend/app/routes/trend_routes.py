"""
TrendifyAI — Trend Discovery Routes
Multi-source real-time trending product endpoints.

Endpoints:
  GET  /api/trending-products  — Discover trending + profitable products
  GET  /api/regions            — List supported markets
  GET  /api/categories         — List product categories
  POST /api/score-product      — Score a custom product for profit potential

► Committee: Open this file to change trending product API endpoints.
"""

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional

from app.services.trend_service import (
    fetch_trending_products,
    score_custom_product,
    get_supported_regions,
    get_supported_categories,
)

router = APIRouter(tags=["Trends"])


@router.get("/api/trending-products")
async def get_trending_products(
    region: str = Query(default="GLOBAL", description="Region code: US, UK, DE, CA, AU, IN, PK, AE, GLOBAL"),
    limit: int = Query(default=20, ge=5, le=50),
    min_score: float = Query(default=25.0, ge=0, le=100),
    category: Optional[str] = Query(default=None, description="Filter by category"),
):
    """
    Main endpoint: returns trending + profitable products for a region.
    Aggregates Amazon RSS + Reddit + eBay + DuckDuckGo + GitHub — all free.
    """
    result = await fetch_trending_products(
        region=region,
        limit=limit,
        min_score=min_score,
        category=category,
    )
    return JSONResponse(result)


@router.get("/api/regions")
async def get_regions():
    """Returns all supported markets/regions."""
    return get_supported_regions()


@router.get("/api/categories")
async def get_categories():
    """Returns available product categories."""
    return get_supported_categories()


class ProductScoreRequest(BaseModel):
    title: str
    category: str = "General"
    price: float = 30.0
    source: str = "Manual"


@router.post("/api/score-product")
async def score_product(req: ProductScoreRequest):
    """
    Score any product for profit potential.
    Useful for sellers who already have a product in mind.
    """
    result = score_custom_product(
        title=req.title,
        category=req.category,
        price=req.price,
        source=req.source,
    )
    return JSONResponse(result)
