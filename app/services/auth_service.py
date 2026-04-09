from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.instrumentation import time_function
from app.core.security import create_access_token, get_password_hash, verify_password
from app.db.models.user import User
from app.schemas.auth import RegisterRequest


@time_function("auth.get_user_by_email")
async def get_user_by_email(session: AsyncSession, email: str) -> User | None:
    stmt: Select[tuple[User]] = select(User).where(User.email == email)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


@time_function("auth.register_user")
async def register_user(session: AsyncSession, payload: RegisterRequest) -> User:
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=get_password_hash(payload.password),
        is_active=True,
        is_superuser=False,
    )
    session.add(user)
    await session.flush()
    await session.refresh(user)
    return user


@time_function("auth.authenticate_user")
async def authenticate_user(session: AsyncSession, email: str, password: str) -> User | None:
    user = await get_user_by_email(session, email)
    if user is None:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    if not user.is_active:
        return None
    return user


@time_function("auth.issue_access_token")
def issue_access_token(user: User) -> str:
    return create_access_token(subject=str(user.id))
