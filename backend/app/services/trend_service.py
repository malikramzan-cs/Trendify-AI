"""
TrendifyAI — Trend Discovery Service
Multi-source pipeline: Amazon RSS + Reddit + eBay + DuckDuckGo + GitHub.
No PyTrends. No scraping. No Error 429.

► Committee: Open this file to change how trending products are discovered and analyzed.
"""

import json
import asyncio
from datetime import datetime, timedelta
from typing import Optional

from app import config
from app.config import TRENDS_CACHE_TTL_HOURS
from app.services.trend_engine import (
    TrendEngine, MARKET_CONFIG, ProfitScorer
)

# ── Engine & Scorer Singletons ────────────────────────────────────
# Initialized lazily on first use (env vars may not be ready at import time)
_engine: Optional[TrendEngine] = None
_scorer = ProfitScorer()

# ── Regional Trends Cache ────────────────────────────────────────
REGIONAL_TRENDS_CACHE = {}
_region_locks: dict[str, asyncio.Lock] = {}


def _get_engine() -> TrendEngine:
    """Helper to initialize the engine with keys from config."""
    global _engine
    if _engine is None:
        _engine = TrendEngine(
            rapidapi_key=config.RAPIDAPI_KEY,
            serpapi_key=config.SERPAPI_KEY,
            ebay_app_id=config.EBAY_APP_ID,
        )
    return _engine


def _get_region_lock(region: str) -> asyncio.Lock:
    if region not in _region_locks:
        _region_locks[region] = asyncio.Lock()
    return _region_locks[region]


def get_engine_source_names() -> list[str]:
    """Return active source names for health check."""
    return _get_engine().get_source_names()


async def fetch_trending_products(
    region: str = "GLOBAL",
    limit: int = 20,
    min_score: float = 25.0,
    category: Optional[str] = None,
) -> dict:
    """
    Main trending products endpoint handler.
    Returns real-time products from 5 concurrent free sources.
    """
    region = region.upper()
    if region not in MARKET_CONFIG:
        region = "GLOBAL"

    # Check cache
    now = datetime.now()
    if region in REGIONAL_TRENDS_CACHE:
        cache = REGIONAL_TRENDS_CACHE[region]
        if now - cache["timestamp"] < timedelta(hours=TRENDS_CACHE_TTL_HOURS):
            products = cache["data"]
            if category:
                products = [p for p in products if p["category"].lower() == category.lower()]
            return {
                "status": "success",
                "region": region,
                "region_label": MARKET_CONFIG.get(region, {}).get("label", region),
                "total": len(products[:limit]),
                "products": products[:limit],
                "cached": True,
            }

    # Acquire per-region lock
    lock = _get_region_lock(region)
    async with lock:
        # Double-check cache after lock
        now = datetime.now()
        if region in REGIONAL_TRENDS_CACHE:
            cache = REGIONAL_TRENDS_CACHE[region]
            if now - cache["timestamp"] < timedelta(hours=TRENDS_CACHE_TTL_HOURS):
                products = cache["data"]
                if category:
                    products = [p for p in products if p["category"].lower() == category.lower()]
                return {
                    "status": "success",
                    "region": region,
                    "region_label": MARKET_CONFIG.get(region, {}).get("label", region),
                    "total": len(products[:limit]),
                    "products": products[:limit],
                    "cached": True,
                }

        # Fetch fresh data from all sources
        engine = _get_engine()
        try:
            products = await engine.discover(
                region=region,
                limit=50,  # Fetch more, cache all, slice later
                min_opportunity_score=min_score,
            )

            # Cache the full result set
            if products:
                REGIONAL_TRENDS_CACHE[region] = {
                    "timestamp": datetime.now(),
                    "data": products,
                }

            if category:
                products = [p for p in products if p["category"].lower() == category.lower()]

            return {
                "status": "success",
                "region": region,
                "region_label": MARKET_CONFIG.get(region, {}).get("label", region),
                "total": len(products[:limit]),
                "products": products[:limit],
                "cached": False,
            }
        except Exception as e:
            print(f"[TrendService] Discovery error: {e}")
            return {
                "status": "error",
                "region": region,
                "region_label": MARKET_CONFIG.get(region, {}).get("label", region),
                "total": 0,
                "products": [],
                "error": str(e),
            }


def score_custom_product(title: str, category: str = "General", price: float = 30.0, source: str = "Manual") -> dict:
    """Score any product for profit potential."""
    raw = {
        "title": title,
        "category": category,
        "price_estimate": price,
        "source": source,
        "raw_score": 0.5,
    }
    trend, profit, opp = _scorer.score(raw)
    profit_details = _scorer.estimate_monthly_profit(price, category)

    return {
        "title": title,
        "category": category,
        "trend_score": trend,
        "profit_score": profit,
        "opportunity_score": opp,
        "verdict": (
            "🔥 High Opportunity" if opp >= 70 else
            "✅ Worth Testing" if opp >= 50 else
            "⚠️ Moderate Potential" if opp >= 30 else
            "❌ Low Opportunity"
        ),
        **profit_details,
    }


def get_supported_regions() -> list[dict]:
    """Returns all supported markets/regions."""
    return [
        {"code": code, "label": config["label"], "currency": config["currency"]}
        for code, config in MARKET_CONFIG.items()
    ]


def get_supported_categories() -> list[str]:
    """Returns available product categories."""
    return [
        "Electronics", "Gaming", "Fashion", "Home & Kitchen",
        "Beauty", "Sports", "Pet Supplies", "Technology", "Trending", "General"
    ]
