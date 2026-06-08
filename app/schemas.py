from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, EmailStr, field_validator

from app.models import UserRole, TableStatus, OrderStatus, ReservationStatus


# ─── Auth ────────────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    username: str
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    role: UserRole
    is_active: bool
    is_verified: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class AccessToken(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class LoginRequest(BaseModel):
    username: str
    password: str


class PasswordChange(BaseModel):
    current_password: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("New password must be at least 8 characters")
        return v


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("New password must be at least 8 characters")
        return v


class MessageResponse(BaseModel):
    message: str


# ─── Category ────────────────────────────────────────────────────────────────

class CategoryCreate(BaseModel):
    name: str


class CategoryOut(BaseModel):
    id: int
    name: str

    model_config = {"from_attributes": True}


# ─── Menu ────────────────────────────────────────────────────────────────────

class MenuItemCreate(BaseModel):
    name: str
    description: Optional[str] = None
    price: float
    is_available: bool = True
    category_id: Optional[int] = None

    @field_validator("price")
    @classmethod
    def price_must_be_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Price must be positive")
        return v


class MenuItemUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    is_available: Optional[bool] = None
    category_id: Optional[int] = None


class MenuItemOut(BaseModel):
    id: int
    name: str
    description: Optional[str]
    price: float
    is_available: bool
    category: Optional[CategoryOut]

    model_config = {"from_attributes": True}


# ─── Table ───────────────────────────────────────────────────────────────────

class TableCreate(BaseModel):
    number: int
    capacity: int


class TableUpdate(BaseModel):
    status: Optional[TableStatus] = None
    capacity: Optional[int] = None


class TableOut(BaseModel):
    id: int
    number: int
    capacity: int
    status: TableStatus

    model_config = {"from_attributes": True}


# ─── Order ───────────────────────────────────────────────────────────────────

class OrderItemCreate(BaseModel):
    menu_item_id: int
    quantity: int = 1

    @field_validator("quantity")
    @classmethod
    def qty_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("Quantity must be at least 1")
        return v


class OrderCreate(BaseModel):
    table_id: int
    items: List[OrderItemCreate]
    notes: Optional[str] = None


class OrderItemOut(BaseModel):
    id: int
    menu_item_id: int
    quantity: int
    unit_price: float

    model_config = {"from_attributes": True}


class OrderOut(BaseModel):
    id: int
    table_id: int
    status: OrderStatus
    total: float
    notes: Optional[str]
    created_at: datetime
    items: List[OrderItemOut]

    model_config = {"from_attributes": True}


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


# ─── Reservation ─────────────────────────────────────────────────────────────

class ReservationCreate(BaseModel):
    table_id: int
    customer_name: str
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    party_size: int
    reserved_at: datetime
    notes: Optional[str] = None


class ReservationOut(BaseModel):
    id: int
    table_id: int
    customer_name: str
    customer_email: Optional[str]
    customer_phone: Optional[str]
    party_size: int
    reserved_at: datetime
    status: ReservationStatus
    notes: Optional[str]

    model_config = {"from_attributes": True}


class ReservationStatusUpdate(BaseModel):
    status: ReservationStatus


# ─── Inventory ───────────────────────────────────────────────────────────────

class InventoryItemCreate(BaseModel):
    name: str
    quantity: float
    unit: str = "units"


class InventoryItemUpdate(BaseModel):
    quantity: Optional[float] = None
    unit: Optional[str] = None


class InventoryItemOut(BaseModel):
    id: int
    name: str
    quantity: float
    unit: str
    updated_at: datetime

    model_config = {"from_attributes": True}
