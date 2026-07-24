"""
TrendifyAI - Trend Discovery Engine
====================================
Multi-source, 100% FREE APIs. No scraping. No rate-limit errors.
Sources: Reddit PRAW + Amazon RSS + eBay + DuckDuckGo Trends + GitHub Topics

Architecture:
  Source Layer  →  Normalizer  →  Profit Scorer  →  Region Filter  →  API Response

► Committee: Open this file to change how products are discovered from external sources.
"""

import asyncio
import aiohttp
import feedparser
import re
import hashlib
from datetime import datetime
from collections import defaultdict
from typing import Optional
from dataclasses import dataclass, field, asdict


# ─────────────────────────────────────────────
#  REGION CONFIGURATION
# ─────────────────────────────────────────────
MARKET_CONFIG = {
    "US": {
        "label": "United States",
        "amazon_tld": "com",
        "amazon_categories": ["electronics", "toys-and-games", "sports", "home", "beauty", "health", "kitchen", "pet-supplies"],
        "ebay_site_id": "0",
        "currency": "USD",
        "reddit_subs": ["BuyItForLife", "frugalmalefashion", "shutupandtakemymoney",
                        "ProductReviews", "AmazonDeals", "deals"],
        "price_range": (15, 150),
    },
    "UK": {
        "label": "United Kingdom",
        "amazon_tld": "co.uk",
        "amazon_categories": ["electronics", "garden", "home-kitchen", "beauty", "sports", "toys"],
        "ebay_site_id": "3",
        "currency": "GBP",
        "reddit_subs": ["HotUKDeals", "uktechdeals", "UKPersonalFinance", "BuyItForLife"],
        "price_range": (10, 120),
    },
    "DE": {
        "label": "Germany",
        "amazon_tld": "de",
        "amazon_categories": ["electronics", "sport", "haushalt", "beauty", "spielzeug"],
        "ebay_site_id": "77",
        "currency": "EUR",
        "reddit_subs": ["de", "Finanzen", "BuyItForLife"],
        "price_range": (10, 130),
    },
    "CA": {
        "label": "Canada",
        "amazon_tld": "ca",
        "amazon_categories": ["electronics", "sports", "home", "beauty", "toys"],
        "ebay_site_id": "2",
        "currency": "CAD",
        "reddit_subs": ["canadadeals", "PersonalFinanceCanada", "BuyItForLife"],
        "price_range": (15, 160),
    },
    "AU": {
        "label": "Australia",
        "amazon_tld": "com.au",
        "amazon_categories": ["electronics", "sports", "home", "beauty"],
        "ebay_site_id": "15",
        "currency": "AUD",
        "reddit_subs": ["ozdeals", "australianpolitics", "BuyItForLife"],
        "price_range": (15, 180),
    },
    "IN": {
        "label": "India",
        "amazon_tld": "in",
        "amazon_categories": ["electronics", "fashion", "home-kitchen", "sports", "beauty"],
        "ebay_site_id": "203",
        "currency": "INR",
        "reddit_subs": ["india", "IndiaShopping", "IndiaGrowth"],
        "price_range": (200, 5000),
    },
    "PK": {
        "label": "Pakistan",
        "amazon_tld": None,
        "amazon_categories": [],
        "ebay_site_id": None,
        "currency": "PKR",
        "reddit_subs": ["pakistan", "PakistanTech"],
        "price_range": (500, 15000),
    },
    "AE": {
        "label": "UAE / Middle East",
        "amazon_tld": "ae",
        "amazon_categories": ["electronics", "home", "beauty", "fashion", "sports"],
        "ebay_site_id": None,
        "currency": "AED",
        "reddit_subs": ["dubai", "UAE", "saudiarabia"],
        "price_range": (20, 500),
    },
    "GLOBAL": {
        "label": "Global",
        "amazon_tld": "com",
        "amazon_categories": ["electronics", "toys-and-games", "sports", "home", "beauty", "health"],
        "ebay_site_id": "0",
        "currency": "USD",
        "reddit_subs": ["BuyItForLife", "shutupandtakemymoney", "ProductReviews",
                        "deals", "AmazonDeals", "frugalmalefashion", "tech"],
        "price_range": (15, 200),
    },
}

# High-demand e-commerce keywords for scoring
HIGH_VALUE_KEYWORDS = {
    "premium": 1.3, "wireless": 1.25, "smart": 1.2, "portable": 1.15,
    "eco": 1.1, "sustainable": 1.1, "foldable": 1.2, "magnetic": 1.15,
    "waterproof": 1.1, "rechargeable": 1.2, "mini": 1.05, "pro": 1.15,
    "ultra": 1.1, "fast": 1.1, "gaming": 1.2, "led": 1.1, "solar": 1.15,
    "adjustable": 1.05, "ergonomic": 1.1, "multifunctional": 1.15,
    "organizer": 1.1, "tracker": 1.2, "bluetooth": 1.2, "usb-c": 1.15,
}

