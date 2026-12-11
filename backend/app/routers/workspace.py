"""Per-account scan history and feedback endpoints."""
from __future__ import annotations

import base64
import io
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Literal
from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from PIL import Image, ImageOps

from app.routers.auth import DB_PATH, current_user
from app.config import MAX_UPLOAD_BYTES

router = APIRouter(tags=["Workspace"])


@contextmanager
def workspace_connection():
    connection = sqlite3.connect(DB_PATH)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_workspace_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with workspace_connection() as db:
        db.execute("CREATE TABLE IF NOT EXISTS scan_history (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, created_at TEXT NOT NULL, filename TEXT NOT NULL, image_thumb TEXT NOT NULL, result_json TEXT NOT NULL)")
        db.execute("CREATE INDEX IF NOT EXISTS scan_history_user_date ON scan_history(user_id, created_at)")
        db.execute("CREATE TABLE IF NOT EXISTS feedback (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, created_at TEXT NOT NULL, category TEXT NOT NULL, subject TEXT NOT NULL, message TEXT NOT NULL)")


class HistoryCreate(BaseModel):
    filename: str = Field(max_length=255)
    image_base64: str
    result: dict[str, Any]


class FeedbackCreate(BaseModel):
    category: Literal["bug", "feedback", "question"]
    subject: str = Field(min_length=3, max_length=120)
    message: str = Field(min_length=10, max_length=4000)


@router.post("/history")
def save_history(body: HistoryCreate, user: dict = Depends(current_user)):
    try:
        if len(body.image_base64) > MAX_UPLOAD_BYTES * 4 // 3 + 8:
            raise ValueError("Image is too large.")
        raw = base64.b64decode(body.image_base64, validate=True)
        with Image.open(io.BytesIO(raw)) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
            image.thumbnail((640, 480), Image.Resampling.LANCZOS)
            buff = io.BytesIO()
            image.save(buff, format="JPEG", quality=78, optimize=True)
            thumb = base64.b64encode(buff.getvalue()).decode("ascii")
    except Exception as exc:
        raise HTTPException(status_code=400, detail="History image is invalid.") from exc

    # Keep the inspectable result metadata; the large annotated image stays in
    # the immediate inference response and is not duplicated in the database.
    stored = {key: value for key, value in body.result.items() if key != "annotated_image"}
    created_at = datetime.now(timezone.utc).isoformat()
    init_workspace_db()
    with workspace_connection() as db:
        cursor = db.execute("INSERT INTO scan_history(user_id,created_at,filename,image_thumb,result_json) VALUES(?,?,?,?,?)", (user["id"], created_at, body.filename[:255], thumb, json.dumps(stored)))
        record_id = cursor.lastrowid
    return {"id": record_id, "created_at": created_at}


@router.get("/history")
def list_history(
    period: Literal["day", "week", "month"] = "week",
    tz_offset: int = Query(default=0, ge=-840, le=840),
    user: dict = Depends(current_user),
):
    init_workspace_db()
    local_tz = timezone(timedelta(minutes=-tz_offset))
    now = datetime.now(local_tz)
    if period == "day":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == "week":
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        start = today - timedelta(days=today.weekday())
    else:
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    cutoff = start.astimezone(timezone.utc).isoformat()
    with workspace_connection() as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("SELECT id,created_at,filename,image_thumb,result_json FROM scan_history WHERE user_id=? AND created_at>=? ORDER BY created_at DESC", (user["id"], cutoff)).fetchall()
    return {"period": period, "scans": [{"id": row["id"], "created_at": row["created_at"], "filename": row["filename"], "image_thumb": row["image_thumb"], "result": json.loads(row["result_json"])} for row in rows]}


@router.delete("/history/{record_id}")
def delete_history(record_id: int, user: dict = Depends(current_user)):
    init_workspace_db()
    with workspace_connection() as db:
        cursor = db.execute("DELETE FROM scan_history WHERE id=? AND user_id=?", (record_id, user["id"]))
    if not cursor.rowcount:
        raise HTTPException(status_code=404, detail="History item not found.")
    return {"deleted": True}


@router.post("/feedback")
def submit_feedback(body: FeedbackCreate, user: dict = Depends(current_user)):
    init_workspace_db()
    with workspace_connection() as db:
        db.execute("INSERT INTO feedback(user_id,created_at,category,subject,message) VALUES(?,?,?,?,?)", (user["id"], datetime.now(timezone.utc).isoformat(), body.category, body.subject.strip(), body.message.strip()))
    return {"message": "Thank you. Your message has been saved for the Green Vision AI project team."}
