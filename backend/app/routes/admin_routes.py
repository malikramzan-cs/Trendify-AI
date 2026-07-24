"""
TrendifyAI — Admin Routes
Admin-only endpoints for user management, stats, and activity logs.

► Committee: Open this file to change admin panel API endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_admin_user
from app.models.user import User
from app.models.poster import Poster
from app.models.description import Description
from app.models.trend_search import TrendSearch
from app.models.otp import EmailOTP, OTPStore
from app import state

router = APIRouter(prefix="/api/admin", tags=["Admin"])


@router.get("/stats")
async def get_admin_stats(admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    user_count = db.query(User).count()
    poster_count = db.query(Poster).count()
    desc_count = db.query(Description).count()

    return {
        "total_users": user_count,
        "total_posters": poster_count,
        "total_descriptions": desc_count,
        "server_load": "0.15",
        "device": state.device
    }


@router.get("/users")
async def get_admin_users(admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    users = db.query(User).all()
    user_list = []
    for u in users:
        p_count = db.query(Poster).filter(Poster.user_id == u.id).count()
        d_count = db.query(Description).filter(Description.user_id == u.id).count()
        user_list.append({
            "id": u.id,
            "email": u.email,
            "full_name": u.full_name or "Unknown",
            "is_active": u.is_active,
            "is_admin": u.is_admin,
            "generations": p_count + d_count,
            "joined": u.created_at.strftime("%Y-%m-%d") if u.created_at else "N/A"
        })
    return user_list


@router.get("/activity")
async def get_admin_activity(admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    posters = db.query(Poster).order_by(Poster.created_at.desc()).limit(50).all()
    descs = db.query(Description).order_by(Description.created_at.desc()).limit(50).all()

    activity = []
    for p in posters:
        activity.append({
            "id": p.id,
            "type": "Poster",
            "title": p.headline,
            "time": p.created_at.strftime("%Y-%m-%d %H:%M"),
            "status": "Completed",
            "user_email": p.owner.email if p.owner else "Unknown",
            "user_name": p.owner.full_name if p.owner else "Unknown"
        })
    for d in descs:
        activity.append({
            "id": d.id,
            "type": "Description",
            "title": d.product_name,
            "time": d.created_at.strftime("%Y-%m-%d %H:%M"),
            "status": "Completed",
            "user_email": d.owner.email if d.owner else "Unknown",
            "user_name": d.owner.full_name if d.owner else "Unknown"
        })

    return sorted(activity, key=lambda x: x['time'], reverse=True)[:50]


@router.get("/users/{user_id}/activity")
async def get_admin_user_activity(user_id: int, admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")

    posters = db.query(Poster).filter(Poster.user_id == user_id).order_by(Poster.created_at.desc()).all()
    descs = db.query(Description).filter(Description.user_id == user_id).order_by(Description.created_at.desc()).all()

    activity = []
    for p in posters:
        activity.append({
            "id": p.id,
            "type": "Poster",
            "title": p.headline,
            "time": p.created_at.strftime("%Y-%m-%d %H:%M"),
            "status": "Completed"
        })
    for d in descs:
        activity.append({
            "id": d.id,
            "type": "Description",
            "title": d.product_name,
            "time": d.created_at.strftime("%Y-%m-%d %H:%M"),
            "status": "Completed"
        })

    return sorted(activity, key=lambda x: x['time'], reverse=True)


@router.put("/users/{user_id}/toggle-status")
async def toggle_user_status(user_id: int, admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
    if target_user.id == admin.id:
        raise HTTPException(status_code=400, detail="Cannot toggle your own status")

    target_user.is_active = not target_user.is_active
    db.commit()
    return {"status": "success", "is_active": target_user.is_active}


@router.delete("/users/{user_id}")
async def delete_user(user_id: int, admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
    if target_user.is_admin:
        raise HTTPException(status_code=400, detail="Cannot delete an admin user")

    # Cascade delete child records
    db.query(Poster).filter(Poster.user_id == user_id).delete()
    db.query(Description).filter(Description.user_id == user_id).delete()
    db.query(TrendSearch).filter(TrendSearch.user_id == user_id).delete()
    db.query(EmailOTP).filter(EmailOTP.user_id == str(user_id)).delete()
    db.query(OTPStore).filter(OTPStore.email == target_user.email).delete()

    db.delete(target_user)
    db.commit()
    return {"status": "success", "message": "User deleted"}
