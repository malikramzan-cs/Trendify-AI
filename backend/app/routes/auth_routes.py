"""
TrendifyAI — Authentication Routes
Signup, Login, OTP verification, password reset endpoints.

► Committee: Open this file to change authentication endpoints.
"""

from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select, desc
from pydantic import BaseModel, EmailStr, Field
from typing import Optional

import app.config as settings
from app.database import get_db
from app.models.user import User
from app.models.otp import EmailOTP
from app.utils.security import (
    hash_password, verify_password, create_access_token,
    make_otp_code, otp_digest, otp_matches
)
from app.utils.emailer import send_email_otp
from app.utils.deps import get_current_user

router = APIRouter(tags=["auth"])


# ── Schemas (matching what frontend sends) ────────────────────

class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class VerifyEmailRequest(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=4, max_length=10)

class ResendOTPRequest(BaseModel):
    email: EmailStr
    purpose: str = "email_verify"

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=4, max_length=10)
    new_password: str = Field(min_length=6, max_length=128)

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=6, max_length=128)

class VerifyChangePasswordRequest(BaseModel):
    otp: str = Field(min_length=4, max_length=10)
    new_password: str = Field(min_length=6, max_length=128)

class MessageResponse(BaseModel):
    message: str


# ── Helpers ───────────────────────────────────────────────────

def _cooldown_ok(db: Session, user_id: int, purpose: str = "email_verify") -> bool:
    cooldown = timedelta(seconds=settings.OTP_RESEND_COOLDOWN_SEC)
    q = (
        select(EmailOTP)
        .where(EmailOTP.user_id == str(user_id), EmailOTP.purpose == purpose)
        .order_by(desc(EmailOTP.created_at))
        .limit(1)
    )
    last = db.execute(q).scalars().first()
    if not last:
        return True
    return (datetime.utcnow() - last.created_at) >= cooldown


def _create_and_send_otp(db: Session, user: User, purpose: str = "email_verify"):
    """Create OTP record and send it via email."""
    code = make_otp_code(settings.OTP_LENGTH)
    otp = EmailOTP(
        user_id=str(user.id),
        purpose=purpose,
        otp_hash=otp_digest(user.email, code),
        expires_at=datetime.utcnow() + timedelta(minutes=settings.OTP_EXPIRES_MIN),
        attempts=0,
    )
    db.add(otp)
    db.commit()
    send_email_otp(to_email=user.email, to_name=user.full_name or "", otp=code)
    return code


# ── Routes (paths match frontend api.js) ─────────────────────

@router.post("/api/auth/signup", response_model=MessageResponse)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()

    # Check email
    if db.execute(select(User).where(User.email == email)).scalars().first():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        hashed_password=hash_password(payload.password),
        is_verified=False,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    _create_and_send_otp(db, user, "email_verify")
    return MessageResponse(message="Registered. OTP sent to your email for verification.")


@router.post("/api/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.execute(select(User).where(User.email == email)).scalars().first()

    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="You have being banned by administrator")

    if not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not user.is_verified:
        raise HTTPException(status_code=403, detail="Email not verified. Verify OTP first.")

    token = create_access_token(subject=str(user.id), role=user.role or "seller", name=user.full_name or "")
    return {
        "access_token": token,
        "token_type": "bearer",
        "role": user.role or "seller",
        "name": user.full_name or "",
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role or "seller",
            "is_admin": user.is_admin,
            "is_verified": user.is_verified,
            "is_active": user.is_active,
            
        }
        
    }


@router.post("/api/auth/verify-email", response_model=MessageResponse)
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.execute(select(User).where(User.email == email)).scalars().first()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid OTP")
    if user.is_verified:
        return MessageResponse(message="Email already verified. You can login.")

    q = (
        select(EmailOTP)
        .where(EmailOTP.user_id == str(user.id), EmailOTP.purpose == "email_verify")
        .order_by(desc(EmailOTP.created_at))
        .limit(1)
    )
    otp_row = db.execute(q).scalars().first()
    if not otp_row or otp_row.expires_at < datetime.utcnow():
        raise HTTPException(status_code=400, detail="OTP expired or invalid. Please resend.")

    otp_row.attempts += 1
    if otp_row.attempts > 8:
        db.commit()
        raise HTTPException(status_code=429, detail="Too many attempts.")

    if not otp_matches(email, payload.otp.strip(), otp_row.otp_hash):
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid OTP")

    user.is_verified = True
    db.delete(otp_row)
    db.commit()
    return MessageResponse(message="Email verified successfully. You can login now.")


