from __future__ import annotations

import secrets
import urllib.parse
from typing import Optional

import httpx
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app import models, schemas
from app.config import settings
from app.security import create_access_token, create_refresh_token, _hash_token
from app.utils.logger import get_logger

logger = get_logger(__name__)

# ── Constants ─────────────────────────────────────────────────────────────────

GOOGLE_AUTH_URL   = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL  = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO   = "https://www.googleapis.com/oauth2/v3/userinfo"

MS_AUTH_URL   = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
MS_TOKEN_URL  = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
MS_USERINFO   = "https://graph.microsoft.com/v1.0/me"

_pending_states: dict[str, str] = {}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _new_state(provider: str) -> str:
    """Generate and store a CSRF state token."""
    state = secrets.token_urlsafe(32)
    _pending_states[state] = provider
    return state


def _consume_state(state: str, expected_provider: str) -> None:
    """Validate and remove the CSRF state token."""
    provider = _pending_states.pop(state, None)
    if provider != expected_provider:
        logger.warning("OAuth CSRF check failed for state=%s expected=%s got=%s",
                       state, expected_provider, provider)
        raise HTTPException(status_code=400, detail="Invalid OAuth state parameter (CSRF check failed)")


async def _upsert_oauth_user(
    db: AsyncSession,
    *,
    email: str,
    display_name: str,
    provider: str,
) -> models.User:
    """
    Find or create a user from an OAuth profile.
    OAuth users are always verified and active — no email confirmation required.
    """
    if not email:
        raise HTTPException(status_code=400,
                            detail=f"{provider} did not return an email address. "
                                    "Make sure the account has a verified email.")

    result = await db.execute(select(models.User).where(models.User.email == email))
    user: Optional[models.User] = result.scalars().first()

    if user:
        # Existing user — ensure account is active/verified (could have been created via password)
        if not user.is_active:
            logger.warning("OAuth login blocked — account disabled: %s (%s)", email, provider)
            raise HTTPException(status_code=403, detail="Account is disabled")
        if not user.is_verified:
            user.is_verified = True
            await db.commit()
            await db.refresh(user)
        logger.info("OAuth login (existing user): %s via %s", email, provider)
    else:
        # New user — derive a unique username from the display name
        base = display_name.replace(" ", "_").lower() if display_name else email.split("@")[0]
        username = base
        counter = 1
        while True:
            dup = await db.execute(select(models.User).where(models.User.username == username))
            if not dup.scalars().first():
                break
            username = f"{base}{counter}"
            counter += 1

        user = models.User(
            username=username,
            email=email,
            hashed_password="",           # OAuth users have no local password
            role=models.UserRole.user,
            is_active=True,
            is_verified=True,             # provider already verified the email
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        logger.info("OAuth registration (new user): %s (%s) via %s", username, email, provider)

    return user


async def _issue_tokens(db: AsyncSession, user: models.User) -> schemas.Token:
    token_data    = {"sub": user.username, "role": user.role}
    access_token  = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)
    user.refresh_token_hash = _hash_token(refresh_token)
    await db.commit()
    return schemas.Token(access_token=access_token, refresh_token=refresh_token)


# ── Google ────────────────────────────────────────────────────────────────────

