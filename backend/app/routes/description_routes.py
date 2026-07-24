"""
TrendifyAI — Description Generation Routes
SEO product description generation endpoint.

► Committee: Open this file to change the description generation API endpoint.
"""

import json
import re
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response, JSONResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.models.description import Description
from app.schemas.generation_schemas import DescriptionRequest
from app.services.description_service import generate_description_text, compute_seo_score
from app import state

router = APIRouter(tags=["Descriptions"])


# ── Product Intelligence Database for Keyword Suggestions ─────
PRODUCT_INTELLIGENCE = {
    "headphone": {
        "keywords": ["bluetooth", "noise cancelling", "wireless headphones", "over-ear", "bass boost", "hi-fi audio", "ANC", "long battery life", "foldable design", "comfortable fit"],
        "features": ["Active Noise Cancellation", "40h battery life", "Bluetooth 5.3", "Memory foam ear cushions", "Fast charging (10min = 3h)", "Foldable & portable design", "Built-in microphone", "Multi-device pairing"],
    },
    "earbuds": {
        "keywords": ["true wireless", "bluetooth earbuds", "noise cancelling earbuds", "in-ear", "waterproof", "sport earbuds", "low latency", "deep bass"],
        "features": ["Active Noise Cancellation", "IPX5 waterproof", "Touch controls", "30h total battery with case", "Bluetooth 5.3", "Ergonomic fit", "Wireless charging case", "Transparency mode"],
    },
    "speaker": {
        "keywords": ["bluetooth speaker", "portable speaker", "waterproof speaker", "360 sound", "bass boost", "outdoor speaker", "party speaker", "smart speaker"],
        "features": ["360° surround sound", "IPX7 waterproof", "20h battery life", "Built-in microphone", "TWS pairing", "RGB light show", "USB-C charging", "Compact & portable"],
    },
    "watch": {
        "keywords": ["smartwatch", "fitness tracker", "heart rate monitor", "GPS watch", "smart watch for men", "smart watch for women", "health monitoring", "sleep tracker"],
        "features": ["Heart rate & SpO2 monitoring", "Built-in GPS", "5ATM water resistance", "7-day battery life", "Sleep tracking", "100+ sport modes", "AMOLED display", "Customizable watch faces"],
    },
    "phone": {
        "keywords": ["smartphone", "5G phone", "camera phone", "Android phone", "flagship phone", "budget phone", "AMOLED display", "fast charging"],
        "features": ["108MP main camera", "5G connectivity", "120Hz AMOLED display", "5000mAh battery", "67W fast charging", "8GB RAM", "Under-display fingerprint", "Gorilla Glass protection"],
    },
    "laptop": {
        "keywords": ["gaming laptop", "business laptop", "ultrabook", "lightweight laptop", "student laptop", "high performance", "portable laptop", "best laptop"],
        "features": ["16GB DDR5 RAM", "512GB NVMe SSD", "15.6\" FHD IPS display", "Intel Core i7 / AMD Ryzen 7", "Backlit keyboard", "Thunderbolt 4 port", "All-day battery life", "Lightweight aluminum chassis"],
    },
    "keyboard": {
        "keywords": ["mechanical keyboard", "gaming keyboard", "wireless keyboard", "RGB keyboard", "ergonomic keyboard", "compact keyboard", "60% keyboard", "hot-swappable"],
        "features": ["Mechanical switches", "RGB backlighting", "Hot-swappable keys", "N-key rollover", "USB-C wired/wireless", "PBT keycaps", "Ergonomic wrist rest", "Programmable macros"],
    },
    "mouse": {
        "keywords": ["gaming mouse", "wireless mouse", "ergonomic mouse", "lightweight mouse", "RGB mouse", "optical sensor", "DPI adjustable", "rechargeable mouse"],
        "features": ["25,600 DPI optical sensor", "Lightweight (< 70g)", "6 programmable buttons", "RGB lighting", "Wireless + Bluetooth dual mode", "70h battery life", "PTFE glide feet", "Ergonomic grip design"],
    },
    "camera": {
        "keywords": ["digital camera", "mirrorless camera", "DSLR camera", "vlogging camera", "4K camera", "action camera", "compact camera", "camera for beginners"],
        "features": ["4K 60fps video recording", "26MP APS-C sensor", "5-axis image stabilization", "Flip screen for vlogging", "Wi-Fi + Bluetooth", "Eye autofocus", "Weather-sealed body", "USB-C charging"],
    },
    "charger": {
        "keywords": ["fast charger", "wireless charger", "USB-C charger", "GaN charger", "portable charger", "multi-port charger", "car charger", "MagSafe charger"],
        "features": ["65W GaN technology", "USB-C PD 3.0", "Multiple ports (USB-C + USB-A)", "Compact foldable plug", "Universal compatibility", "Overcharge protection", "LED indicator", "Travel-friendly design"],
    },
    "power bank": {
        "keywords": ["portable charger", "power bank 20000mah", "fast charging power bank", "slim power bank", "solar power bank", "USB-C power bank", "laptop power bank", "wireless power bank"],
        "features": ["20,000mAh capacity", "65W PD fast charging", "USB-C + USB-A dual output", "LED battery indicator", "Charge 3 devices simultaneously", "Airline approved", "Slim & lightweight", "Pass-through charging"],
    },
    "bottle": {
        "keywords": ["water bottle", "insulated bottle", "stainless steel bottle", "smart water bottle", "gym bottle", "BPA free", "thermos bottle", "sports water bottle"],
        "features": ["Double-wall vacuum insulation", "24h cold / 12h hot", "BPA-free materials", "Leak-proof lid", "One-hand operation", "Fits standard cup holders", "Easy-clean wide mouth", "Durable stainless steel"],
    },
    "backpack": {
        "keywords": ["laptop backpack", "travel backpack", "anti-theft backpack", "school backpack", "hiking backpack", "waterproof backpack", "USB charging backpack", "minimalist backpack"],
        "features": ["Padded 15.6\" laptop compartment", "USB charging port", "Anti-theft hidden zipper", "Water-resistant fabric", "Ergonomic shoulder straps", "Multiple organizer pockets", "Luggage strap", "Breathable back panel"],
    },
    "chair": {
        "keywords": ["office chair", "gaming chair", "ergonomic chair", "mesh chair", "adjustable chair", "lumbar support chair", "executive chair", "desk chair"],
        "features": ["Adjustable lumbar support", "4D armrests", "Breathable mesh back", "135° recline", "Height adjustable", "360° swivel", "High-density foam seat", "Heavy-duty base (up to 300lbs)"],
    },
    "desk": {
        "keywords": ["standing desk", "computer desk", "gaming desk", "L-shaped desk", "adjustable desk", "home office desk", "writing desk", "electric standing desk"],
        "features": ["Electric height adjustment", "Memory presets (3 positions)", "Anti-collision system", "Cable management tray", "Spacious 55\" x 28\" surface", "Sturdy steel frame", "Easy assembly", "Supports up to 220lbs"],
    },
    "light": {
        "keywords": ["LED light", "desk lamp", "ring light", "smart light", "LED strip", "night light", "reading lamp", "rechargeable light"],
        "features": ["Adjustable color temperature", "Touch/remote control", "USB rechargeable", "Eye-care flicker-free", "Multiple brightness levels", "Flexible gooseneck", "Timer auto-off", "Energy efficient LED"],
    },
    "shirt": {
        "keywords": ["men's shirt", "cotton shirt", "casual shirt", "formal shirt", "slim fit shirt", "breathable shirt", "wrinkle-free", "button-down shirt"],
        "features": ["100% premium cotton", "Breathable fabric", "Wrinkle-resistant", "Slim fit cut", "Reinforced stitching", "Machine washable", "Available in 10+ colors", "UPF 50+ sun protection"],
    },
    "shoes": {
        "keywords": ["running shoes", "sneakers", "walking shoes", "athletic shoes", "comfortable shoes", "breathable shoes", "lightweight shoes", "memory foam shoes"],
        "features": ["Breathable mesh upper", "Memory foam insole", "Lightweight EVA sole", "Non-slip rubber outsole", "Arch support", "Shock absorption", "True-to-size fit", "Machine washable"],
    },
    "skin": {
        "keywords": ["skincare", "face serum", "moisturizer", "anti-aging", "sunscreen", "vitamin C serum", "hyaluronic acid", "natural skincare"],
        "features": ["Dermatologist tested", "Paraben-free formula", "Suitable for all skin types", "Fast-absorbing", "Cruelty-free & vegan", "Visible results in 2 weeks", "SPF 50+ protection", "Hydrates for 24 hours"],
    },
    "supplement": {
        "keywords": ["vitamin supplement", "protein powder", "health supplement", "multivitamin", "omega 3", "pre-workout", "collagen supplement", "immune booster"],
        "features": ["GMP certified", "Third-party lab tested", "Non-GMO ingredients", "Easy-to-swallow capsules", "30/60/90 day supply", "No artificial fillers", "Gluten-free", "Made in USA"],
    },
    "toy": {
        "keywords": ["kids toy", "educational toy", "STEM toy", "building blocks", "remote control toy", "outdoor toy", "toy for toddlers", "gift for kids"],
        "features": ["Non-toxic ABS plastic", "STEM learning certified", "Age-appropriate design", "Battery included", "Bright colorful design", "Develops motor skills", "Easy to assemble", "Gift-ready packaging"],
    },
    "pet": {
        "keywords": ["dog toy", "pet bed", "cat toy", "pet accessories", "dog leash", "pet grooming", "pet feeder", "pet carrier"],
        "features": ["Durable chew-proof material", "Machine washable cover", "Non-slip bottom", "Suitable for all breeds", "Eco-friendly materials", "Veterinarian approved", "Easy to clean", "Portable & lightweight"],
    },
}

