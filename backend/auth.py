"""Signup, login and session tokens (JWT). Passwords are hashed with PBKDF2 (standard library)."""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from db import User, get_db

SECRET = os.getenv("JWT_SECRET", "dev-only-change-me")
ALGO = "HS256"
TOKEN_DAYS = 7
# Example: ALLOWED_EMAIL_DOMAINS=yourcollege.edu.in,student.yourcollege.edu.in
# Leave empty to allow any email (useful while testing).
ALLOWED_DOMAINS = [d.strip().lower() for d in os.getenv("ALLOWED_EMAIL_DOMAINS", "saiuniversity.edu.in").split(",") if d.strip()]

router = APIRouter(prefix="/api/auth", tags=["auth"])


class SignupIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=200)
    password: str = Field(min_length=6, max_length=128)


class LoginIn(BaseModel):
    email: str
    password: str


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()
    return hmac.compare_digest(check, digest)


def make_token(user: User) -> str:
    payload = {"sub": str(user.id),
               "exp": datetime.now(timezone.utc) + timedelta(days=TOKEN_DAYS)}
    return jwt.encode(payload, SECRET, algorithm=ALGO)


def email_allowed(email: str) -> bool:
    domain = email.split("@")[-1]
    return any(domain == d or domain.endswith("." + d) for d in ALLOWED_DOMAINS)


def public_user(user: User) -> dict:
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role}


def current_user(authorization: str | None = Header(None), db: Session = Depends(get_db)) -> User:
    """Required login. Use as a FastAPI dependency."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Please log in")
    try:
        payload = jwt.decode(authorization[7:], SECRET, algorithms=[ALGO])
    except jwt.PyJWTError:
        raise HTTPException(401, "Session expired. Please log in again.")
    user = db.get(User, int(payload["sub"]))
    if not user:
        raise HTTPException(401, "Account not found. Please sign up again.")
    return user


def optional_user(authorization: str | None = Header(None), db: Session = Depends(get_db)) -> User | None:
    """Guests are allowed. Returns None when there is no valid login."""
    if not authorization:
        return None
    try:
        return current_user(authorization, db)
    except HTTPException:
        return None


@router.post("/signup")
def signup(body: SignupIn, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    if "@" not in email:
        raise HTTPException(400, "Please enter a valid email address")
    if not email_allowed(email):
        raise HTTPException(400, f"Please use your college email ({', '.join(ALLOWED_DOMAINS)})")
    if db.query(User).filter_by(email=email).first():
        raise HTTPException(409, "An account with this email already exists. Please log in.")
    user = User(name=body.name.strip(), email=email, password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"token": make_token(user), "user": public_user(user)}


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(email=body.email.strip().lower()).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return {"token": make_token(user), "user": public_user(user)}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return public_user(user)
