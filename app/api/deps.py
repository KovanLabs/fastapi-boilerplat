from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth_provider import resolve_auth_context
from app.core.config import get_settings
from app.db.models.user import User
from app.db.session import get_postgres_session

settings = get_settings()

PostgresSessionDep = Annotated[AsyncSession, Depends(get_postgres_session)]


@dataclass
class AuthContext:
    provider: str
    subject: str
    user: User


async def get_auth_context(request: Request, session: PostgresSessionDep) -> AuthContext:
    resolved = await resolve_auth_context(request)

    result = await session.execute(select(User).where(User.id == resolved.user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=(
                "Authenticated principal is not mapped to an active app user. "
                f"Configure AUTH_FALLBACK_USER_ID (current={settings.auth_fallback_user_id}) correctly."
            ),
        )
    return AuthContext(provider=resolved.provider, subject=resolved.subject, user=user)


async def get_current_user(auth_context: Annotated[AuthContext, Depends(get_auth_context)]) -> User:
    return auth_context.user


CurrentUserDep = Annotated[User, Depends(get_current_user)]
AuthContextDep = Annotated[AuthContext, Depends(get_auth_context)]