# Generic fallback for unrecognized products
GENERIC_SUGGESTIONS = {
    "keywords": ["best selling", "top rated", "premium quality", "high performance", "value for money", "durable", "eco-friendly", "trending"],
    "features": ["Premium build quality", "Compact & portable design", "Easy to use", "Long-lasting durability", "30-day money-back guarantee", "Fast & free shipping", "Excellent customer reviews", "Gift-ready packaging"],
}


def _match_product(product_name: str) -> dict:
    """Match product name against intelligence database using keyword matching."""
    name_lower = product_name.lower()
    
    best_match = None
    best_score = 0
    
    for key, data in PRODUCT_INTELLIGENCE.items():
        # Check if key appears in the product name
        if key in name_lower:
            score = len(key)  # Longer matches are better
            if score > best_score:
                best_score = score
                best_match = data
    
    if best_match:
        return best_match
    
    return GENERIC_SUGGESTIONS


@router.get("/api/suggest-keywords")
async def suggest_keywords(
    product_name: str = Query(..., min_length=2, description="Product name to get suggestions for")
):
    """
    Returns suggested SEO keywords and key features based on a product name.
    Uses a curated product intelligence database for instant results.
    """
    suggestions = _match_product(product_name)
    
    return JSONResponse({
        "product_name": product_name,
        "suggested_keywords": suggestions["keywords"],
        "suggested_features": suggestions["features"],
    })


