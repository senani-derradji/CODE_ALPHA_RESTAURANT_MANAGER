from __future__ import annotations

import asyncio
from datetime import datetime
from typing import TYPE_CHECKING

from app.config import settings
from app.services.email_service import EmailService
from app.services.pdf_service import ReservationPDFService
from app.utils.logger import get_logger

logger = get_logger(__name__)

if TYPE_CHECKING:
    from app import models


# ── helpers ───────────────────────────────────────────────────────────────────

def _base_html(title: str, body_html: str) -> str:
    """Wrap content in a minimal branded HTML shell."""
    return f"""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>{title}</title>
  <style>
    body {{ font-family: Arial, sans-serif; background: #f4f4f4; margin: 0; padding: 0; }}
    .wrapper {{ max-width: 600px; margin: 40px auto; background: #fff;
                border-radius: 8px; overflow: hidden;
                box-shadow: 0 2px 8px rgba(0,0,0,.1); }}
    .header  {{ background: #1a1a2e; color: #fff; padding: 24px 32px; }}
    .header h1 {{ margin: 0; font-size: 22px; }}
    .body    {{ padding: 32px; color: #333; line-height: 1.6; }}
    .btn     {{ display: inline-block; margin: 20px 0; padding: 12px 28px;
                background: #e94560; color: #fff; text-decoration: none;
                border-radius: 5px; font-weight: bold; }}
    .footer  {{ background: #f9f9f9; text-align: center; padding: 16px;
                font-size: 12px; color: #888; }}
    table.details {{ width: 100%; border-collapse: collapse; margin-top: 16px; }}
    table.details td {{ padding: 8px 12px; border-bottom: 1px solid #eee; }}
    table.details td:first-child {{ font-weight: bold; width: 40%; }}
  </style>
</head>
<body>
  <div class="wrapper">
    <div class="header"><h1>🍽️ Restaurant Management</h1></div>
    <div class="body">{body_html}</div>
    <div class="footer">© {datetime.utcnow().year} Restaurant Management System</div>
  </div>
</body>
</html>
"""


