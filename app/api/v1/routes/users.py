from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import CurrentUserDep, PostgresSessionDep
from app.db.models.user import User
from app.schemas.user import UserResponse

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserResponse)
async def read_current_user(current_user: CurrentUserDep) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.get("/", response_model=list[UserResponse])
async def list_users(
    session: PostgresSessionDep,
    _: CurrentUserDep,
) -> list[UserResponse]:
    result = await session.execute(select(User).limit(100))
    users = result.scalars().all()
    return [UserResponse.model_validate(user) for user in users]