@router.post("/api/generate-description")
async def generate_description(req: DescriptionRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if state.llm_model is None or state.llm_tokenizer is None:
        return Response(content='{"error": "LLM model not loaded."}', status_code=500, media_type="application/json")

    print(f"Generating description for: {req.productName} ({req.tone}, ~{req.wordCount} words)")

    try:
        content = generate_description_text(req.productName, req.category, req.keywords, req.tone, req.wordCount)
    except Exception as e:
        print(f"LLM inference error: {e}")
        return Response(content=json.dumps({"error": f"LLM inference failed: {str(e)}"}), status_code=500, media_type="application/json")

    seo_result = compute_seo_score(content, req.keywords, req.wordCount)
    print(f"Done: {seo_result['wordCount']} words, SEO score: {seo_result['total']}")

    state.usage_stats["descriptions_generated"] += 1

    new_desc = Description(user_id=current_user.id, product_name=req.productName, content=content, seo_score=seo_result["total"])
    db.add(new_desc)
    db.commit()

    return Response(
        content=json.dumps({
            "content": content, "seoScore": seo_result["total"],
            "seoBreakdown": seo_result["breakdown"], "wordCount": seo_result["wordCount"],
            "keywordsFound": seo_result["keywordsFound"], "keywordsTotal": seo_result["keywordsTotal"],
            "description_id": new_desc.id
        }),
        media_type="application/json"
    )

