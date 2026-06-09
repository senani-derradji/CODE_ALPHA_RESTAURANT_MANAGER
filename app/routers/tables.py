from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app import models, schemas
from app.security import get_current_user, require_admin
from app.services.table_service import TableService
from app.utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter()


# ── Public ────────────────────────────────────────────────────────────────────

@router.get("/", response_model=list[schemas.TableOut])
async def list_tables(
    status: models.TableStatus = None,
    db: AsyncSession = Depends(get_db),
):
    logger.info("Listing tables (public), status filter: %s", status)
    return await TableService(db).list_tables(status)


@router.post("/", response_model=schemas.TableOut, status_code=201)
async def create_table(
    payload: schemas.TableCreate,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    return await TableService(db).create_table(payload)


@router.patch("/{table_id}", response_model=schemas.TableOut)
async def update_table(
    table_id: int,
    payload: schemas.TableUpdate,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(get_current_user),
):
    return await TableService(db).update_table(table_id, payload)


@router.delete("/{table_id}", status_code=204)
async def delete_table(
    table_id: int,
    db: AsyncSession = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    await TableService(db).delete_table(table_id)