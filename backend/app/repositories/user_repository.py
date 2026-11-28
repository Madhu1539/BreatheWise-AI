"""User repository."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


class UserRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_email(self, email: str) -> User | None:
        r = await self.db.execute(select(User).where(User.email == email.lower()))
        return r.scalar_one_or_none()

    async def get_by_id(self, user_id: UUID) -> User | None:
        r = await self.db.execute(select(User).where(User.id == user_id))
        return r.scalar_one_or_none()

    async def create(
        self,
        email: str,
        name: str | None,
        password_hash: str | None,
        auth_provider: str = "email",
        preferred_language: str = "en",
    ) -> User:
        user = User(
            email=email.lower(),
            name=name,
            password_hash=password_hash,
            auth_provider=auth_provider,
            preferred_language=preferred_language,
        )
        self.db.add(user)
        await self.db.flush()
        return user

    async def delete_cascade(self, user_id: UUID) -> bool:
        r = await self.db.execute(delete(User).where(User.id == user_id))
        return r.rowcount > 0
