"""
WebSocket 接続管理。

設計のポイント:
- 1 つの部屋に複数の接続（同一ユーザーが複数タブで開いている場合も考慮）
- ブロードキャスト: 部屋内の全員に送信
- オンラインユーザー: 接続中 user_id の集合を管理
"""
import asyncio
import json

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        # room_id -> list of (websocket, user_id)
        self._rooms: dict[int, list[tuple[WebSocket, int]]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, room_id: int, ws: WebSocket, user_id: int) -> None:
        await ws.accept()
        async with self._lock:
            self._rooms.setdefault(room_id, []).append((ws, user_id))

    async def disconnect(self, room_id: int, ws: WebSocket) -> None:
        async with self._lock:
            conns = self._rooms.get(room_id, [])
            self._rooms[room_id] = [(w, uid) for w, uid in conns if w is not ws]

    async def broadcast(self, room_id: int, event: dict) -> None:
        """room_id に接続している全 WebSocket へ JSON を送信。"""
        text = json.dumps(event, ensure_ascii=False, default=str)
        dead: list[WebSocket] = []

        async with self._lock:
            conns = list(self._rooms.get(room_id, []))

        for ws, _ in conns:
            try:
                await ws.send_text(text)
            except Exception:
                dead.append(ws)

        # 切断済みのコネクションを後片付け
        for ws in dead:
            await self.disconnect(room_id, ws)

    def online_users(self, room_id: int) -> list[int]:
        """部屋にいるオンラインユーザー ID 一覧（重複なし）。"""
        conns = self._rooms.get(room_id, [])
        return list({uid for _, uid in conns})


manager = ConnectionManager()
