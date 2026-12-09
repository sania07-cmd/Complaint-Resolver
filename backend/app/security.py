"""JWT login and role checks (F1). The customer identity used everywhere comes from here."""
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db, one

bearer = HTTPBearer(auto_error=False)


def check_password(plain: str, hashed: str | None) -> bool:
    """Check a plaintext login password against its stored bcrypt hash."""
    return bool(hashed) and bcrypt.checkpw(plain.encode(), hashed.encode())


def make_token(user: dict) -> str:
    """Create a signed JWT carrying the user's identity and role until expiry."""
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_minutes)
    return jwt.encode({"sub": user["user_id"], "role": user["role"], "exp": exp}, settings.jwt_secret, algorithm="HS256")


def current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> dict:
    """Validate the bearer token and reload its account from the database."""
    if cred is None:
        raise HTTPException(401, "Not logged in")
    try:
        claims = jwt.decode(cred.credentials, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired token")
    user = one(db, "SELECT user_id, role, first_name, last_name, email FROM users WHERE user_id=:u", u=claims["sub"])
    if not user:
        raise HTTPException(401, "Unknown user")
    return user


def require_role(*roles: str):
    """Build a FastAPI dependency that rejects authenticated users outside ``roles``."""
    def dep(user: dict = Depends(current_user)) -> dict:
        """Return the authenticated user only when their role is permitted."""
        if user["role"] not in roles:
            raise HTTPException(403, "Not allowed for your role")
        return user
    return dep
