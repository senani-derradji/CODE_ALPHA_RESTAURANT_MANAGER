"""
Async integration tests — v3 (email notifications)
────────────────────────────────────────────────────
All email-sending is patched out so tests run without SMTP.
    pip install -r requirements.txt
    pytest tests/ -v
"""
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, patch
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.main import app
from app.database import Base, get_db
from app.security import hash_password
from app import models

# ── In-memory test DB ──────────────────────────────────────────────────────────
TEST_DB_URL = "sqlite+aiosqlite:///./test.db"
test_engine = create_async_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestSessionLocal = async_sessionmaker(
    bind=test_engine, class_=AsyncSession, expire_on_commit=False
)


async def override_get_db():
    async with TestSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


app.dependency_overrides[get_db] = override_get_db


# ── Patch email so no real SMTP is attempted ───────────────────────────────────
@pytest.fixture(autouse=True)
def patch_email(monkeypatch):
    monkeypatch.setattr(
        "app.services.email_service.EmailService.send_email",
        AsyncMock(return_value=True),
    )
    monkeypatch.setattr(
        "app.services.email_service.EmailService.send_email_with_attachment",
        AsyncMock(return_value=True),
    )


@pytest_asyncio.fixture(autouse=True)
async def reset_db():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with TestSessionLocal() as db:
        db.add(models.User(
            username="admin", email="admin@test.com",
            hashed_password=hash_password("Admin1234!"),
            role=models.UserRole.admin,
            is_verified=True,
        ))
        db.add(models.Table(number=1, capacity=4))
        db.add(models.MenuItem(name="Burger", price=10.0))
        await db.commit()

    yield

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


async def get_token(client: AsyncClient) -> str:
    r = await client.post("/auth/login", json={"username": "admin", "password": "Admin1234!"})
    return r.json()["access_token"]


async def auth_headers(client: AsyncClient) -> dict:
    return {"Authorization": f"Bearer {await get_token(client)}"}


# ════════════════════════════════════════════════════════════════════
# Auth – basic
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_login_success(client):
    r = await client.post("/auth/login", json={"username": "admin", "password": "Admin1234!"})
    assert r.status_code == 200
    assert "access_token" in r.json()
    assert "refresh_token" in r.json()


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    r = await client.post("/auth/login", json={"username": "admin", "password": "wrong"})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_register_default_role_is_user(client):
    r = await client.post("/auth/register", json={
        "username": "newuser", "email": "new@test.com", "password": "Secure123!"
    })
    assert r.status_code == 201
    assert r.json()["role"] == "user"
    assert r.json()["is_verified"] is False


@pytest.mark.asyncio
async def test_me(client):
    r = await client.get("/auth/me", headers=await auth_headers(client))
    assert r.status_code == 200
    assert r.json()["username"] == "admin"


@pytest.mark.asyncio
async def test_refresh_token(client):
    login = await client.post("/auth/login", json={"username": "admin", "password": "Admin1234!"})
    refresh_token = login.json()["refresh_token"]
    r = await client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert r.status_code == 200
    assert "access_token" in r.json()


@pytest.mark.asyncio
async def test_logout_revokes_refresh(client):
    login = await client.post("/auth/login", json={"username": "admin", "password": "Admin1234!"})
    access  = login.json()["access_token"]
    refresh = login.json()["refresh_token"]
    await client.post("/auth/logout", headers={"Authorization": f"Bearer {access}"})
    r = await client.post("/auth/refresh", json={"refresh_token": refresh})
    assert r.status_code == 401


# ════════════════════════════════════════════════════════════════════
# Email verification
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_verify_email_flow(client):
    """Register → grab token from DB → call verify endpoint."""
    await client.post("/auth/register", json={
        "username": "verifyuser", "email": "verify@test.com", "password": "Secure123!"
    })

    # Grab the token directly from the test DB
    async with TestSessionLocal() as db:
        from sqlalchemy import select
        result = await db.execute(
            select(models.User).where(models.User.username == "verifyuser")
        )
        user = result.scalars().first()
        token = user.email_verify_token
        assert token is not None
        assert user.is_verified is False

    r = await client.get(f"/auth/verify-email?token={token}")
    assert r.status_code == 200
    assert "verified" in r.json()["message"].lower()

    # Token must be cleared now
    async with TestSessionLocal() as db:
        from sqlalchemy import select
        result = await db.execute(
            select(models.User).where(models.User.username == "verifyuser")
        )
        user = result.scalars().first()
        assert user.is_verified is True
        assert user.email_verify_token is None


