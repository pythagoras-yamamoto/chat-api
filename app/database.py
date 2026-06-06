"""
非同期DBセッション管理。
SQLAlchemy 2.x の async エンジンを使い、
FastAPI の依存性注入（Depends）でリクエストごとにセッションを払い出す。
"""
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

# aiosqlite ドライバ経由で SQLite に非同期接続
DATABASE_URL = "sqlite+aiosqlite:///./chat.db"

engine = create_async_engine(
    DATABASE_URL,
    # SQLite はデフォルトでスレッドをまたぐ接続を禁止するが、
    # async では単一スレッド内で多重化するため check_same_thread 不要
    connect_args={"check_same_thread": False},
    echo=False,
)

# セッションファクトリ — expire_on_commit=False にしないと
# commit 後にオブジェクトの属性アクセスで再クエリが走る
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI の Depends で使うセッションジェネレータ。"""
    async with AsyncSessionLocal() as session:
        yield session
