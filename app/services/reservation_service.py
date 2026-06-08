"""Reservation service with email notifications."""
from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app import models, schemas
from app.utils.logger import get_logger

logger = get_logger(__name__)

RESERVATION_WINDOW_HOURS = 2


class ReservationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _check_availability(
        self,
        table_id: int,
        reserved_at: datetime,
        exclude_id: int | None = None,
    ) -> None:
        window_start = reserved_at - timedelta(hours=RESERVATION_WINDOW_HOURS)
        window_end   = reserved_at + timedelta(hours=RESERVATION_WINDOW_HOURS)
        q = select(models.Reservation).where(
            models.Reservation.table_id == table_id,
            models.Reservation.status != models.ReservationStatus.cancelled,
            models.Reservation.reserved_at >= window_start,
            models.Reservation.reserved_at <= window_end,
        )
        if exclude_id:
            q = q.where(models.Reservation.id != exclude_id)
        result = await self.db.execute(q)
        if result.scalars().first():
            raise HTTPException(
                status_code=409,
                detail="Table is already reserved within a 2-hour window of the requested time",
            )

    async def create(
        self,
        payload: schemas.ReservationCreate,
        current_user: models.User | None = None,
    ) -> models.Reservation:
        table_result = await self.db.execute(
            select(models.Table).where(models.Table.id == payload.table_id)
        )
        table = table_result.scalars().first()
        if not table:
            raise HTTPException(status_code=404, detail="Table not found")
        if table.capacity < payload.party_size:
            raise HTTPException(
                status_code=400,
                detail=f"Table capacity ({table.capacity}) is less than party size",
            )
        if payload.reserved_at < datetime.utcnow():
            raise HTTPException(status_code=400, detail="Reservation time must be in the future")

        await self._check_availability(payload.table_id, payload.reserved_at)

        reservation = models.Reservation(**payload.model_dump())
        self.db.add(reservation)
        await self.db.commit()
        await self.db.refresh(reservation)

        # Send confirmation email
        email = payload.customer_email or (current_user.email if current_user else None)
        if email:
            try:
                from app.services.notification_service import NotificationService
                name = current_user.username if current_user else payload.customer_name
                await NotificationService.send_reservation_confirmation(
                    user_email=email,
                    username=name,
                    reservation=reservation,
                    table_number=table.number,
                )
            except Exception:
                pass  # email failure must not block the reservation

        return reservation

    async def list_reservations(
        self, status: models.ReservationStatus | None = None
    ) -> list[models.Reservation]:
        q = select(models.Reservation).order_by(models.Reservation.reserved_at)
        if status:
            q = q.where(models.Reservation.status == status)
        result = await self.db.execute(q)
        return result.scalars().all()

    async def get_reservation(self, reservation_id: int) -> models.Reservation:
        result = await self.db.execute(
            select(models.Reservation).where(models.Reservation.id == reservation_id)
        )
        r = result.scalars().first()
        if not r:
            raise HTTPException(status_code=404, detail="Reservation not found")
        return r

    async def update_status(
        self, reservation_id: int, payload: schemas.ReservationStatusUpdate
    ) -> models.Reservation:
        r = await self.get_reservation(reservation_id)

        if payload.status == models.ReservationStatus.confirmed:
            table_result = await self.db.execute(
                select(models.Table).where(models.Table.id == r.table_id)
            )
            table = table_result.scalars().first()
            if table and table.status == models.TableStatus.available:
                table.status = models.TableStatus.reserved

        if payload.status == models.ReservationStatus.cancelled:
            table_result = await self.db.execute(
                select(models.Table).where(models.Table.id == r.table_id)
            )
            table = table_result.scalars().first()
            if table and table.status == models.TableStatus.reserved:
                table.status = models.TableStatus.available

        r.status = payload.status
        await self.db.commit()
        await self.db.refresh(r)
        return r

    async def delete_reservation(self, reservation_id: int) -> None:
        r = await self.get_reservation(reservation_id)
        await self.db.delete(r)
        await self.db.commit()
