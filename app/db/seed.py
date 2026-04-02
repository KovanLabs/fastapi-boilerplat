import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_password_hash
from app.db.models.item import Item
from app.db.models.user import User

logger = logging.getLogger(__name__)


async def seed_dummy_data(session: AsyncSession) -> None:
    existing_user = await session.execute(select(User).where(User.email == "admin@example.com"))
    user = existing_user.scalar_one_or_none()
    if user is None:
        user = User(
            email="admin@example.com",
            full_name="System Admin",
            hashed_password=get_password_hash("Admin@12345"),
            is_active=True,
            is_superuser=True,
        )
        session.add(user)
        await session.flush()

    existing_item = await session.execute(select(Item).where(Item.owner_id == user.id))
    item = existing_item.scalar_one_or_none()
    if item is None:
        session.add(
            Item(
                owner_id=user.id,
                name="Demo Inventory Item",
                description="Seeded item for first-run validation.",
            )
        )

    await session.commit()
    logger.info("Seeded dummy data")