class NotificationService:

    # ── Email verification ────────────────────────────────────────────────────

    @staticmethod
    async def send_verification_email(user_email: str, username: str, token: str) -> None:
        logger.info("Sending verification email to %s", user_email)
        verify_url = f"{settings.FRONTEND_URL}/auth/verify-email?token={token}"

        plain = (
            f"Hello {username},\n\n"
            f"Please verify your email by visiting:\n{verify_url}\n\n"
            f"This link expires in {settings.EMAIL_VERIFY_EXPIRE_HOURS} hours.\n\n"
            "If you did not register, please ignore this email."
        )
        html = _base_html(
            "Verify your email",
            f"""
            <h2>Welcome, {username}! 🎉</h2>
            <p>Thank you for registering. Please click the button below to verify
               your email address and activate your account.</p>
            <a class="btn" href="{verify_url}">Verify Email</a>
            <p style="color:#888;font-size:13px;">
              This link will expire in <strong>{settings.EMAIL_VERIFY_EXPIRE_HOURS} hours</strong>.
              If you did not create an account, you can safely ignore this email.
            </p>
            """,
        )
        await EmailService.send_email(
            recipient=user_email,
            subject="Verify your email – Restaurant Management",
            body=plain,
            html_body=html,
        )

    # ── Password reset ────────────────────────────────────────────────────────

    @staticmethod
    async def send_password_reset_email(user_email: str, username: str, token: str) -> None:
        logger.info("Sending password reset email to %s", user_email)
        reset_url = f"{settings.FRONTEND_URL}/auth/reset-password?token={token}"

        plain = (
            f"Hello {username},\n\n"
            f"A password reset was requested for your account.\n"
            f"Visit the link below to set a new password:\n{reset_url}\n\n"
            f"This link expires in {settings.PASSWORD_RESET_EXPIRE_MINUTES} minutes.\n\n"
            "If you did not request a reset, please ignore this email."
        )
        html = _base_html(
            "Reset your password",
            f"""
            <h2>Password Reset Request</h2>
            <p>Hello <strong>{username}</strong>,</p>
            <p>We received a request to reset your password. Click the button below
               to choose a new one.</p>
            <a class="btn" href="{reset_url}">Reset Password</a>
            <p style="color:#888;font-size:13px;">
              This link will expire in
              <strong>{settings.PASSWORD_RESET_EXPIRE_MINUTES} minutes</strong>.
              If you did not request this, please ignore this email — your password
              will not be changed.
            </p>
            """,
        )
        await EmailService.send_email(
            recipient=user_email,
            subject="Password reset – Restaurant Management",
            body=plain,
            html_body=html,
        )

    # ── Reservation confirmation ──────────────────────────────────────────────

    @staticmethod
    async def send_reservation_confirmation(
        user_email: str,
        username: str,
        reservation: "models.Reservation",
        table_number: int,
    ) -> None:
        logger.info("Sending reservation confirmation to %s for reservation #%s", user_email, reservation.id)
        r = reservation
        date_str = r.reserved_at.strftime("%A, %B %d %Y at %H:%M")

        plain = (
            f"Hello {username},\n\n"
            f"Your reservation has been confirmed!\n\n"
            f"  Table   : #{table_number}\n"
            f"  Date    : {date_str}\n"
            f"  Party   : {r.party_size} guest(s)\n"
            f"  Notes   : {r.notes or '—'}\n\n"
            "A PDF copy of your booking is attached.\n\n"
            "See you soon!"
        )
        html = _base_html(
            "Reservation Confirmed",
            f"""
            <h2>Your reservation is confirmed ✅</h2>
            <p>Hello <strong>{username}</strong>, we look forward to seeing you!</p>
            <table class="details">
              <tr><td>Reservation ID</td><td>#{r.id}</td></tr>
              <tr><td>Table</td><td>#{table_number}</td></tr>
              <tr><td>Date &amp; Time</td><td>{date_str}</td></tr>
              <tr><td>Party Size</td><td>{r.party_size} guest(s)</td></tr>
              <tr><td>Notes</td><td>{r.notes or "—"}</td></tr>
            </table>
            <p style="margin-top:20px;">A PDF copy of this booking is attached to this email.</p>
            """,
        )

        pdf_bytes = ReservationPDFService.generate(reservation, table_number, username)

        await EmailService.send_email_with_attachment(
            recipient=user_email,
            subject=f"Reservation Confirmed – Table #{table_number}",
            body=plain,
            html_body=html,
            attachment_bytes=pdf_bytes,
            attachment_filename=f"reservation_{r.id}.pdf",
            attachment_mime="application/pdf",
        )

    # ── Reservation reminder ──────────────────────────────────────────────────

    @staticmethod
    async def send_reservation_reminder(
        user_email: str,
        username: str,
        reservation: "models.Reservation",
        table_number: int,
    ) -> None:
        logger.info("Sending reservation reminder to %s for reservation #%s", user_email, reservation.id)
        r = reservation
        date_str = r.reserved_at.strftime("%A, %B %d %Y at %H:%M")

        plain = (
            f"Hello {username},\n\n"
            f"This is a friendly reminder: your reservation is in 12 hours!\n\n"
            f"  Table   : #{table_number}\n"
            f"  Date    : {date_str}\n"
            f"  Party   : {r.party_size} guest(s)\n\n"
            "See you soon!"
        )
        html = _base_html(
            "Reservation Reminder",
            f"""
            <h2>⏰ Reminder: Your reservation is in 12 hours!</h2>
            <p>Hello <strong>{username}</strong>,</p>
            <p>Just a friendly heads-up about your upcoming reservation:</p>
            <table class="details">
              <tr><td>Table</td><td>#{table_number}</td></tr>
              <tr><td>Date &amp; Time</td><td>{date_str}</td></tr>
              <tr><td>Party Size</td><td>{r.party_size} guest(s)</td></tr>
            </table>
            <p style="margin-top:20px;">We look forward to seeing you! 🍽️</p>
            """,
        )
        await EmailService.send_email(
            recipient=user_email,
            subject=f"Reminder: Your reservation tomorrow – Table #{table_number}",
            body=plain,
            html_body=html,
        )
