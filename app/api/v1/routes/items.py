from pathlib import Path

from fastapi import APIRouter, status
import pyarrow as pa
from sqlalchemy import select

from app.api.deps import CurrentUserDep, PostgresSessionDep
from app.core.config import get_settings
from app.core.instrumentation import time_function
from app.core.parquet_cache import ParquetCacheConfig, get_table, set_table
from app.db.models.item import Item
from app.schemas.item import ItemCreate, ItemResponse

router = APIRouter(prefix="/items", tags=["items"])
settings = get_settings()


@router.get("/", response_model=list[ItemResponse])
@time_function("items.list_items")
async def list_items(session: PostgresSessionDep, _: CurrentUserDep) -> list[ItemResponse]:
    cfg = ParquetCacheConfig(
        enabled=settings.parquet_cache_enabled,
        cache_dir=Path(settings.parquet_cache_dir),
        ttl_seconds=settings.parquet_cache_ttl_seconds,
    )
    cache_key = {"limit": 200}

    cached = get_table(cfg, namespace="items.list", key_payload=cache_key)
    if cached is not None:
        rows = cached.to_pylist()
        return [ItemResponse.model_validate(row) for row in rows]

    result = await session.execute(select(Item).limit(200))
    items = result.scalars().all()
    response_items = [ItemResponse.model_validate(item) for item in items]

    try:
        table = pa.Table.from_pylist([item.model_dump() for item in response_items])
        set_table(cfg, namespace="items.list", key_payload=cache_key, table=table)
    except Exception:
        pass

    return response_items


@router.post("/", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
@time_function("items.create_item")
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