# Low-margin / overcrowded product signals
LOW_VALUE_KEYWORDS = [
    "book", "magazine", "dvd", "cd", "used", "refurbished",
    "generic", "basic", "cheap", "bundle", "lot of",
]


# ─────────────────────────────────────────────
#  DATA MODELS
# ─────────────────────────────────────────────
@dataclass
class TrendProduct:
    id: str
    title: str
    category: str
    source: str
    region: str
    trend_score: float
    profit_score: float
    opportunity_score: float
    price_estimate: float
    currency: str
    signals: list
    url: str
    fetched_at: str
    tags: list = field(default_factory=list)

    def to_dict(self):
        return asdict(self)


# ─────────────────────────────────────────────
#  SOURCE 1: RAPIDAPI REAL-TIME AMAZON DATA
# ─────────────────────────────────────────────
class RapidAPIAmazonSource:
    """
    RapidAPI: Real-Time Amazon Data (bestsellers endpoint).
    Requires RAPIDAPI_KEY.
    """
    NAME = "Amazon Real-Time"

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.host = "real-time-amazon-data.p.rapidapi.com"

    async def fetch(self, region: str) -> list[dict]:
        if not self.api_key:
            return []
            
        config = MARKET_CONFIG.get(region, MARKET_CONFIG["GLOBAL"])
        country = region if region in ["US", "GB", "DE", "CA", "AU", "IN"] else "US"
        if region == "UK": country = "GB"

        results = []
        url = "https://real-time-amazon-data.p.rapidapi.com/bestsellers"
        headers = {
            "X-RapidAPI-Key": self.api_key,
            "X-RapidAPI-Host": self.host
        }

        # Just grab the first category for speed and to save API limits
        category = config["amazon_categories"][0] if config["amazon_categories"] else "electronics"
        
        querystring = {"category": category, "page": "1", "country": country}

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers, params=querystring, timeout=10) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        products = data.get("data", {}).get("bestsellers", [])
                        for i, item in enumerate(products[:10]):
                            title = item.get("product_title", "")
                            price_str = item.get("product_price", "")
                            price = self._extract_price(price_str, config["price_range"])
                            
                            results.append({
                                "title": title[:120],
                                "category": category.title(),
                                "source": self.NAME,
                                "url": item.get("product_url", ""),
                                "rank": i + 1,
                                "price_estimate": price,
                                "currency": config["currency"],
                                "region": region,
                                "signals": [f"Amazon #{i+1} Bestseller", f"Category: {category}"],
                                "raw_score": max(0, (10 - i) / 10),
                            })
        except Exception as e:
            print(f"[RapidAPIAmazon] error: {e}")

        return results

    def _extract_price(self, text: str, price_range: tuple) -> float:
        if not text:
            return (price_range[0] + price_range[1]) / 2
        matches = re.findall(r"[\d,]+\.?\d*", text)
        if matches:
            try:
                price = float(matches[0].replace(",", ""))
                return price
            except:
                pass
        return (price_range[0] + price_range[1]) / 2


