from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app import models, schemas
from app.security import get_current_user, require_admin, require_staff
from app.services.menu_service import MenuService

router = APIRouter()


# ── Categories ────────────────────────────────────────────────────────────────

@router.get("/categories", response_model=list[schemas.CategoryOut])
async def list_categories(db: AsyncSession = Depends(get_db)):
    return await MenuService(db).list_categories()


@router.post("/categories", response_model=schemas.CategoryOut, status_code=201)
async def create_category(
    payload: schemas.CategoryCreate,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    return await MenuService(db).create_category(payload)


@router.delete("/categories/{category_id}", status_code=204)
async def delete_category(
    category_id: int,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    await MenuService(db).delete_category(category_id)


# ── Menu Items ────────────────────────────────────────────────────────────────

@router.get("/", response_model=list[schemas.MenuItemOut])
async def list_menu(available_only: bool = False, db: AsyncSession = Depends(get_db)):
    """Public endpoint. Pass ?available_only=true to filter unavailable items."""
    return await MenuService(db).list_items(available_only)


@router.get("/{item_id}", response_model=schemas.MenuItemOut)
async def get_menu_item(item_id: int, db: AsyncSession = Depends(get_db)):
    return await MenuService(db).get_item(item_id)


@router.post("/", response_model=schemas.MenuItemOut, status_code=201)
async def create_menu_item(
    payload: schemas.MenuItemCreate,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_staff),
):
    return await MenuService(db).create_item(payload)


@router.patch("/{item_id}", response_model=schemas.MenuItemOut)
async def update_menu_item(
    item_id: int,
    payload: schemas.MenuItemUpdate,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_staff),
):
    return await MenuService(db).update_item(item_id, payload)


@router.delete("/{item_id}", status_code=204)
async def delete_menu_item(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    await MenuService(db).delete_item(item_id)
