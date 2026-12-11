"""Small SQLite-backed account and password recovery API."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import smtplib
import sqlite3
import time
from contextlib import contextmanager
from email.message import EmailMessage
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

router = APIRouter(prefix="/auth", tags=["Accounts"])
DB_PATH = Path(os.getenv("LUMIPEST_AUTH_DB", Path(__file__).resolve().parents[2] / "lumipest_users.sqlite3"))
TOKEN_SECRET = os.getenv("LUMIPEST_AUTH_SECRET", "local-development-secret-change-before-deploy").encode()


class AccountInput(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_.-]+$")
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=128)


class LoginInput(BaseModel):
    username: str
    password: str


class ResetRequest(BaseModel):
    email: str


class ResetInput(BaseModel):
    token: str
    password: str = Field(min_length=8, max_length=128)


@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    try:
        db.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE COLLATE NOCASE, email TEXT UNIQUE COLLATE NOCASE, password_hash TEXT, salt TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS resets (token_hash TEXT PRIMARY KEY, user_id INTEGER, expires INTEGER)")
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def hash_password(password: str, salt: str | None = None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 310_000).hex()
    return salt, digest


def make_token(user_id: int):
    expires = int(time.time()) + 60 * 60 * 24 * 7
    payload = f"{user_id}.{expires}"
    sig = hmac.new(TOKEN_SECRET, payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def current_user(request: Request):
    token = request.headers.get("authorization", "").removeprefix("Bearer ")
    try:
        uid, expires, signature = token.split(".")
        payload = f"{uid}.{expires}"
        expected = hmac.new(TOKEN_SECRET, payload.encode(), hashlib.sha256).hexdigest()
        if int(expires) < time.time() or not hmac.compare_digest(signature, expected):
            raise ValueError()
    except (ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Please sign in to continue.")
    with connect() as db:
        user = db.execute("SELECT id, username, email FROM users WHERE id=?", (uid,)).fetchone()
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in to continue.")
    return dict(user)


def send_reset(email: str, token: str):
    host = os.getenv("SMTP_HOST")
    if not host:
        if os.getenv("APP_ENV", "development").lower() == "production":
            raise RuntimeError("SMTP_HOST must be configured to deliver password reset email in production.")
        print(f"Green Vision AI password reset link for {email}: {os.getenv('FRONTEND_URL', 'http://localhost:5173')}?reset={token}")
        return
    message = EmailMessage()
    message["Subject"] = "Reset your Green Vision AI password"
    message["From"] = os.getenv("SMTP_FROM", "Green Vision AI <noreply@localhost>")
    message["To"] = email
    message.set_content(f"Use this one-time link within 30 minutes to reset your password:\n{os.getenv('FRONTEND_URL', 'http://localhost:5173')}?reset={token}")
    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587"))) as smtp:
        smtp.starttls()
        if os.getenv("SMTP_USER"):
            smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(message)


@router.post("/register")
def register(body: AccountInput):
    salt, digest = hash_password(body.password)
    try:
        with connect() as db:
            db.execute("INSERT INTO users(username,email,password_hash,salt) VALUES(?,?,?,?)", (body.username.strip(), body.email.strip(), digest, salt))
            row = db.execute("SELECT id,username,email FROM users WHERE username=?", (body.username.strip(),)).fetchone()
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="That username or email is already registered.") from exc
    return {"token": make_token(row["id"]), "user": dict(row)}


@router.post("/login")
def login(body: LoginInput):
    with connect() as db:
        user = db.execute("SELECT * FROM users WHERE username=? COLLATE NOCASE", (body.username.strip(),)).fetchone()
    if not user:
        raise HTTPException(status_code=401, detail="Username or password is incorrect.")
    _, digest = hash_password(body.password, user["salt"])
    if not hmac.compare_digest(digest, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Username or password is incorrect.")
    return {"token": make_token(user["id"]), "user": {"id": user["id"], "username": user["username"], "email": user["email"]}}


@router.get("/me")
def me(request: Request):
    return {"user": current_user(request)}


@router.post("/forgot-password")
def forgot_password(body: ResetRequest):
    with connect() as db:
        user = db.execute("SELECT id,email FROM users WHERE email=? COLLATE NOCASE", (body.email.strip(),)).fetchone()
        if user:
            raw = secrets.token_urlsafe(32)
            db.execute("INSERT INTO resets(token_hash,user_id,expires) VALUES(?,?,?)", (hashlib.sha256(raw.encode()).hexdigest(), user["id"], int(time.time()) + 1800))
    if user:
        try:
            send_reset(user["email"], raw)
        except Exception:
            # Keep account enumeration out of the response; operator can inspect mail configuration.
            print("Green Vision AI password reset email could not be delivered; check SMTP configuration.")
    return {"message": "If that email belongs to an account, password reset instructions have been sent."}


@router.post("/reset-password")
def reset_password(body: ResetInput):
    token_hash = hashlib.sha256(body.token.encode()).hexdigest()
    salt, digest = hash_password(body.password)
    with connect() as db:
        reset = db.execute("SELECT user_id FROM resets WHERE token_hash=? AND expires>?", (token_hash, int(time.time()))).fetchone()
        if not reset:
            raise HTTPException(status_code=400, detail="This reset link is invalid or expired.")
        db.execute("UPDATE users SET salt=?,password_hash=? WHERE id=?", (salt, digest, reset["user_id"]))
        db.execute("DELETE FROM resets WHERE user_id=?", (reset["user_id"],))
    return {"message": "Password updated. You can now sign in."}
