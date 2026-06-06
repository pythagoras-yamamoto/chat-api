"""
WebSocket エンドポイント。

接続フロー:
  1. クライアントが ws://host/ws/{room_id}?token=<JWT> で接続
  2. サーバーがトークン検証 → 部屋メンバーか確認
  3. 接続成功 → 部屋全員に「参加」通知 + オンラインユーザー一覧を配信
  4. メッセージ受信 → DB 保存 → 部屋全員にブロードキャスト
  5. 切断時 → 部屋全員に「退出」通知
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import ALGORITHM, SECRET_KEY
from ..connection_manager import manager
from ..database import AsyncSessionLocal, get_db
from ..models import Message, Room, RoomMember, User

router = APIRouter(tags=["websocket"])


async def _get_user_from_token(token: str) -> User | None:
    """WebSocket は HTTP ヘッダーが使えないためクエリパラメータでトークンを受け取る。"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (JWTError, KeyError, ValueError):
        return None

    async with AsyncSessionLocal() as db:
        return await db.get(User, user_id)


@router.websocket("/ws/{room_id}")
async def websocket_endpoint(
    room_id: int,
    ws: WebSocket,
    token: str = Query(...),
):
    # ── 認証 & 認可 ──────────────────────────────────────────────────────────
    user = await _get_user_from_token(token)
    if not user:
        await ws.close(code=4001, reason="Unauthorized")
        return

    async with AsyncSessionLocal() as db:
        member = await db.scalar(
            select(RoomMember).where(RoomMember.room_id == room_id, RoomMember.user_id == user.id)
        )
        if not member:
            await ws.close(code=4003, reason="Not a member of this room")
            return

    # ── 接続確立 ──────────────────────────────────────────────────────────────
    await manager.connect(room_id, ws, user.id)

    # 入室通知を全員にブロードキャスト
    await manager.broadcast(room_id, {
        "type": "join",
        "payload": {
            "user_id": user.id,
            "username": user.username,
            "display_name": user.display_name,
            "online_users": manager.online_users(room_id),
        },
    })

    try:
        # ── メッセージ受信ループ ───────────────────────────────────────────────
        while True:
            text = await ws.receive_text()
            content = text.strip()
            if not content:
                continue

            # DB に永続化
            async with AsyncSessionLocal() as db:
                msg = Message(room_id=room_id, user_id=user.id, content=content)
                db.add(msg)
                await db.commit()
                await db.refresh(msg)

            # 全員にブロードキャスト
            await manager.broadcast(room_id, {
                "type": "message",
                "payload": {
                    "id": msg.id,
                    "room_id": room_id,
                    "user_id": user.id,
                    "username": user.username,
                    "display_name": user.display_name,
                    "content": content,
                    "created_at": msg.created_at.isoformat(),
                },
            })

    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(room_id, ws)
        # 退出通知
        await manager.broadcast(room_id, {
            "type": "leave",
            "payload": {
                "user_id": user.id,
                "username": user.username,
                "online_users": manager.online_users(room_id),
            },
        })