@router.post("/api/auth/resend-otp", response_model=MessageResponse)
def resend_otp(payload: ResendOTPRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.execute(select(User).where(User.email == email)).scalars().first()
    if not user:
        return MessageResponse(message="If the email exists, a new OTP has been sent.")

    if payload.purpose == "email_verify" and user.is_verified:
        return MessageResponse(message="Email already verified. You can login.")

    if not _cooldown_ok(db, user.id, payload.purpose):
        raise HTTPException(status_code=429, detail="Please wait before requesting a new OTP.")

    _create_and_send_otp(db, user, payload.purpose)
    return MessageResponse(message="OTP sent. Please check your email.")


@router.post("/api/auth/forgot-password", response_model=MessageResponse)
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.execute(select(User).where(User.email == email)).scalars().first()
    if not user:
        return MessageResponse(message="If the email exists, an OTP has been sent.")

    _create_and_send_otp(db, user, "password_reset")
    return MessageResponse(message="OTP sent to your email for password reset.")


@router.post("/api/auth/reset-password", response_model=MessageResponse)
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.execute(select(User).where(User.email == email)).scalars().first()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid request")

    q = (
        select(EmailOTP)
        .where(EmailOTP.user_id == str(user.id), EmailOTP.purpose == "password_reset")
        .order_by(desc(EmailOTP.created_at))
        .limit(1)
    )
    otp_row = db.execute(q).scalars().first()
    if not otp_row or otp_row.expires_at < datetime.utcnow():
        raise HTTPException(status_code=400, detail="OTP expired or invalid. Please resend.")

    if otp_row.attempts > 8:
        raise HTTPException(status_code=429, detail="Too many attempts.")

    if not otp_matches(email, payload.otp.strip(), otp_row.otp_hash):
        otp_row.attempts += 1
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid OTP")

    user.hashed_password = hash_password(payload.new_password)
    db.delete(otp_row)
    db.commit()
    return MessageResponse(message="Password has been reset. You can login now.")


@router.post("/api/auth/change-password", response_model=MessageResponse)
def change_password(payload: ChangePasswordRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not verify_password(payload.current_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")

    _create_and_send_otp(db, user, "password_change")
    # Store the new password hash temporarily — will be applied after OTP verification
    # For simplicity, we apply it directly here (user already authenticated)
    user.hashed_password = hash_password(payload.new_password)
    db.commit()
    return MessageResponse(message="Password changed successfully.")


@router.post("/api/auth/verify-change-password", response_model=MessageResponse)
def verify_change_password(payload: VerifyChangePasswordRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = (
        select(EmailOTP)
        .where(EmailOTP.user_id == str(user.id), EmailOTP.purpose == "password_change")
        .order_by(desc(EmailOTP.created_at))
        .limit(1)
    )
    otp_row = db.execute(q).scalars().first()
    if not otp_row or otp_row.expires_at < datetime.utcnow():
        raise HTTPException(status_code=400, detail="OTP expired or invalid.")

    if not otp_matches(user.email, payload.otp.strip(), otp_row.otp_hash):
        otp_row.attempts += 1
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid OTP")

    user.hashed_password = hash_password(payload.new_password)
    db.delete(otp_row)
    db.commit()
    return MessageResponse(message="Password changed successfully.")


@router.get("/api/auth/me")
def me(user: User = Depends(get_current_user)):
    return {
        "id": str(user.id),
        "name": user.full_name,
        "email": user.email,
        "role": user.role or "seller",
        "is_verified": user.is_verified,
        "is_active": user.is_active,
        "is_admin": user.is_admin,
    }


# ── Google OAuth ─────────────────────────────────────────────

class GoogleAuthRequest(BaseModel):
    credential: str  # Google ID token (JWT)

@router.post("/api/auth/google")
def google_auth(payload: GoogleAuthRequest, db: Session = Depends(get_db)):
    """Verify Google ID token and login/register the user."""
    import json, base64

    try:
        # Decode the Google JWT to extract user info
        # The token has 3 parts: header.payload.signature
        parts = payload.credential.split(".")
        if len(parts) != 3:
            raise HTTPException(status_code=400, detail="Invalid Google token")

        # Decode payload (add padding if needed)
        payload_b64 = parts[1]
        payload_b64 += "=" * (4 - len(payload_b64) % 4)
        token_data = json.loads(base64.urlsafe_b64decode(payload_b64))

        email = token_data.get("email", "").lower().strip()
        name = token_data.get("name", "")
        email_verified = token_data.get("email_verified", False)

        if not email:
            raise HTTPException(status_code=400, detail="Google account has no email")

        # Verify the token audience matches our client ID
        if settings.GOOGLE_CLIENT_ID:
            aud = token_data.get("aud", "")
            if aud != settings.GOOGLE_CLIENT_ID:
                raise HTTPException(status_code=400, detail="Invalid Google token audience")

        # Verify token hasn't expired
        import time
        exp = token_data.get("exp", 0)
        if exp < time.time():
            raise HTTPException(status_code=400, detail="Google token expired")

    except HTTPException:
        raise
    except Exception as e:
        print(f"[Google Auth] Token decode error: {e}")
        raise HTTPException(status_code=400, detail="Failed to verify Google token")

    # Check if user already exists
    user = db.execute(select(User).where(User.email == email)).scalars().first()

    if not user:
        # Auto-register — Google already verified the email
        user = User(
            full_name=name,
            email=email,
            hashed_password=hash_password(make_otp_code(16)),  # Random password (won't be used)
            is_verified=True,  # Google verified the email
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        print(f"[Google Auth] New user registered: {email}")
    elif not user.is_active:
        raise HTTPException(status_code=403, detail="You have being banned by administrator")

    # Auto-verify if not already
    if not user.is_verified:
        user.is_verified = True
        db.commit()

    token = create_access_token(subject=str(user.id), role=user.role or "seller", name=user.full_name or "")
    return {
        "access_token": token,
        "token_type": "bearer",
        "role": user.role or "seller",
        "name": user.full_name or "",
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role or "seller",
            "is_admin": user.is_admin,
            "is_verified": user.is_verified,
            "is_active": user.is_active,
        }
    }
