
from __future__ import annotations

from app.utils.logger import get_logger
logger = get_logger(__name__)

"""Report service."""

from datetime import datetime, date, timedelta
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app import models
from app.config import settings


class ReportService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def daily_sales(self, day: Optional[date] = None) -> dict:
        target = datetime.combine(day or date.today(), datetime.min.time())
        next_day = target + timedelta(days=1)

        result = await self.db.execute(
            select(models.Order).where(
                models.Order.created_at >= target,
                models.Order.created_at < next_day,
                models.Order.status != models.OrderStatus.cancelled,
            )
        )
        orders = result.scalars().all()
        total_revenue = sum(o.total for o in orders)

        return {
            "date": str(target.date()),
            "total_orders": len(orders),
            "total_revenue": round(total_revenue, 2),
            "average_order_value": round(total_revenue / len(orders), 2) if orders else 0,
        }

    async def top_items(self, limit: int = 5) -> list[dict]:
        result = await self.db.execute(
            select(
                models.MenuItem.id,
                models.MenuItem.name,
                func.sum(models.OrderItem.quantity).label("total_sold"),
                func.sum(models.OrderItem.quantity * models.OrderItem.unit_price).label("total_revenue"),
            )
            .join(models.OrderItem, models.MenuItem.id == models.OrderItem.menu_item_id)
            .join(models.Order, models.Order.id == models.OrderItem.order_id)
            .where(models.Order.status != models.OrderStatus.cancelled)
            .group_by(models.MenuItem.id)
            .order_by(func.sum(models.OrderItem.quantity).desc())
            .limit(limit)
        )
        rows = result.all()
        return [
            {
                "id": r.id,
                "name": r.name,
                "total_sold": int(r.total_sold),
                "total_revenue": round(float(r.total_revenue), 2),
            }
            for r in rows
        ]

    async def stock_alerts(self) -> dict:
        result = await self.db.execute(
            select(models.InventoryItem).where(
                models.InventoryItem.quantity <= settings.LOW_STOCK_THRESHOLD
            )
        )
        items = result.scalars().all()
        return {
            "threshold": settings.LOW_STOCK_THRESHOLD,
            "low_stock_count": len(items),
            "items": [
                {"id": i.id, "name": i.name, "quantity": i.quantity, "unit": i.unit}
                for i in items
            ],
        }

    async def overview(self) -> dict:
        total_tables = (await self.db.execute(
            select(func.count()).select_from(models.Table)
        )).scalar()

        occupied_tables = (await self.db.execute(
            select(func.count()).select_from(models.Table).where(
                models.Table.status == models.TableStatus.occupied
            )
        )).scalar()

        active_orders = (await self.db.execute(
            select(func.count()).select_from(models.Order).where(
                models.Order.status.in_([
                    models.OrderStatus.pending,
                    models.OrderStatus.confirmed,
                    models.OrderStatus.preparing,
                ])
            )
        )).scalar()

        total_revenue = (await self.db.execute(
            select(func.sum(models.Order.total)).where(
                models.Order.status == models.OrderStatus.served
            )
        )).scalar() or 0

        low_stock = (await self.db.execute(
            select(func.count()).select_from(models.InventoryItem).where(
                models.InventoryItem.quantity <= settings.LOW_STOCK_THRESHOLD
            )
        )).scalar()

        return {
            "tables": {
                "total": total_tables,
                "occupied": occupied_tables,
                "available": total_tables - occupied_tables,
            },
            "active_orders": active_orders,
            "total_revenue_all_time": round(float(total_revenue), 2),
            "low_stock_items": low_stock,
        }
