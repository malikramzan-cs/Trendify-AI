"""
User model — stores registered user accounts.

► Committee: Open this file to change user database fields (email, name, roles, etc.)
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    username = Column(String, unique=True, index=True, nullable=True) # Added for OTP module
    full_name = Column(String)
    hashed_password = Column(String)
    phone_number = Column(String, nullable=True) # Added for OTP module
    country = Column(String, nullable=True) # Added for OTP module
    role = Column(String, default="seller") # Added for OTP module
    
    is_active = Column(Boolean, default=True)
    is_admin = Column(Boolean, default=False)
    is_verified = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    posters = relationship("Poster", back_populates="owner")
    descriptions = relationship("Description", back_populates="owner")
    trend_searches = relationship("TrendSearch", back_populates="owner")
