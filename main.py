from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import Base, engine
from app.routers import auth, rooms, ws


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 起動時: テーブルを自動作成（開発用。本番では Alembic を使う）
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    # 終了時: 接続プールを解放
    await engine.dispose()


app = FastAPI(
    title="Chat API",
    description="WebSocket チャット — 非同期処理 & DB設計の学習用",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(rooms.router)
app.include_router(ws.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
