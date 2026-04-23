from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.models.user import User


async def get_or_create_telegram_user(
    db: AsyncSession,
    telegram_id: int,
    username: str | None = None,
) -> User:
    result = await db.execute(
        select(User).where(User.telegram_id == telegram_id)
    )
    user = result.scalar_one_or_none()

    if not user:
        user = User(
            telegram_id=telegram_id,
            telegram_username=username,
        )
        db.add(user)
        await db.flush()

    return user


async def get_or_create_viber_user(
    db: AsyncSession,
    viber_id: str,
    viber_name: str | None = None,
) -> User:
    result = await db.execute(
        select(User).where(User.viber_id == viber_id)
    )
    user = result.scalar_one_or_none()

    if not user:
        user = User(
            viber_id=viber_id,
            viber_name=viber_name,
        )
        db.add(user)
        await db.flush()

    return user


async def set_user_phone(
    db: AsyncSession,
    user: User,
    phone: str,
) -> User:
    user.phone = phone
    db.add(user)
    await db.flush()
    return user


async def get_user_by_phone(
    db: AsyncSession,
    phone: str,
) -> User | None:
    result = await db.execute(
        select(User).where(User.phone == phone)
    )
    return result.scalar_one_or_none()


async def get_user_by_id(
    db: AsyncSession,
    user_id: int,
) -> User | None:
    result = await db.execute(
        select(User).where(User.id == user_id)
    )
    return result.scalar_one_or_none()