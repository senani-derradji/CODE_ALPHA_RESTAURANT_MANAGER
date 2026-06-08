from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app import models, schemas
from app.security import get_current_user, require_admin
from app.services.order_service import OrderService

router = APIRouter()


@router.post("/", response_model=schemas.OrderOut, status_code=201)
async def place_order(
    payload: schemas.OrderCreate,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(get_current_user),
):
    return await OrderService(db).place_order(payload)


@router.get("/", response_model=list[schemas.OrderOut])
async def list_orders(
    status: models.OrderStatus = None,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(get_current_user),
):
    return await OrderService(db).list_orders(status)


@router.get("/{order_id}", response_model=schemas.OrderOut)
async def get_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(get_current_user),
):
    return await OrderService(db).get_order(order_id)


@router.patch("/{order_id}/status", response_model=schemas.OrderOut)
async def update_order_status(
    order_id: int,
    payload: schemas.OrderStatusUpdate,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(get_current_user),
):
    return await OrderService(db).update_status(order_id, payload)


@router.delete("/{order_id}", status_code=204)
async def delete_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    await OrderService(db).delete_order(order_id)
