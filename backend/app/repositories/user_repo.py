"""Database repository for users, guest sessions, and ownership migration."""

from datetime import UTC, datetime
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.study import ChatMessage, Flashcard, StudyNote, StudySource
from app.models.user import User


class UserRepository:
    """Encapsulates all SQLAlchemy queries for guests and registered accounts."""

    async def get_by_user_key(self, db: AsyncSession, user_key: str) -> User | None:
        return (await db.execute(select(User).where(User.user_key == user_key))).scalar_one_or_none()

    async def get_by_username(self, db: AsyncSession, username: str) -> User | None:
        return (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()

    async def create_guest(self, db: AsyncSession, *, user_key: str, ip_hash: str | None) -> User:
        now = datetime.now(UTC)
        user = User(
            user_key=user_key,
            display_label=f"Guest • {user_key[-4:]}",
            is_guest=True,
            ip_hash=ip_hash,
            created_at=now,
            last_seen_at=now,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user

    async def create_registered(self, db: AsyncSession, *, user_key: str, username: str, password_hash: str) -> User:
        now = datetime.now(UTC)
        user = User(
            user_key=user_key,
            display_label=username,
            is_guest=False,
            username=username,
            password_hash=password_hash,
            created_at=now,
            last_seen_at=now,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user

    async def touch_last_seen(self, db: AsyncSession, user: User) -> None:
        user.last_seen_at = datetime.now(UTC)
        await db.commit()

    async def upgrade_guest_in_place(self, db: AsyncSession, user: User, *, username: str, password_hash: str) -> User:
        user.username = username
        user.password_hash = password_hash
        user.display_label = username
        user.is_guest = False
        user.last_seen_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(user)
        return user

    async def get_study_counts(self, db: AsyncSession, user_key: str) -> tuple[int, int]:
        source_count = int(
            (await db.execute(select(func.count(StudySource.id)).where(StudySource.user_key == user_key))).scalar_one()
        )
        due_count = int(
            (
                await db.execute(
                    select(func.count(Flashcard.id)).where(
                        Flashcard.user_key == user_key,
                        Flashcard.next_review_at <= datetime.now(UTC),
                    )
                )
            ).scalar_one()
        )
        return source_count, due_count

    async def transfer_ownership(self, db: AsyncSession, *, from_key: str, to_key: str) -> int:
        if from_key == to_key:
            return 0
        src_res = await db.execute(update(StudySource).where(StudySource.user_key == from_key).values(user_key=to_key))
        await db.execute(update(StudyNote).where(StudyNote.user_key == from_key).values(user_key=to_key))
        await db.execute(update(ChatMessage).where(ChatMessage.user_key == from_key).values(user_key=to_key))
        await db.execute(update(Flashcard).where(Flashcard.user_key == from_key).values(user_key=to_key))
        await db.commit()
        return int(src_res.rowcount or 0)
