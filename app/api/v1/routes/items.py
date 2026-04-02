from fastapi import APIRouter, status
from sqlalchemy import select

from app.api.deps import CurrentUserDep, PostgresSessionDep
from app.db.models.item import Item
from app.schemas.item import ItemCreate, ItemResponse

router = APIRouter(prefix="/items", tags=["items"])


@router.get("/", response_model=list[ItemResponse])
async def list_items(session: PostgresSessionDep, _: CurrentUserDep) -> list[ItemResponse]:
    result = await session.execute(select(Item).limit(200))
    items = result.scalars().all()
    return [ItemResponse.model_validate(item) for item in items]


@router.post("/", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
async def create_item(
    payload: ItemCreate,
    session: PostgresSessionDep,
    current_user: CurrentUserDep,
) -> ItemResponse:
    item = Item(
        owner_id=current_user.id,
        name=payload.name,
        description=payload.description,
    )
    session.add(item)
    await session.flush()
    await session.refresh(item)
    return ItemResponse.model_validate(item)
