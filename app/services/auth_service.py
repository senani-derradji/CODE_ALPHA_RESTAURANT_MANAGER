"""
Auth service
────────────
Handles registration (with email verification), login, token refresh,
password change, password reset, and soft-deactivation.
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app import models, schemas
from app.config import settings
from app.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    _decode_refresh_token,
    _hash_token,
)


def _make_token() -> str:
    return secrets.token_urlsafe(32)


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Registration ──────────────────────────────────────────────────────────

    async def register(self, payload: schemas.UserCreate) -> models.User:
        existing = await self.db.execute(
            select(models.User).where(models.User.username == payload.username)
        )
        if existing.scalars().first():
            raise HTTPException(status_code=400, detail="Username already taken")

        existing_email = await self.db.execute(
            select(models.User).where(models.User.email == payload.email)
        )
        if existing_email.scalars().first():
            raise HTTPException(status_code=400, detail="Email already registered")

        token = _make_token()
        expires = datetime.utcnow() + timedelta(hours=settings.EMAIL_VERIFY_EXPIRE_HOURS)

        user = models.User(
            username=payload.username,
            email=payload.email,
            hashed_password=hash_password(payload.password),
            role="user",
            is_verified=False,
            email_verify_token=token,
            email_verify_expires_at=expires,
        )
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)

        # Send verification email (fire-and-forget; don't fail registration)
        try:
            from app.services.notification_service import NotificationService
            await NotificationService.send_verification_email(
                user_email=user.email,
                username=user.username,
                token=token,
            )
        except Exception:
            pass  # email failure must not block registration

        return user

    # ── Email verification ────────────────────────────────────────────────────

    async def verify_email(self, token: str) -> models.User:
        result = await self.db.execute(
            select(models.User).where(models.User.email_verify_token == token)
        )
        user = result.scalars().first()

        if not user:
            raise HTTPException(status_code=400, detail="Invalid verification token")
        if user.is_verified:
            raise HTTPException(status_code=400, detail="Email already verified")
        if user.email_verify_expires_at and datetime.utcnow() > user.email_verify_expires_at:
            raise HTTPException(status_code=400, detail="Verification token has expired")

        user.is_verified = True
        user.email_verify_token = None
        user.email_verify_expires_at = None
        await self.db.commit()
        await self.db.refresh(user)
        return user

    # ── Login ─────────────────────────────────────────────────────────────────

    async def login(self, username: str, password: str) -> schemas.Token:
        result = await self.db.execute(
            select(models.User).where(models.User.username == username)
        )
        user = result.scalars().first()

        if not user or not verify_password(password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
            )
        if not user.is_active:
            raise HTTPException(status_code=403, detail="Account is disabled")

        token_data = {"sub": user.username, "role": user.role}
        access_token  = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)

        user.refresh_token_hash = _hash_token(refresh_token)
        await self.db.commit()

        return schemas.Token(access_token=access_token, refresh_token=refresh_token)

    # ── Refresh ───────────────────────────────────────────────────────────────

    async def refresh(self, refresh_token: str) -> schemas.AccessToken:
        payload = _decode_refresh_token(refresh_token)
        username: str = payload.get("sub")
        if not username:
            raise HTTPException(status_code=401, detail="Invalid refresh token")

        result = await self.db.execute(
            select(models.User).where(models.User.username == username)
        )
        user = result.scalars().first()

        if not user or not user.is_active:
            raise HTTPException(status_code=401, detail="User not found or deactivated")

        if user.refresh_token_hash != _hash_token(refresh_token):
            raise HTTPException(status_code=401, detail="Refresh token has been revoked")

        access_token = create_access_token({"sub": user.username, "role": user.role})
        return schemas.AccessToken(access_token=access_token)

    # ── Logout ────────────────────────────────────────────────────────────────

    async def logout(self, user: models.User) -> None:
        user.refresh_token_hash = None
        await self.db.commit()

    # ── Change password ───────────────────────────────────────────────────────

    async def change_password(self, user: models.User, payload: schemas.PasswordChange) -> None:
        if not verify_password(payload.current_password, user.hashed_password):
            raise HTTPException(status_code=400, detail="Current password is incorrect")
        user.hashed_password = hash_password(payload.new_password)
        user.refresh_token_hash = None
        await self.db.commit()

    # ── Password reset (request) ──────────────────────────────────────────────

    async def request_password_reset(self, email: str) -> None:
        """Always returns success to avoid user enumeration."""
        result = await self.db.execute(
            select(models.User).where(models.User.email == email)
        )
        user = result.scalars().first()
        if not user or not user.is_active:
            return  # silent – don't reveal whether email exists

        token = _make_token()
        expires = datetime.utcnow() + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES)

        user.password_reset_token = token
        user.password_reset_expires_at = expires
        await self.db.commit()

        try:
            from app.services.notification_service import NotificationService
            await NotificationService.send_password_reset_email(
                user_email=user.email,
                username=user.username,
                token=token,
            )
        except Exception:
            pass

    # ── Password reset (confirm) ──────────────────────────────────────────────

    async def reset_password(self, payload: schemas.PasswordResetConfirm) -> None:
        result = await self.db.execute(
            select(models.User).where(models.User.password_reset_token == payload.token)
        )
        user = result.scalars().first()

        if not user:
            raise HTTPException(status_code=400, detail="Invalid or expired reset token")
        if user.password_reset_expires_at and datetime.utcnow() > user.password_reset_expires_at:
            raise HTTPException(status_code=400, detail="Reset token has expired")

        user.hashed_password = hash_password(payload.new_password)
        user.password_reset_token = None
        user.password_reset_expires_at = None
        user.refresh_token_hash = None   # invalidate all sessions
        await self.db.commit()

    # ── Admin helpers ─────────────────────────────────────────────────────────

    async def list_users(self) -> list[models.User]:
        result = await self.db.execute(select(models.User))
        return result.scalars().all()

    async def deactivate_user(self, user_id: int) -> models.User:
        result = await self.db.execute(
            select(models.User).where(models.User.id == user_id)
        )
        user = result.scalars().first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        user.is_active = False
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def activate_user(self, user_id: int) -> models.User:
        result = await self.db.execute(
            select(models.User).where(models.User.id == user_id)
        )
        user = result.scalars().first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        user.is_active = True
        await self.db.commit()
        await self.db.refresh(user)
        return user
