"""
Pydantic schemas for generation endpoints (poster, description).

► Committee: Open this file to change the request format for generation APIs.
"""

from pydantic import BaseModel


class ShadowRequest(BaseModel):
    image_base64: str


class DescriptionRequest(BaseModel):
    productName: str
    category: str
    keywords: list[str] = []
    tone: str = "Professional"
    wordCount: int = 100
