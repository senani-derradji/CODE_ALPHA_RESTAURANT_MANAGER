"""
OAuth2 Router
─────────────
  GET  /auth/google           → redirect to Google consent screen
  GET  /auth/google/callback  → exchange code, upsert user, redirect to frontend with tokens

  GET  /auth/microsoft           → redirect to Microsoft consent screen
  GET  /auth/microsoft/callback  → exchange code, upsert user, redirect to frontend with tokens
"""
from __future__ import annotations

import urllib.parse

from fastapi import APIRouter, Depends, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.services.oauth_service import GoogleOAuthService, MicrosoftOAuthService
from app.utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter()

# Frontend route that receives the tokens from URL params
OAUTH_CALLBACK_PATH = "/#/oauth-callback"


# ── Google ────────────────────────────────────────────────────────────────────

@router.get(
    "/google",
    summary="Start Google OAuth2 flow",
    description="Redirects the user to Google's OAuth2 consent screen.",
    response_class=RedirectResponse,
    status_code=302,
)
async def google_login():
    url = GoogleOAuthService.authorization_url()
    logger.info("Redirecting to Google OAuth")
    return RedirectResponse(url)


@router.get(
    "/google/callback",
    summary="Google OAuth2 callback",
    description=(
        "Google redirects here after the user consents. "
        "Redirects to the frontend SPA with JWT tokens in query params."
    ),
    response_class=RedirectResponse,
    status_code=302,
)
async def google_callback(
    code: str = Query(..., description="Authorization code from Google"),
    state: str = Query(..., description="CSRF state token"),
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    logger.info("Google OAuth callback received (state=%s)", state)
    token = await GoogleOAuthService.handle_callback(code=code, state=state, db=db)
    params = urllib.parse.urlencode({
        "access_token": token.access_token,
        "refresh_token": token.refresh_token,
    })
    redirect_url = f"{settings.FRONTEND_URL}{OAUTH_CALLBACK_PATH}?{params}"
    return RedirectResponse(redirect_url, status_code=302)


# ── Microsoft ─────────────────────────────────────────────────────────────────

@router.get(
    "/microsoft",
    summary="Start Microsoft OAuth2 flow",
    description="Redirects the user to Microsoft's OAuth2 consent screen.",
    response_class=RedirectResponse,
    status_code=302,
)
async def microsoft_login():
    url = MicrosoftOAuthService.authorization_url()
    logger.info("Redirecting to Microsoft OAuth")
    return RedirectResponse(url)


@router.get(
    "/microsoft/callback",
    summary="Microsoft OAuth2 callback",
    description=(
        "Microsoft redirects here after the user consents. "
        "Redirects to the frontend SPA with JWT tokens in query params."
    ),
    response_class=RedirectResponse,
    status_code=302,
)
async def microsoft_callback(
    code: str = Query(..., description="Authorization code from Microsoft"),
    state: str = Query(..., description="CSRF state token"),
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    logger.info("Microsoft OAuth callback received (state=%s)", state)
    token = await MicrosoftOAuthService.handle_callback(code=code, state=state, db=db)
    params = urllib.parse.urlencode({
        "access_token": token.access_token,
        "refresh_token": token.refresh_token,
    })
    redirect_url = f"{settings.FRONTEND_URL}{OAUTH_CALLBACK_PATH}?{params}"
    return RedirectResponse(redirect_url, status_code=302)
