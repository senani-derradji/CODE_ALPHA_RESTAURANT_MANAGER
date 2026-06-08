from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app import models, schemas
from app.security import get_current_user, require_admin
from app.services.auth_service import AuthService

router = APIRouter()


# ── Register ──────────────────────────────────────────────────────────────────

@router.post("/register", response_model=schemas.UserOut, status_code=201)
async def register(payload: schemas.UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user. Sends a verification email."""
    return await AuthService(db).register(payload)


# ── Email verification ────────────────────────────────────────────────────────

@router.get("/verify-email", response_model=schemas.MessageResponse)
async def verify_email(
    token: str = Query(..., description="Verification token from email"),
    db: AsyncSession = Depends(get_db),
):


    await AuthService(db).verify_email(token)
    return {"message": "Email verified successfully. You can now log in."}


# ── Login ─────────────────────────────────────────────────────────────────────

@router.post("/login", response_model=schemas.Token)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    return await AuthService(db).login(form_data.username, form_data.password)


@router.post("/login/oauth", response_model=schemas.Token)
async def login_oauth(
    form: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """OAuth2 password-flow endpoint; required by the OpenAPI 'Authorize' button."""
    return await AuthService(db).login(form.username, form.password)


# ── Refresh / Logout ──────────────────────────────────────────────────────────

@router.post("/refresh", response_model=schemas.AccessToken)
async def refresh_token(payload: schemas.RefreshRequest, db: AsyncSession = Depends(get_db)):
    return await AuthService(db).refresh(payload.refresh_token)


@router.post("/logout", status_code=204)
async def logout(
    current_user: models.User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await AuthService(db).logout(current_user)


# ── Current user ──────────────────────────────────────────────────────────────

@router.get("/me", response_model=schemas.UserOut)
async def me(current_user: models.User = Depends(get_current_user)):
    return current_user


@router.post("/me/password", status_code=204)
async def change_password(
    payload: schemas.PasswordChange,
    current_user: models.User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await AuthService(db).change_password(current_user, payload)


# ── Password reset ────────────────────────────────────────────────────────────

@router.post("/password-reset/request", response_model=schemas.MessageResponse)
async def request_password_reset(
    payload: schemas.PasswordResetRequest,
    db: AsyncSession = Depends(get_db),
):
    """Request a password-reset email. Always returns 200 to prevent user enumeration."""
    await AuthService(db).request_password_reset(payload.email)
    return {"message": "If that email is registered, a reset link has been sent."}


@router.get("/password-reset", response_class=HTMLResponse)
async def password_reset_page(
    token: str = Query(..., description="Reset token from email"),
):
    """
    Render an HTML page where the user can enter their new password.
    The form POSTs to /auth/password-reset/confirm.
    """
    html = f"""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>Reset Password – Restaurant Management</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: Arial, sans-serif; background: #f4f4f4;
            display: flex; align-items: center; justify-content: center;
            min-height: 100vh; }}
    .card {{ background: #fff; border-radius: 10px; padding: 40px 36px;
             box-shadow: 0 4px 16px rgba(0,0,0,.1); width: 100%; max-width: 420px; }}
    .card h1 {{ font-size: 22px; color: #1a1a2e; margin-bottom: 8px; }}
    .card p  {{ color: #666; font-size: 14px; margin-bottom: 24px; }}
    label    {{ display: block; font-size: 13px; font-weight: bold;
                color: #333; margin-bottom: 6px; }}
    input    {{ width: 100%; padding: 10px 14px; border: 1px solid #ddd;
                border-radius: 6px; font-size: 15px; margin-bottom: 18px;
                outline: none; }}
    input:focus {{ border-color: #e94560; }}
    button   {{ width: 100%; padding: 12px; background: #e94560; color: #fff;
                border: none; border-radius: 6px; font-size: 16px;
                font-weight: bold; cursor: pointer; }}
    button:hover {{ background: #c73652; }}
    #msg     {{ margin-top: 16px; font-size: 14px; text-align: center; }}
  </style>
</head>
<body>
  <div class="card">
    <h1>🔑 Reset Your Password</h1>
    <p>Enter your new password below.</p>
    <label for="pw">New Password</label>
    <input type="password" id="pw" placeholder="At least 8 characters" />
    <label for="pw2">Confirm Password</label>
    <input type="password" id="pw2" placeholder="Repeat new password" />
    <button onclick="doReset()">Reset Password</button>
    <div id="msg"></div>
  </div>
  <script>
    async function doReset() {{
      const pw  = document.getElementById('pw').value;
      const pw2 = document.getElementById('pw2').value;
      const msg = document.getElementById('msg');
      if (pw.length < 8) {{ msg.style.color='red'; msg.textContent='Password must be at least 8 characters.'; return; }}
      if (pw !== pw2)    {{ msg.style.color='red'; msg.textContent='Passwords do not match.'; return; }}
      msg.style.color='#333'; msg.textContent='Submitting…';
      const res = await fetch('/auth/password-reset/confirm', {{
        method: 'POST',
        headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{ token: '{token}', new_password: pw }})
      }});
      const data = await res.json();
      if (res.ok) {{
        msg.style.color='green';
        msg.textContent = 'Password reset! You can now log in.';
      }} else {{
        msg.style.color='red';
        msg.textContent = data.detail || 'An error occurred.';
      }}
    }}
  </script>
</body>
</html>
"""
    return HTMLResponse(content=html)


@router.post("/password-reset/confirm", response_model=schemas.MessageResponse)
async def confirm_password_reset(
    payload: schemas.PasswordResetConfirm,
    db: AsyncSession = Depends(get_db),
):
    """Confirm a password reset using the token and set the new password."""
    await AuthService(db).reset_password(payload)
    return {"message": "Password has been reset successfully."}


# ── Admin user management ─────────────────────────────────────────────────────

@router.get("/users", response_model=list[schemas.UserOut])
async def list_users(
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    return await AuthService(db).list_users()


@router.patch("/users/{user_id}/deactivate", response_model=schemas.UserOut)
async def deactivate_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    return await AuthService(db).deactivate_user(user_id)


@router.patch("/users/{user_id}/activate", response_model=schemas.UserOut)
async def activate_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    return await AuthService(db).activate_user(user_id)