# ─────────────────────────────────────────────
#  SOURCE 2: EBAY FINDING API (FREE)
# ─────────────────────────────────────────────
class EbayTrendSource:
    """
    eBay's Finding API is free (just register for an App ID).
    findPopularItems endpoint = real purchase velocity data.
    """
    NAME = "eBay Popular"

    def __init__(self, app_id: str):
        self.app_id = app_id
        self.base_url = "https://svcs.ebay.com/services/search/FindingService/v1"

    async def fetch(self, region: str) -> list[dict]:
        config = MARKET_CONFIG.get(region, MARKET_CONFIG["GLOBAL"])
        site_id = config.get("ebay_site_id")
        if not site_id:
            return []

        results = []
        categories = ["Electronics", "Collectibles", "Home & Garden", "Sporting Goods", "Toys"]

        async with aiohttp.ClientSession() as session:
            for category in categories[:3]:
                params = {
                    "OPERATION-NAME": "findPopularItems",
                    "SERVICE-VERSION": "1.0.0",
                    "SECURITY-APPNAME": self.app_id,
                    "RESPONSE-DATA-FORMAT": "JSON",
                    "categoryName": category,
                    "paginationInput.entriesPerPage": "10",
                    "eBaySite": site_id,
                }
                try:
                    async with session.get(self.base_url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                        data = await resp.json(content_type=None)
                        items = (data
                                 .get("findPopularItemsResponse", [{}])[0]
                                 .get("searchResult", [{}])[0]
                                 .get("item", []))
                        for i, item in enumerate(items[:8]):
                            title = item.get("title", [""])[0]
                            price_val = (item.get("sellingStatus", [{}])[0]
                                        .get("currentPrice", [{}])[0]
                                        .get("__value__", "0"))
                            price = float(price_val) if price_val else 0

                            results.append({
                                "title": title[:120],
                                "category": category,
                                "source": self.NAME,
                                "url": item.get("viewItemURL", [""])[0],
                                "rank": i + 1,
                                "price_estimate": price or (config["price_range"][0] + config["price_range"][1]) / 2,
                                "currency": config["currency"],
                                "region": region,
                                "signals": [f"eBay Popular #{i+1}", f"Category: {category}"],
                                "raw_score": max(0, (8 - i) / 8),
                            })
                except Exception as e:
                    print(f"[eBay] {category}: {e}")

        return results


# ─────────────────────────────────────────────
#  SOURCE 3: SERPAPI GOOGLE SHOPPING
# ─────────────────────────────────────────────
class SerpAPISource:
    """
    SerpAPI Google Shopping results.
    Requires SERPAPI_KEY.
    """
    NAME = "Google Shopping"

    def __init__(self, api_key: str):
        self.api_key = api_key

    async def fetch(self, region: str) -> list[dict]:
        if not self.api_key:
            return []
            
        config = MARKET_CONFIG.get(region, MARKET_CONFIG["GLOBAL"])
        country = region.lower() if region != "GLOBAL" else "us"
        if region == "UK": country = "uk"

        results = []
        url = "https://serpapi.com/search.json"
        
        params = {
            "engine": "google_shopping",
            "q": "best selling products",
            "gl": country,
            "hl": "en",
            "api_key": self.api_key
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=10) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        products = data.get("shopping_results", [])
                        for i, item in enumerate(products[:10]):
                            title = item.get("title", "")
                            price_raw = item.get("price", 0)
                            # Handle price which might be returned as a string with currency symbol
                            price_val = 0
                            if isinstance(price_raw, str):
                                matches = re.findall(r"[\d,]+\.?\d*", price_raw)
                                if matches:
                                    price_val = float(matches[0].replace(",", ""))
                            elif isinstance(price_raw, (int, float)):
                                price_val = float(price_raw)
                            
                            price = price_val if price_val > 0 else (config["price_range"][0] + config["price_range"][1]) / 2
                            
                            results.append({
                                "title": title[:120],
                                "category": "Trending",
                                "source": self.NAME,
                                "url": item.get("product_link", item.get("link", "")),
                                "rank": i + 1,
                                "price_estimate": price,
                                "currency": config["currency"],
                                "region": region,
                                "signals": [f"Google Shopping Top Result", "High Search Volume"],
                                "raw_score": max(0, (10 - i) / 10),
                            })
        except Exception as e:
            print(f"[SerpAPI] error: {e}")

        return results





# ─────────────────────────────────────────────
#  PROFIT INTELLIGENCE SCORER
# ─────────────────────────────────────────────
class ProfitScorer:
    """
    Proprietary scoring formula:
    Profit Score = (Demand × 0.35) + (Margin × 0.30) + (Competition Gap × 0.20) + (Keyword Premium × 0.15)
    """

    COGS_BY_CATEGORY = {
        "Electronics": 0.55, "Gaming": 0.58, "Fashion": 0.35,
        "Home & Kitchen": 0.40, "Beauty": 0.30, "Sports": 0.42,
        "Pet Supplies": 0.38, "Technology": 0.60, "Trending": 0.40, "General": 0.45,
    }

    COMPETITION_BY_SOURCE = {
        "Amazon Real-Time": 0.85, "Google Shopping": 0.70,
        "eBay Popular": 0.65,
    }

    def score(self, raw: dict) -> tuple[float, float, float]:
        """Returns (trend_score, profit_score, opportunity_score) all 0–100"""
        title = raw["title"].lower()
        category = raw.get("category", "General")
        price = raw.get("price_estimate", 30)
        source = raw.get("source", "General")
        raw_score = raw.get("raw_score", 0.5)

        # 1. TREND SCORE
        trend = raw_score
        for kw, multiplier in HIGH_VALUE_KEYWORDS.items():
            if kw in title:
                trend = min(1.0, trend * multiplier)
        for kw in LOW_VALUE_KEYWORDS:
            if kw in title:
                trend *= 0.7

        # 2. MARGIN SCORE
        cogs_pct = self.COGS_BY_CATEGORY.get(category, 0.45)
        cogs = price * cogs_pct
        shipping = min(8, price * 0.08)
        fees = price * 0.15
        net_margin = (price - cogs - shipping - fees) / price if price > 0 else 0
        margin_score = max(0, min(1.0, net_margin * 2))

        # 3. COMPETITION GAP SCORE
        competition_level = self.COMPETITION_BY_SOURCE.get(source, 0.5)
        competition_gap = 1.0 - competition_level

        # 4. KEYWORD PREMIUM SCORE
        keyword_premium = 0.3
        for kw in HIGH_VALUE_KEYWORDS:
            if kw in title:
                keyword_premium = min(1.0, keyword_premium + 0.12)

        # WEIGHTED FORMULA
        profit_score = (
            trend * 0.35 +
            margin_score * 0.30 +
            competition_gap * 0.20 +
            keyword_premium * 0.15
        )

        # OPPORTUNITY SCORE = geometric mean
        opportunity_score = (trend * profit_score) ** 0.5

        return (
            round(trend * 100, 1),
            round(profit_score * 100, 1),
            round(opportunity_score * 100, 1),
        )

    def estimate_monthly_profit(self, price: float, category: str) -> dict:
        cogs_pct = self.COGS_BY_CATEGORY.get(category, 0.45)
        cogs = price * cogs_pct
        fees = price * 0.15
        shipping = min(8, price * 0.08)
        net_per_unit = price - cogs - fees - shipping
        monthly_units = 120
        return {
            "net_per_unit": round(net_per_unit, 2),
            "monthly_units_est": monthly_units,
            "monthly_profit_est": round(net_per_unit * monthly_units, 2),
            "roi_pct": round((net_per_unit / cogs) * 100, 1) if cogs > 0 else 0,
        }


# ─────────────────────────────────────────────
#  MAIN TREND ENGINE (ORCHESTRATOR)
# ─────────────────────────────────────────────
class TrendEngine:
    """
    Orchestrates all sources, deduplicates, scores, and returns
    ranked profitable trending products for any region.
    """

    def __init__(
        self,
        rapidapi_key: Optional[str] = None,
        serpapi_key: Optional[str] = None,
        ebay_app_id: Optional[str] = None,
    ):
        self.scorer = ProfitScorer()
        self.sources = []

        if rapidapi_key:
            self.sources.append(RapidAPIAmazonSource(rapidapi_key))
        
        if serpapi_key:
            self.sources.append(SerpAPISource(serpapi_key))

        if ebay_app_id:
            self.sources.append(EbayTrendSource(ebay_app_id))

    def get_source_names(self) -> list[str]:
        return [s.NAME for s in self.sources]

    async def discover(
        self,
        region: str = "GLOBAL",
        limit: int = 20,
        min_opportunity_score: float = 30.0,
    ) -> list[dict]:
        """Main entry point. Returns top trending + profitable products."""
        region = region.upper()
        if region not in MARKET_CONFIG:
            region = "GLOBAL"

        # Fetch from all sources concurrently
        tasks = [source.fetch(region) for source in self.sources]
        all_results_nested = await asyncio.gather(*tasks, return_exceptions=True)

        raw_products = []
        for result in all_results_nested:
            if isinstance(result, list):
                raw_products.extend(result)

        # Deduplicate by title similarity
        raw_products = self._deduplicate(raw_products)

        # Score each product
        scored = []
        for raw in raw_products:
            trend_score, profit_score, opp_score = self.scorer.score(raw)
            if opp_score < min_opportunity_score:
                continue

            product_id = hashlib.md5(raw["title"].encode()).hexdigest()[:10]
            profit_details = self.scorer.estimate_monthly_profit(
                raw["price_estimate"], raw.get("category", "General")
            )

            product = TrendProduct(
                id=product_id,
                title=raw["title"],
                category=raw.get("category", "General"),
                source=raw["source"],
                region=region,
                trend_score=trend_score,
                profit_score=profit_score,
                opportunity_score=opp_score,
                price_estimate=raw["price_estimate"],
                currency=raw["currency"],
                signals=raw.get("signals", []),
                url=raw.get("url", ""),
                fetched_at=datetime.utcnow().isoformat(),
                tags=self._generate_tags(raw),
            )

            scored.append({**product.to_dict(), **profit_details})

        # Sort by opportunity score descending
        scored.sort(key=lambda x: x["opportunity_score"], reverse=True)
        return scored[:limit]

    def _deduplicate(self, products: list[dict]) -> list[dict]:
        seen = {}
        for p in products:
            key = re.sub(r"[^a-z0-9]", "", p["title"].lower())[:40]
            if key not in seen or p["raw_score"] > seen[key]["raw_score"]:
                seen[key] = p
        return list(seen.values())

    def _generate_tags(self, raw: dict) -> list[str]:
        title = raw["title"].lower()
        tags = []
        for kw in HIGH_VALUE_KEYWORDS:
            if kw in title:
                tags.append(kw.title())
        if raw.get("rank") and raw["rank"] <= 3:
            tags.append("Top 3 Bestseller")
        if raw["source"] == "Amazon Real-Time":
            tags.append("Viral")
        if raw.get("price_estimate", 0) > 80:
            tags.append("High Ticket")
        elif raw.get("price_estimate", 0) < 25:
            tags.append("Impulse Buy")
        return tags[:5]
