"""
TrendifyAI — Application Configuration
All environment variables and constants are centralized here.

► Committee: Open this file to change any environment variable, secret key, or constant.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ── Base Paths ──────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # backend/

# ── JWT Configuration ──────────────────────────────────────────────
JWT_SECRET = os.getenv("JWT_SECRET", "trendify-ai-ultra-secure-key-2025")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours
JWT_EXPIRES_MIN = ACCESS_TOKEN_EXPIRE_MINUTES # Added for compatibility with OTP module

# ── OTP Configuration ─────────────────────────────────────────────
OTP_LENGTH = int(os.getenv("OTP_LENGTH", "6"))
OTP_EXPIRES_MIN = int(os.getenv("OTP_EXPIRES_MIN", "10"))
OTP_RESEND_COOLDOWN_SEC = int(os.getenv("OTP_RESEND_COOLDOWN_SEC", "60"))

# ── SMTP Configuration ────────────────────────────────────────────
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_TLS = os.getenv("SMTP_TLS", "True").lower() == "true"
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
SMTP_FROM_NAME = os.getenv("SMTP_FROM_NAME", "Trendify AI")
SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL", SMTP_USER)

# ── AI Model Paths ────────────────────────────────────────────────
MODEL_DIR = os.path.join(BASE_DIR, "models")
SD_MODEL_PATH = os.path.join(MODEL_DIR, "sdxl-inpainting")
LLM_MODEL_PATH = os.path.join(MODEL_DIR, "qwen2.5-seo-finetuned")

# ── Trends Configuration ──────────────────────────────────────────
TRENDS_CACHE_TTL_HOURS = 1  # Cache trends for 1 hour (real-time multi-source data)

# ── Trend Engine — Optional API Keys ─────────────────────────────
# System works without these (Amazon RSS + DuckDuckGo + GitHub are free)
# Add Reddit/eBay keys for richer data
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET")
EBAY_APP_ID = os.getenv("EBAY_APP_ID")

# NEW: RapidAPI & SerpAPI Keys
RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY")
SERPAPI_KEY = os.getenv("SERPAPI_KEY")

# ── General App Settings ──────────────────────────────────────────
APP_NAME = "Trendify AI"

# ── Google OAuth ──────────────────────────────────────────────
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")

# ── Google Gemini API (Image Generation) ─────────────────────
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
