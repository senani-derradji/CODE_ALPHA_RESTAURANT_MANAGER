from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app import models, schemas
from app.security import get_current_user, require_admin
from app.services.reservation_service import ReservationService

router = APIRouter()


@router.post("/", response_model=schemas.ReservationOut, status_code=201)
async def create_reservation(
    payload: schemas.ReservationCreate,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(get_current_user),
):
    return await ReservationService(db).create(payload)


@router.get("/", response_model=list[schemas.ReservationOut])
async def list_reservations(
    status: models.ReservationStatus = None,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(get_current_user),
):
    return await ReservationService(db).list_reservations(status)


@router.get("/{reservation_id}", response_model=schemas.ReservationOut)
async def get_reservation(
    reservation_id: int,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(get_current_user),
):
    return await ReservationService(db).get_reservation(reservation_id)


@router.patch("/{reservation_id}/status", response_model=schemas.ReservationOut)
async def update_reservation_status(
    reservation_id: int,
    payload: schemas.ReservationStatusUpdate,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(get_current_user),
):
    return await ReservationService(db).update_status(reservation_id, payload)


@router.delete("/{reservation_id}", status_code=204)
async def delete_reservation(
    reservation_id: int,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    await ReservationService(db).delete_reservation(reservation_id)
