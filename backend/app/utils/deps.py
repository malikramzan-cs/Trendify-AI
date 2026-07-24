from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from sqlalchemy.orm import Session
import app.config as settings
from app.database import get_db
from app.models.user import User

bearer = HTTPBearer(auto_error=False)

def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None or not creds.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

    token = creds.credentials
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
        user_id = payload.get("sub")
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    user = db.get(User, int(user_id))
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user

def require_admin(user: User = Depends(get_current_user)) -> User:
    """Allow admin access via is_admin flag or role field."""
    # Check is_admin boolean first (used by seeded admin)
    if user.is_admin:
        return user
    # Then check role field
    role = getattr(user, "role", None)
    if role and role.lower() in ("admin", "super_admin"):
        return user
    raise HTTPException(status_code=403, detail="Admin only")

def require_super_admin(user: User = Depends(get_current_user)) -> User:
    """Allow only platform super-admin."""
    role = getattr(user, "role", None)
    if role is None:
        if not user.is_admin:
            raise HTTPException(status_code=403, detail="Super-admin only")
        return user # Fallback to admin if role doesn't exist
        
    if (role or "").lower() != "super_admin":
        raise HTTPException(status_code=403, detail="Super-admin only")
    return user
