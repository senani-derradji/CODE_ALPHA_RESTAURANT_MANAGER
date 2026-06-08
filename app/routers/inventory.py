from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app import models, schemas
from app.security import get_current_user, require_admin
from app.services.inventory_service import InventoryService

router = APIRouter()


@router.get("/", response_model=list[schemas.InventoryItemOut])
async def list_inventory(
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(get_current_user),
):
    return await InventoryService(db).list_items()


@router.get("/low-stock", response_model=list[schemas.InventoryItemOut])
async def low_stock_alerts(
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(get_current_user),
):
    return await InventoryService(db).low_stock()


@router.post("/", response_model=schemas.InventoryItemOut, status_code=201)
async def create_inventory_item(
    payload: schemas.InventoryItemCreate,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    return await InventoryService(db).create_item(payload)


@router.patch("/{item_id}", response_model=schemas.InventoryItemOut)
async def update_inventory_item(
    item_id: int,
    payload: schemas.InventoryItemUpdate,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(get_current_user),
):
    return await InventoryService(db).update_item(item_id, payload)


@router.delete("/{item_id}", status_code=204)
async def delete_inventory_item(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    await InventoryService(db).delete_item(item_id)
