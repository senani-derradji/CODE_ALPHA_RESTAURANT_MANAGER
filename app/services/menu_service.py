"""Menu & category service."""
from __future__ import annotations

from app.utils.logger import get_logger
logger = get_logger(__name__)

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app import models, schemas


class MenuService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Categories ────────────────────────────────────────────────────────────

    async def list_categories(self) -> list[models.Category]:
        result = await self.db.execute(select(models.Category))
        return result.scalars().all()

    async def create_category(self, payload: schemas.CategoryCreate) -> models.Category:
        existing = await self.db.execute(
            select(models.Category).where(models.Category.name == payload.name)
        )
        if existing.scalars().first():
            raise HTTPException(status_code=400, detail="Category already exists")
        cat = models.Category(name=payload.name)
        self.db.add(cat)
        await self.db.commit()
        await self.db.refresh(cat)
        return cat

    async def delete_category(self, category_id: int) -> None:
        result = await self.db.execute(
            select(models.Category).where(models.Category.id == category_id)
        )
        cat = result.scalars().first()
        if not cat:
            raise HTTPException(status_code=404, detail="Category not found")
        await self.db.delete(cat)
        await self.db.commit()

    # ── Menu Items ────────────────────────────────────────────────────────────

    async def list_items(self, available_only: bool = False) -> list[models.MenuItem]:
        q = select(models.MenuItem)
        if available_only:
            q = q.where(models.MenuItem.is_available == True)
        result = await self.db.execute(q)
        return result.scalars().all()

    async def get_item(self, item_id: int) -> models.MenuItem:
        result = await self.db.execute(
            select(models.MenuItem).where(models.MenuItem.id == item_id)
        )
        item = result.scalars().first()
        if not item:
            raise HTTPException(status_code=404, detail="Menu item not found")
        return item

    async def create_item(self, payload: schemas.MenuItemCreate) -> models.MenuItem:
        item = models.MenuItem(**payload.model_dump())
        self.db.add(item)
        await self.db.commit()
        await self.db.refresh(item)
        return item

    async def update_item(self, item_id: int, payload: schemas.MenuItemUpdate) -> models.MenuItem:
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
