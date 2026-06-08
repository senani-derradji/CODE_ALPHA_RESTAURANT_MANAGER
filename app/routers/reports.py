from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app import models
from app.security import require_admin
from app.services.report_service import ReportService

router = APIRouter()


@router.get("/daily-sales")
async def daily_sales(
    day: Optional[date] = Query(default=None, description="Date YYYY-MM-DD. Defaults to today."),
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    return await ReportService(db).daily_sales(day)


@router.get("/top-items")
async def top_menu_items(
    limit: int = Query(default=5, ge=1, le=20),
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    return await ReportService(db).top_items(limit)


@router.get("/stock-alerts")
async def stock_alerts(
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    return await ReportService(db).stock_alerts()


@router.get("/overview")
async def overview(
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    return await ReportService(db).overview()