@pytest.mark.asyncio
async def test_verify_email_invalid_token(client):
    r = await client.get("/auth/verify-email?token=bogustoken")
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_verify_email_already_verified(client):
    """Trying to verify the admin (already verified) should fail."""
    # Admin was seeded as verified; try re-verifying with any token
    async with TestSessionLocal() as db:
        from sqlalchemy import select
        result = await db.execute(select(models.User).where(models.User.username == "admin"))
        user = result.scalars().first()
        # Manually inject a token to test the "already verified" branch
        user.email_verify_token = "sometoken"
        await db.commit()

    r = await client.get("/auth/verify-email?token=sometoken")
    assert r.status_code == 400
    assert "already verified" in r.json()["detail"].lower()


# ════════════════════════════════════════════════════════════════════
# Password reset
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_password_reset_request_known_email(client):
    """Always returns 200 regardless of whether email exists."""
    r = await client.post("/auth/password-reset/request",
                          json={"email": "admin@test.com"})
    assert r.status_code == 200
    assert "sent" in r.json()["message"].lower()


@pytest.mark.asyncio
async def test_password_reset_request_unknown_email(client):
    """Should also return 200 (no user enumeration)."""
    r = await client.post("/auth/password-reset/request",
                          json={"email": "nobody@nowhere.com"})
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_password_reset_page_renders(client):
    r = await client.get("/auth/password-reset?token=anytoken")
    assert r.status_code == 200
    assert "Reset" in r.text
    assert "anytoken" in r.text


@pytest.mark.asyncio
async def test_password_reset_full_flow(client):
    """Request reset → grab token from DB → confirm → login with new password."""
    await client.post("/auth/password-reset/request",
                      json={"email": "admin@test.com"})

    async with TestSessionLocal() as db:
        from sqlalchemy import select
        result = await db.execute(select(models.User).where(models.User.username == "admin"))
        user = result.scalars().first()
        token = user.password_reset_token
        assert token is not None

    r = await client.post("/auth/password-reset/confirm",
                          json={"token": token, "new_password": "NewPass999!"})
    assert r.status_code == 200

    # Old password must no longer work
    r = await client.post("/auth/login",
                          json={"username": "admin", "password": "Admin1234!"})
    assert r.status_code == 401

    # New password must work
    r = await client.post("/auth/login",
                          json={"username": "admin", "password": "NewPass999!"})
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_password_reset_invalid_token(client):
    r = await client.post("/auth/password-reset/confirm",
                          json={"token": "badtoken", "new_password": "NewPass999!"})
    assert r.status_code == 400


# ════════════════════════════════════════════════════════════════════
# Reservation with email
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_create_reservation_with_email(client):
    from datetime import datetime, timedelta
    headers = await auth_headers(client)
    table_id = (await client.get("/tables/", headers=headers)).json()[0]["id"]

    future_dt = (datetime.utcnow() + timedelta(days=1)).isoformat()
    r = await client.post("/reservations/", json={
        "table_id": table_id,
        "customer_name": "Ahmed",
        "customer_email": "ahmed@test.com",
        "party_size": 2,
        "reserved_at": future_dt,
    }, headers=headers)
    assert r.status_code == 201
    assert r.json()["customer_email"] == "ahmed@test.com"


@pytest.mark.asyncio
async def test_create_reservation_without_email(client):
    from datetime import datetime, timedelta
    headers = await auth_headers(client)
    table_id = (await client.get("/tables/", headers=headers)).json()[0]["id"]

    future_dt = (datetime.utcnow() + timedelta(days=2)).isoformat()
    r = await client.post("/reservations/", json={
        "table_id": table_id,
        "customer_name": "WalkIn",
        "party_size": 1,
        "reserved_at": future_dt,
    }, headers=headers)
    assert r.status_code == 201
    assert r.json()["customer_email"] is None


