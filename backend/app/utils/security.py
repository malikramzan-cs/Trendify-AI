import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
import bcrypt
from jose import jwt
from app.config import JWT_SECRET, JWT_EXPIRES_MIN

def hash_password(pw: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pw.encode("utf-8"), salt).decode("utf-8")

def verify_password(pw: str, hashed: str) -> bool:
    return bcrypt.checkpw(pw.encode("utf-8"), hashed.encode("utf-8"))

def create_access_token(subject: str, role: str, name: str) -> str:
    now = datetime.utcnow()
    exp = now + timedelta(minutes=JWT_EXPIRES_MIN)
    payload = {"sub": subject, "role": role, "name": name, "iat": int(now.timestamp()), "exp": int(exp.timestamp())}
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")

def make_otp_code(length: int = 6) -> str:
    digits = "0123456789"
    return "".join(secrets.choice(digits) for _ in range(length))

def otp_digest(email: str, code: str) -> str:
    msg = f"{email.lower()}:{code}".encode("utf-8")
    key = JWT_SECRET.encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()

def otp_matches(email: str, code: str, stored_digest: str) -> bool:
    return hmac.compare_digest(otp_digest(email, code), stored_digest)
