"""
TrendSearch model — caches product trend analysis results.

► Committee: Open this file to change trend search database fields.
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base


class TrendSearch(Base):
    __tablename__ = "trend_searches"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    keyword = Column(String)
    region = Column(String)
    data_json = Column(Text)  # Store results as JSON string
    created_at = Column(DateTime, default=datetime.utcnow)

    owner = relationship("User", back_populates="trend_searches")
