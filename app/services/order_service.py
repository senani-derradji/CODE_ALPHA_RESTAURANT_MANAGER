
from __future__ import annotations

from app.utils.logger import get_logger
logger = get_logger(__name__)

"""Order service."""

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app import models, schemas


class OrderService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _get_order(self, order_id: int) -> models.Order:
        result = await self.db.execute(
            select(models.Order).where(models.Order.id == order_id)
        )
        order = result.scalars().first()
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        return order

    async def place_order(self, payload: schemas.OrderCreate) -> models.Order:
        # 1. Validate table
        result = await self.db.execute(
            select(models.Table).where(models.Table.id == payload.table_id)
        )
        table = result.scalars().first()
        if not table:
            raise HTTPException(status_code=404, detail="Table not found")
        if table.status == models.TableStatus.reserved:
            raise HTTPException(status_code=400, detail="Table is reserved; cannot place order")

        # 2. Validate menu items and compute total
        total = 0.0
        order_items: list[models.OrderItem] = []
        for item_req in payload.items:
            mi_result = await self.db.execute(
                select(models.MenuItem).where(models.MenuItem.id == item_req.menu_item_id)
            )
            menu_item = mi_result.scalars().first()
            if not menu_item:
                raise HTTPException(status_code=404, detail=f"Menu item {item_req.menu_item_id} not found")
            if not menu_item.is_available:
                raise HTTPException(status_code=400, detail=f"'{menu_item.name}' is not available")
            total += menu_item.price * item_req.quantity
            order_items.append(
                models.OrderItem(
                    menu_item_id=menu_item.id,
                    quantity=item_req.quantity,
                    unit_price=menu_item.price,
                )
            )

        # 3. Persist order
        order = models.Order(
            table_id=payload.table_id,
            total=round(total, 2),
            notes=payload.notes,
            items=order_items,
        )
        self.db.add(order)

        # 4. Mark table occupied
        table.status = models.TableStatus.occupied

        await self.db.commit()
        await self.db.refresh(order)
        return order

    async def list_orders(self, status: models.OrderStatus | None = None) -> list[models.Order]:
        q = select(models.Order).order_by(models.Order.created_at.desc())
        if status:
            q = q.where(models.Order.status == status)
        result = await self.db.execute(q)
        return result.scalars().all()

    async def get_order(self, order_id: int) -> models.Order:
        return await self._get_order(order_id)

    async def update_status(self, order_id: int, payload: schemas.OrderStatusUpdate) -> models.Order:
        order = await self._get_order(order_id)
        order.status = payload.status

        # Free the table when order finishes
        if payload.status in (models.OrderStatus.served, models.OrderStatus.cancelled):
            active_result = await self.db.execute(
                select(models.Order).where(
                    models.Order.table_id == order.table_id,
                    models.Order.id != order.id,
                    models.Order.status.not_in([models.OrderStatus.served, models.OrderStatus.cancelled]),
                )
            )
            if not active_result.scalars().first():
                table_result = await self.db.execute(
                    select(models.Table).where(models.Table.id == order.table_id)
                )
                table = table_result.scalars().first()
                if table:
                    table.status = models.TableStatus.available

        await self.db.commit()
        await self.db.refresh(order)
        return order

    async def delete_order(self, order_id: int) -> None:
        order = await self._get_order(order_id)
        await self.db.delete(order)
        await self.db.commit()
