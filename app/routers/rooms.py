from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..auth import get_current_user
from ..database import get_db
from ..models import Message, Room, RoomMember, User
from ..schemas import MessageOut, RoomCreate, RoomOut

router = APIRouter(prefix="/rooms", tags=["rooms"])


@router.post("", response_model=RoomOut, status_code=201)
async def create_room(
    body: RoomCreate,
    db: AsyncSession = Depends(get_db),
    me: User = Depends(get_current_user),
):
    room = Room(name=body.name, description=body.description, created_by=me.id)
    db.add(room)
    await db.flush()  # room.id を確定させてから member を追加

    db.add(RoomMember(room_id=room.id, user_id=me.id))
    await db.commit()
    await db.refresh(room)
    return room


@router.get("", response_model=list[RoomOut])
async def list_rooms(db: AsyncSession = Depends(get_db), me: User = Depends(get_current_user)):
    """自分が参加している部屋一覧。"""
    result = await db.execute(
        select(Room)
        .join(RoomMember, RoomMember.room_id == Room.id)
        .where(RoomMember.user_id == me.id)
        .order_by(Room.created_at.desc())
    )
    return result.scalars().all()


@router.post("/{room_id}/join", status_code=204)
async def join_room(
    room_id: int,
    db: AsyncSession = Depends(get_db),
    me: User = Depends(get_current_user),
):
    room = await db.get(Room, room_id)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")

    already = await db.scalar(
        select(RoomMember).where(RoomMember.room_id == room_id, RoomMember.user_id == me.id)
    )
    if not already:
        db.add(RoomMember(room_id=room_id, user_id=me.id))
        await db.commit()


@router.get("/{room_id}/messages", response_model=list[MessageOut])
async def get_messages(
    room_id: int,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    me: User = Depends(get_current_user),
):
    """部屋の直近メッセージを新着順で取得。"""
    member = await db.scalar(
        select(RoomMember).where(RoomMember.room_id == room_id, RoomMember.user_id == me.id)
    )
    if not member:
        raise HTTPException(status_code=403, detail="Not a member of this room")

    result = await db.execute(
        select(Message)
        .options(selectinload(Message.user))  # N+1 を防ぐ eager load
        .where(Message.room_id == room_id)
        .order_by(Message.created_at.desc())
        .limit(limit)
    )
    messages = result.scalars().all()

    return [
        MessageOut(
            id=m.id,
            room_id=m.room_id,
            user_id=m.user_id,
            username=m.user.username,
            display_name=m.user.display_name,
            content=m.content,
            created_at=m.created_at,
        )
        for m in messages
    ]
