
from __future__ import annotations

from app.utils.logger import get_logger
logger = get_logger(__name__)

"""Table service."""

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app import models, schemas


class TableService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_tables(self, status: models.TableStatus | None = None) -> list[models.Table]:
        q = select(models.Table)
        if status:
            q = q.where(models.Table.status == status)
        result = await self.db.execute(q)
        return result.scalars().all()

    async def get_table(self, table_id: int) -> models.Table:
        result = await self.db.execute(
            select(models.Table).where(models.Table.id == table_id)
        )
        table = result.scalars().first()
        if not table:
            raise HTTPException(status_code=404, detail="Table not found")
        return table

    async def create_table(self, payload: schemas.TableCreate) -> models.Table:
        existing = await self.db.execute(
            select(models.Table).where(models.Table.number == payload.number)
        )
        if existing.scalars().first():
            raise HTTPException(status_code=400, detail="Table number already exists")
        table = models.Table(**payload.model_dump())
        self.db.add(table)
        await self.db.commit()
        await self.db.refresh(table)
        return table

    async def update_table(self, table_id: int, payload: schemas.TableUpdate) -> models.Table:
        table = await self.get_table(table_id)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(table, field, value)
        await self.db.commit()
        await self.db.refresh(table)
        return table

    async def delete_table(self, table_id: int) -> None:
        table = await self.get_table(table_id)
        await self.db.delete(table)
        await self.db.commit()