# ════════════════════════════════════════════════════════════════════
# Reminder scheduler unit test
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_reminder_scheduler_marks_sent():
    """
    Insert a reservation exactly 12 h in the future with an email,
    run the scheduler once, verify reminder_sent is set to True.
    """
    from datetime import datetime, timedelta
    from sqlalchemy import select
    from app.scheduler import _send_reminders
    from app.database import async_session_factory

    # Temporarily point the scheduler at the test DB
    import app.scheduler as sched_mod
    original_factory = sched_mod.async_session_factory if hasattr(sched_mod, "async_session_factory") else None

    # Patch the session factory in the scheduler module
    import app.database as db_mod
    original_session = db_mod.async_session_factory
    db_mod.async_session_factory = TestSessionLocal

    future = datetime.utcnow() + timedelta(hours=12)
    res_id = None

    async with TestSessionLocal() as db:
        # Need a table for the FK
        tbl_result = await db.execute(select(models.Table))
        table = tbl_result.scalars().first()

        r = models.Reservation(
            table_id=table.id,
            customer_name="Reminder Test",
            customer_email="remind@test.com",
            party_size=2,
            reserved_at=future,
            status=models.ReservationStatus.confirmed,
            reminder_sent=False,
        )
        db.add(r)
        await db.commit()
        await db.refresh(r)
        res_id = r.id

    await _send_reminders()

    async with TestSessionLocal() as db:
        result = await db.execute(
            select(models.Reservation).where(models.Reservation.id == res_id)
        )
        updated = result.scalars().first()
        assert updated.reminder_sent is True

    # Restore
    db_mod.async_session_factory = original_session


# ════════════════════════════════════════════════════════════════════
# Menu
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_list_menu_public(client):
    r = await client.get("/menu/")
    assert r.status_code == 200
    assert len(r.json()) >= 1


@pytest.mark.asyncio
async def test_create_menu_item(client):
    r = await client.post("/menu/", json={"name": "Pizza", "price": 12.0},
                          headers=await auth_headers(client))
    assert r.status_code == 201
    assert r.json()["name"] == "Pizza"


@pytest.mark.asyncio
async def test_create_menu_item_negative_price(client):
    r = await client.post("/menu/", json={"name": "Free?", "price": -1},
                          headers=await auth_headers(client))
    assert r.status_code == 422


# ════════════════════════════════════════════════════════════════════
# Tables
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_list_tables(client):
    r = await client.get("/tables/", headers=await auth_headers(client))
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_create_duplicate_table(client):
    r = await client.post("/tables/", json={"number": 1, "capacity": 4},
                          headers=await auth_headers(client))
    assert r.status_code == 400


# ════════════════════════════════════════════════════════════════════
# Orders
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_place_order(client):
    headers = await auth_headers(client)
    menu_id  = (await client.get("/menu/")).json()[0]["id"]
    table_id = (await client.get("/tables/", headers=headers)).json()[0]["id"]
    r = await client.post("/orders/", json={
        "table_id": table_id,
        "items": [{"menu_item_id": menu_id, "quantity": 2}],
    }, headers=headers)
    assert r.status_code == 201
    assert r.json()["total"] == 20.0


@pytest.mark.asyncio
async def test_order_status_flow(client):
    headers = await auth_headers(client)
    menu_id  = (await client.get("/menu/")).json()[0]["id"]
    table_id = (await client.get("/tables/", headers=headers)).json()[0]["id"]
    order_id = (await client.post("/orders/", json={
        "table_id": table_id,
        "items": [{"menu_item_id": menu_id, "quantity": 1}],
    }, headers=headers)).json()["id"]

    for status in ("confirmed", "preparing", "served"):
        r = await client.patch(f"/orders/{order_id}/status",
                               json={"status": status}, headers=headers)
        assert r.status_code == 200
        assert r.json()["status"] == status


# ════════════════════════════════════════════════════════════════════
# Reports
# ════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_overview(client):
    r = await client.get("/reports/overview", headers=await auth_headers(client))
    assert r.status_code == 200
    assert "tables" in r.json()


@pytest.mark.asyncio
async def test_daily_sales(client):
    r = await client.get("/reports/daily-sales", headers=await auth_headers(client))
    assert r.status_code == 200
    assert "total_revenue" in r.json()
