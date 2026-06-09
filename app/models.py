from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Float, Boolean,
    DateTime, ForeignKey, Enum, Text,
)
from sqlalchemy.orm import relationship
import enum

from app.database import Base


# ─── Enums ───────────────────────────────────────────────────────────────────

class UserRole(str, enum.Enum):
    admin = "admin"
    staff = "staff"
    user  = "user"


class TableStatus(str, enum.Enum):
    available = "available"
    occupied  = "occupied"
    reserved  = "reserved"


class OrderStatus(str, enum.Enum):
    pending   = "pending"
    confirmed = "confirmed"
    preparing = "preparing"
    served    = "served"
    cancelled = "cancelled"


class ReservationStatus(str, enum.Enum):
    pending   = "pending"
    confirmed = "confirmed"
    cancelled = "cancelled"


# ─── User ────────────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id               = Column(Integer, primary_key=True, index=True)
    username         = Column(String(50), unique=True, nullable=False, index=True)
    email            = Column(String(100), unique=True, nullable=False, index=True)
    hashed_password  = Column(String, nullable=False)
    role             = Column(Enum(UserRole), default=UserRole.user, nullable=False)
    is_active        = Column(Boolean, default=True, nullable=False)
    is_verified      = Column(Boolean, default=False, nullable=False)
    created_at       = Column(DateTime, default=datetime.utcnow)
    refresh_token_hash = Column(String, nullable=True)

    # Email verification
    email_verify_token      = Column(String, nullable=True, index=True)
    email_verify_expires_at = Column(DateTime, nullable=True)

    # Password reset
    password_reset_token      = Column(String, nullable=True, index=True)
    password_reset_expires_at = Column(DateTime, nullable=True)

    orders = relationship("Order", back_populates="user")


class Category(Base):
    __tablename__ = "categories"

    id    = Column(Integer, primary_key=True, index=True)
    name  = Column(String(100), unique=True, nullable=False)
    items = relationship("MenuItem", back_populates="category", lazy="selectin")


class MenuItem(Base):
    __tablename__ = "menu_items"

    id           = Column(Integer, primary_key=True, index=True)
    name         = Column(String(100), nullable=False)
    description  = Column(Text, nullable=True)
    price        = Column(Float, nullable=False)
    is_available = Column(Boolean, default=True)
    category_id  = Column(Integer, ForeignKey("categories.id"), nullable=True)

    category    = relationship("Category", back_populates="items", lazy="selectin")
    order_items = relationship("OrderItem", back_populates="menu_item")


class Table(Base):
    __tablename__ = "tables"

    id       = Column(Integer, primary_key=True, index=True)
    number   = Column(Integer, unique=True, nullable=False)
    capacity = Column(Integer, nullable=False)
    status   = Column(Enum(TableStatus), default=TableStatus.available)

    orders       = relationship("Order", back_populates="table")
    reservations = relationship("Reservation", back_populates="table")


class Order(Base):
    __tablename__ = "orders"

    id         = Column(Integer, primary_key=True, index=True)
    # FIX: added user_id so every order is owned by the user who placed it.
    # Nullable so existing rows (no owner) are not broken; new orders always set it.
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    table_id   = Column(Integer, ForeignKey("tables.id"), nullable=False)
    status     = Column(Enum(OrderStatus), default=OrderStatus.pending)
    total      = Column(Float, default=0.0)
    notes      = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user  = relationship("User", back_populates="orders")
    table = relationship("Table", back_populates="orders", lazy="selectin")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan", lazy="selectin")


class OrderItem(Base):
    __tablename__ = "order_items"

    id           = Column(Integer, primary_key=True, index=True)
    order_id     = Column(Integer, ForeignKey("orders.id"), nullable=False)
    menu_item_id = Column(Integer, ForeignKey("menu_items.id"), nullable=False)
    quantity     = Column(Integer, nullable=False, default=1)
    unit_price   = Column(Float, nullable=False)

    order     = relationship("Order", back_populates="items")
    menu_item = relationship("MenuItem", back_populates="order_items", lazy="selectin")


class Reservation(Base):
    __tablename__ = "reservations"

    id             = Column(Integer, primary_key=True, index=True)
    table_id       = Column(Integer, ForeignKey("tables.id"), nullable=False)
    customer_name  = Column(String(100), nullable=False)
    customer_email = Column(String(100), nullable=True)
    customer_phone = Column(String(20), nullable=True)
    party_size     = Column(Integer, nullable=False)
    reserved_at    = Column(DateTime, nullable=False)
    status         = Column(Enum(ReservationStatus), default=ReservationStatus.pending)
    notes          = Column(Text, nullable=True)
    created_at     = Column(DateTime, default=datetime.utcnow)
    reminder_sent  = Column(Boolean, default=False, nullable=False)

    table = relationship("Table", back_populates="reservations", lazy="selectin")


class InventoryItem(Base):
    __tablename__ = "inventory"

    id         = Column(Integer, primary_key=True, index=True)
    name       = Column(String(100), unique=True, nullable=False)
    quantity   = Column(Float, default=0)
    unit       = Column(String(20), default="units")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)