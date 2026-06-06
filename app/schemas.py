"""
Pydantic スキーマ — API のリクエスト/レスポンス型定義。
ORM モデルとは分離して管理し、公開したくないフィールド（password_hash など）を隠す。
"""
from datetime import datetime

from pydantic import BaseModel, Field


# ── Auth ──────────────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=6)


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ── User ──────────────────────────────────────────────────────────────────────

class UserOut(BaseModel):
    id: int
    username: str
    display_name: str
    created_at: datetime
    last_seen_at: datetime | None = None

    model_config = {"from_attributes": True}


# ── Room ──────────────────────────────────────────────────────────────────────

class RoomCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None


class RoomOut(BaseModel):
    id: int
    name: str
    description: str | None
    created_by: int
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Message ───────────────────────────────────────────────────────────────────

class MessageOut(BaseModel):
    id: int
    room_id: int
    user_id: int
    username: str        # JOIN して取得
    display_name: str    # JOIN して取得
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ── WebSocket イベント ─────────────────────────────────────────────────────────

class WsEvent(BaseModel):
    """WebSocket で送受信する JSON の共通形式。"""
    type: str           # "message" | "join" | "leave" | "online_users"
    payload: dict
