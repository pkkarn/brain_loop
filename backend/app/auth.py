"""Plain JWT auth: register, login, and a FastAPI dependency to resolve the current user."""
import hashlib
import os
import secrets
import time

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .db import get_conn

JWT_SECRET = os.environ.get("JWT_SECRET", "dev-secret")
JWT_ALGO = "HS256"
TOKEN_TTL_SECONDS = 60 * 60 * 24 * 7  # 1 week

bearer = HTTPBearer()


def _hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()


def register_user(email: str, password: str) -> int:
    salt = secrets.token_hex(16)
    stored = f"{salt}${_hash_password(password, salt)}"
    with get_conn() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users (email, password_hash) VALUES (?, ?)", (email, stored)
            )
            return cur.lastrowid
        except Exception:
            raise HTTPException(status_code=409, detail="Email already registered")


def authenticate(email: str, password: str) -> int:
    with get_conn() as conn:
        row = conn.execute("SELECT id, password_hash FROM users WHERE email = ?", (email,)).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    salt, digest = row["password_hash"].split("$")
    if _hash_password(password, salt) != digest:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return row["id"]


def create_token(user_id: int) -> str:
    payload = {"sub": str(user_id), "exp": int(time.time()) + TOKEN_TTL_SECONDS}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)


def get_current_user(creds: HTTPAuthorizationCredentials = Depends(bearer)) -> int:
    try:
        payload = jwt.decode(creds.credentials, JWT_SECRET, algorithms=[JWT_ALGO])
        return int(payload["sub"])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
