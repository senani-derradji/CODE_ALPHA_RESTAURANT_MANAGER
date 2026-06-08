"""
Background scheduler
────────────────────
Runs a periodic task every 5 minutes to send 12-hour reminder emails
for upcoming reservations.

Usage: started automatically from app lifespan in main.py.
"""
from __future__ import annotations

import asyncio
from app.utils.logger import get_logger
from datetime import datetime, timedelta

from sqlalchemy import select

from app.database import async_session_factory

logger = get_logger(__name__)

_POLL_INTERVAL_SECONDS = 300   # every 5 minutes
_REMINDER_WINDOW_HOURS = 12


async def _send_reminders() -> None:
    """Find reservations ~12 h away and send reminder emails if not already sent."""
    from app import models
    from app.services.notification_service import NotificationService

    now = datetime.utcnow()
    window_start = now + timedelta(hours=_REMINDER_WINDOW_HOURS - 0.5)   # 11.5 h
    window_end   = now + timedelta(hours=_REMINDER_WINDOW_HOURS + 0.5)   # 12.5 h

    async with async_session_factory() as db:
        result = await db.execute(
            select(models.Reservation).where(
                models.Reservation.status != models.ReservationStatus.cancelled,
                models.Reservation.reserved_at >= window_start,
                models.Reservation.reserved_at <= window_end,
                models.Reservation.reminder_sent == False,   # noqa: E712
                models.Reservation.customer_email.isnot(None),
            )
        )
        reservations = result.scalars().all()

        for r in reservations:
            # Fetch table number
            table_result = await db.execute(
                select(models.Table).where(models.Table.id == r.table_id)
            )
            table = table_result.scalars().first()
            table_number = table.number if table else r.table_id

            try:
                await NotificationService.send_reservation_reminder(
                    user_email=r.customer_email,
                    username=r.customer_name,
                    reservation=r,
                    table_number=table_number,
                )
                r.reminder_sent = True
                logger.info("Reminder sent for reservation #%s", r.id)
            except Exception as exc:
                logger.warning("Failed to send reminder for reservation #%s: %s", r.id, exc)

        await db.commit()


async def reminder_loop() -> None:
    """Infinite loop; run as a background asyncio task."""
    logger.info("Reminder scheduler started (poll every %ds).", _POLL_INTERVAL_SECONDS)
    while True:
        try:
            await _send_reminders()
        except Exception as exc:
            logger.error("Reminder loop error: %s", exc)
        await asyncio.sleep(_POLL_INTERVAL_SECONDS)
