
from __future__ import annotations

from app.utils.logger import get_logger
logger = get_logger(__name__)

"""Inventory service."""

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app import models, schemas
from app.config import settings


class InventoryService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_items(self) -> list[models.InventoryItem]:
        result = await self.db.execute(select(models.InventoryItem))
        return result.scalars().all()

    async def low_stock(self) -> list[models.InventoryItem]:
        result = await self.db.execute(
            select(models.InventoryItem).where(
                models.InventoryItem.quantity <= settings.LOW_STOCK_THRESHOLD
            )
        )
        return result.scalars().all()

    async def get_item(self, item_id: int) -> models.InventoryItem:
        result = await self.db.execute(
            select(models.InventoryItem).where(models.InventoryItem.id == item_id)
        )
        item = result.scalars().first()
        if not item:
            raise HTTPException(status_code=404, detail="Inventory item not found")
        return item

    async def create_item(self, payload: schemas.InventoryItemCreate) -> models.InventoryItem:
        existing = await self.db.execute(
            select(models.InventoryItem).where(models.InventoryItem.name == payload.name)
        )
        if existing.scalars().first():
            raise HTTPException(status_code=400, detail="Item already exists in inventory")
        item = models.InventoryItem(**payload.model_dump())
        self.db.add(item)
        await self.db.commit()
        await self.db.refresh(item)
        return item

    async def update_item(self, item_id: int, payload: schemas.InventoryItemUpdate) -> models.InventoryItem:
        item = await self.get_item(item_id)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(item, field, value)
        await self.db.commit()
        await self.db.refresh(item)
        return item

    async def delete_item(self, item_id: int) -> None:
        item = await self.get_item(item_id)
        await self.db.delete(item)
        await self.db.commit()
