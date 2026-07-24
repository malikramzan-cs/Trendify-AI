"""
TrendifyAI — ORM Models Package
Re-exports all SQLAlchemy models for convenient imports.
"""

from app.models.user import User
from app.models.poster import Poster
from app.models.description import Description
from app.models.trend_search import TrendSearch
from app.models.otp import EmailOTP, OTPStore

__all__ = ["User", "Poster", "Description", "TrendSearch", "EmailOTP", "OTPStore"]