class GoogleOAuthService:

    @staticmethod
    def authorization_url() -> str:
        """Return the Google OAuth2 consent URL."""
        state = _new_state("google")
        params = {
            "client_id":     settings.GOOGLE_CLIENT_ID,
            "redirect_uri":  settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope":         "openid email profile",
            "state":         state,
            "access_type":   "online",
            "prompt":        "select_account",
        }
        url = GOOGLE_AUTH_URL + "?" + urllib.parse.urlencode(params)
        logger.debug("Google OAuth redirect generated (state=%s)", state)
        return url

    @staticmethod
    async def handle_callback(
        code: str,
        state: str,
        db: AsyncSession,
    ) -> schemas.Token:
        _consume_state(state, "google")

        # Exchange code for tokens
        async with httpx.AsyncClient(timeout=10) as client:
            try:
                token_resp = await client.post(GOOGLE_TOKEN_URL, data={
                    "code":          code,
                    "client_id":     settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "redirect_uri":  settings.GOOGLE_REDIRECT_URI,
                    "grant_type":    "authorization_code",
                })
                token_resp.raise_for_status()
            except httpx.HTTPStatusError as exc:
                logger.error("Google token exchange failed: %s — %s", exc.response.status_code, exc.response.text)
                raise HTTPException(status_code=502, detail="Google token exchange failed")
            except httpx.RequestError as exc:
                logger.error("Google token exchange request error: %s", exc)
                raise HTTPException(status_code=502, detail="Could not reach Google OAuth servers")

            access_token = token_resp.json().get("access_token")
            if not access_token:
                logger.error("Google token response missing access_token: %s", token_resp.text)
                raise HTTPException(status_code=502, detail="Google did not return an access token")

            # Fetch user profile
            try:
                profile_resp = await client.get(
                    GOOGLE_USERINFO,
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                profile_resp.raise_for_status()
            except httpx.HTTPStatusError as exc:
                logger.error("Google userinfo fetch failed: %s", exc.response.status_code)
                raise HTTPException(status_code=502, detail="Failed to fetch Google user profile")
            except httpx.RequestError as exc:
                logger.error("Google userinfo request error: %s", exc)
                raise HTTPException(status_code=502, detail="Could not reach Google user info endpoint")

        profile = profile_resp.json()
        email   = profile.get("email")
        name    = profile.get("name", "")

        if not profile.get("email_verified", False):
            logger.warning("Google OAuth: email not verified for %s", email)
            raise HTTPException(status_code=400, detail="Google account email is not verified")

        user = await _upsert_oauth_user(db, email=email, display_name=name, provider="google")
        return await _issue_tokens(db, user)


# ── Microsoft ─────────────────────────────────────────────────────────────────

class MicrosoftOAuthService:

    @staticmethod
    def authorization_url() -> str:
        """Return the Microsoft OAuth2 consent URL."""
        state = _new_state("microsoft")
        params = {
            "client_id":     settings.MICROSOFT_CLIENT_ID,
            "redirect_uri":  settings.MICROSOFT_REDIRECT_URI,
            "response_type": "code",
            "scope":         "openid email profile User.Read",
            "state":         state,
            "response_mode": "query",
        }
        url = MS_AUTH_URL + "?" + urllib.parse.urlencode(params)
        logger.debug("Microsoft OAuth redirect generated (state=%s)", state)
        return url

    @staticmethod
    async def handle_callback(
        code: str,
        state: str,
        db: AsyncSession,
    ) -> schemas.Token:
        _consume_state(state, "microsoft")

        async with httpx.AsyncClient(timeout=10) as client:
            try:
                token_resp = await client.post(MS_TOKEN_URL, data={
                    "code":          code,
                    "client_id":     settings.MICROSOFT_CLIENT_ID,
                    "client_secret": settings.MICROSOFT_CLIENT_SECRET,
                    "redirect_uri":  settings.MICROSOFT_REDIRECT_URI,
                    "grant_type":    "authorization_code",
                    "scope":         "openid email profile User.Read",
                })
                token_resp.raise_for_status()
            except httpx.HTTPStatusError as exc:
                logger.error("Microsoft token exchange failed: %s — %s", exc.response.status_code, exc.response.text)
                raise HTTPException(status_code=502, detail="Microsoft token exchange failed")
            except httpx.RequestError as exc:
                logger.error("Microsoft token exchange request error: %s", exc)
                raise HTTPException(status_code=502, detail="Could not reach Microsoft OAuth servers")

            ms_tokens = token_resp.json()
            ms_access = ms_tokens.get("access_token")
            if not ms_access:
                logger.error("Microsoft token response missing access_token: %s", token_resp.text)
                raise HTTPException(status_code=502, detail="Microsoft did not return an access token")

            # Fetch user profile from MS Graph
            try:
                profile_resp = await client.get(
                    MS_USERINFO,
                    headers={"Authorization": f"Bearer {ms_access}"},
                )
                profile_resp.raise_for_status()
            except httpx.HTTPStatusError as exc:
                logger.error("Microsoft Graph profile fetch failed: %s", exc.response.status_code)
                raise HTTPException(status_code=502, detail="Failed to fetch Microsoft user profile")
            except httpx.RequestError as exc:
                logger.error("Microsoft Graph request error: %s", exc)
                raise HTTPException(status_code=502, detail="Could not reach Microsoft Graph API")

        profile = profile_resp.json()
        # MS Graph returns "mail" or "userPrincipalName" for the email
        email = profile.get("mail") or profile.get("userPrincipalName", "")
        # Filter out on-premise UPN suffixes like user@domain.onmicrosoft.com when mail is present
        name  = profile.get("displayName", "")

        if not email or "@" not in email:
            logger.error("Microsoft profile has no usable email: %s", profile)
            raise HTTPException(status_code=400,
                                detail="Microsoft account did not provide an email address")

        user = await _upsert_oauth_user(db, email=email, display_name=name, provider="microsoft")
        return await _issue_tokens(db, user)
