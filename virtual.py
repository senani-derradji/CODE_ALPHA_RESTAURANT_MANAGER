"""
dev_seed.py  –  Manual testing seed script
-------------------------------------------
Place this file next to app/ and run:

    python dev_seed.py

What it creates
───────────────
Users    : admin / staff1 / staff2 / user1 / user2
Tables   : 10 tables (2-seaters to 8-seaters)
Categories: Starters · Main Course · Desserts · Drinks · Specials
Menu     : 20 items spread across categories
Inventory: 15 ingredients (some intentionally low-stock)
Reservations: 3 sample reservations (pending / confirmed / cancelled)
Orders   : 2 sample orders with items (pending + confirmed)

Printed at the end: login credentials for every account.
"""

import asyncio
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

# ── inline config so the script works without a .env file ──────────────────
DATABASE_URL = "sqlite+aiosqlite:///./restaurant.db"

engine = create_async_engine(DATABASE_URL, connect_args={"check_same_thread": False})
Session = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

from app.database import Base
from app import models
import bcrypt


def _hash(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


async def seed():
    # ── Create tables ──────────────────────────────────────────────────────
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with Session() as db:

        # ── Users ──────────────────────────────────────────────────────────
        users = [
            models.User(username="admin",  email="admin@resto.dev",  hashed_password=_hash("Admin1234!"),  role=models.UserRole.admin),
            models.User(username="staff1", email="staff1@resto.dev", hashed_password=_hash("Staff1234!"),  role=models.UserRole.staff),
            models.User(username="staff2", email="staff2@resto.dev", hashed_password=_hash("Staff5678!"),  role=models.UserRole.staff),
            models.User(username="user1",  email="user1@resto.dev",  hashed_password=_hash("User1234!"),   role=models.UserRole.user),
            models.User(username="user2",  email="user2@resto.dev",  hashed_password=_hash("User5678!"),   role=models.UserRole.user),
        ]
        db.add_all(users)

        # ── Tables ─────────────────────────────────────────────────────────
        table_specs = [
            (1, 2), (2, 2),          # 2-seaters  – intimate / bar
            (3, 4), (4, 4), (5, 4),  # 4-seaters  – standard
            (6, 4), (7, 6),          # mixed
            (8, 6), (9, 8), (10, 8), # large
        ]
        tables = [models.Table(number=n, capacity=c) for n, c in table_specs]
        # Mark one table occupied and one reserved for realistic testing
        tables[2].status = models.TableStatus.occupied   # table 3
        tables[5].status = models.TableStatus.reserved   # table 6
        db.add_all(tables)

        # ── Categories ─────────────────────────────────────────────────────
        starters  = models.Category(name="Starters")
        mains     = models.Category(name="Main Course")
        desserts  = models.Category(name="Desserts")
        drinks    = models.Category(name="Drinks")
        specials  = models.Category(name="Chef's Specials")
        db.add_all([starters, mains, desserts, drinks, specials])
        await db.flush()   # get IDs before attaching menu items

        # ── Menu items ─────────────────────────────────────────────────────
        menu = [
            # Starters
            models.MenuItem(name="Soup of the Day",        price=4.50,  description="Ask your server for today's soup",    category=starters),
            models.MenuItem(name="Caesar Salad",           price=6.50,  description="Romaine, croutons, parmesan",         category=starters),
            models.MenuItem(name="Bruschetta al Pomodoro", price=5.00,  description="Toasted bread with tomato & basil",   category=starters),
            models.MenuItem(name="Chicken Wings (6 pcs)",  price=8.00,  description="Crispy with honey-sriracha glaze",    category=starters),
            # Mains
            models.MenuItem(name="Grilled Chicken Breast", price=14.00, description="With seasonal vegetables & rice",     category=mains),
            models.MenuItem(name="Classic Beef Burger",    price=12.50, description="200g beef, brioche bun, fries",       category=mains),
            models.MenuItem(name="Pasta Carbonara",        price=11.00, description="Guanciale, egg, pecorino, pepper",    category=mains),
            models.MenuItem(name="Margherita Pizza",       price=10.00, description="San Marzano tomato, mozzarella",      category=mains),
            models.MenuItem(name="Grilled Salmon",         price=17.50, description="With asparagus and lemon butter",     category=mains),
            models.MenuItem(name="Veggie Stir-fry",        price=10.50, description="Seasonal veg, tofu, ginger soy",     category=mains),
            # Desserts
            models.MenuItem(name="Chocolate Fondant",      price=6.00,  description="Warm, served with vanilla ice cream", category=desserts),
            models.MenuItem(name="Tiramisu",               price=5.50,  description="Classic Italian with mascarpone",     category=desserts),
            models.MenuItem(name="Ice Cream (2 scoops)",   price=4.00,  description="Ask for today's flavours",            category=desserts),
            # Drinks
            models.MenuItem(name="Fresh Orange Juice",     price=3.50,  description="Freshly squeezed",                   category=drinks),
            models.MenuItem(name="Sparkling Water 500ml",  price=2.00,  description="",                                    category=drinks),
            models.MenuItem(name="House Red Wine (glass)", price=5.50,  description="Côtes du Rhône",                     category=drinks),
            models.MenuItem(name="Craft IPA (330ml)",      price=4.50,  description="Local brewery",                      category=drinks),
            # Chef's Specials — one marked unavailable
            models.MenuItem(name="Lobster Bisque",         price=12.00, description="Rich bisque, cream, cognac",         category=specials),
            models.MenuItem(name="Wagyu Beef Tataki",      price=22.00, description="Seared, ponzu, microgreens",         category=specials),
            models.MenuItem(name="Truffle Risotto",        price=19.00, description="Arborio, black truffle, parmesan",   category=specials, is_available=False),
        ]
        db.add_all(menu)

        # ── Inventory ──────────────────────────────────────────────────────
        inventory = [
            models.InventoryItem(name="Chicken Breast",  quantity=48.0,  unit="kg"),
            models.InventoryItem(name="Beef Patty",      quantity=35.0,  unit="kg"),
            models.InventoryItem(name="Salmon Fillet",   quantity=22.0,  unit="kg"),
            models.InventoryItem(name="Pasta",           quantity=18.0,  unit="kg"),
            models.InventoryItem(name="Pizza Dough",     quantity=15.0,  unit="kg"),
            models.InventoryItem(name="Tomatoes",        quantity=7.5,   unit="kg"),   # ← low stock
            models.InventoryItem(name="Olive Oil",       quantity=4.0,   unit="liters"), # ← low stock
            models.InventoryItem(name="Milk",            quantity=20.0,  unit="liters"),
            models.InventoryItem(name="Eggs",            quantity=72.0,  unit="units"),
            models.InventoryItem(name="Butter",          quantity=8.0,   unit="kg"),
            models.InventoryItem(name="Parmesan",        quantity=6.0,   unit="kg"),
            models.InventoryItem(name="Sugar",           quantity=3.0,   unit="kg"),   # ← low stock
            models.InventoryItem(name="Flour",           quantity=25.0,  unit="kg"),
            models.InventoryItem(name="Coffee Beans",    quantity=5.0,   unit="kg"),
            models.InventoryItem(name="Sparkling Water", quantity=2.0,   unit="cases"), # ← low stock
        ]
        db.add_all(inventory)
        await db.flush()

        # ── Reservations ───────────────────────────────────────────────────
        now = datetime.utcnow()
        reservations = [
            models.Reservation(
                table_id=tables[3].id,          # table 4, 4-seater
                customer_name="Alice Martin",
                customer_phone="+33 6 12 34 56 78",
                party_size=3,
                reserved_at=now + timedelta(hours=2),
                status=models.ReservationStatus.confirmed,
                notes="Window seat preferred",
            ),
            models.Reservation(
                table_id=tables[6].id,          # table 7, 6-seater
                customer_name="Bob & Family",
                customer_phone="+33 6 98 76 54 32",
                party_size=5,
                reserved_at=now + timedelta(hours=4),
                status=models.ReservationStatus.pending,
                notes="Birthday celebration – surprise cake",
            ),
            models.Reservation(
                table_id=tables[8].id,          # table 9, 8-seater
                customer_name="Corporate Lunch",
                customer_phone=None,
                party_size=7,
                reserved_at=now - timedelta(hours=3),  # past
                status=models.ReservationStatus.cancelled,
                notes="Cancelled by client",
            ),
        ]
        db.add_all(reservations)
        await db.flush()

        # ── Orders (on the occupied table 3) ──────────────────────────────
        burger   = next(m for m in menu if "Burger" in m.name)
        oj       = next(m for m in menu if "Orange Juice" in m.name)
        carbonara = next(m for m in menu if "Carbonara" in m.name)
        tiramisu = next(m for m in menu if "Tiramisu" in m.name)
        water    = next(m for m in menu if "Sparkling Water" in m.name)

        order1 = models.Order(
            table_id=tables[2].id,              # table 3 (occupied)
            status=models.OrderStatus.confirmed,
            total=round(burger.price * 2 + oj.price * 2, 2),
            notes="No pickles on the burgers",
            items=[
                models.OrderItem(menu_item_id=burger.id,  quantity=2, unit_price=burger.price),
                models.OrderItem(menu_item_id=oj.id,      quantity=2, unit_price=oj.price),
            ],
        )
        order2 = models.Order(
            table_id=tables[2].id,              # same table, second order
            status=models.OrderStatus.pending,
            total=round(carbonara.price + tiramisu.price + water.price, 2),
            notes=None,
            items=[
                models.OrderItem(menu_item_id=carbonara.id, quantity=1, unit_price=carbonara.price),
                models.OrderItem(menu_item_id=tiramisu.id,  quantity=1, unit_price=tiramisu.price),
                models.OrderItem(menu_item_id=water.id,     quantity=1, unit_price=water.price),
            ],
        )
        db.add_all([order1, order2])

        await db.commit()

    # ── Summary ────────────────────────────────────────────────────────────
    print()
    print("=" * 58)
    print("  ✅  Dev seed complete")
    print("=" * 58)
    print()
    print("  👤  Users")
    print("  ┌─────────┬──────────────┬───────────────┬─────────┐")
    print("  │ username│ password     │ email          │ role    │")
    print("  ├─────────┼──────────────┼───────────────┼─────────┤")
    print("  │ admin   │ Admin1234!   │ admin@resto.dev│ admin   │")
    print("  │ staff1  │ Staff1234!   │ staff1@resto.. │ staff   │")
    print("  │ staff2  │ Staff5678!   │ staff2@resto.. │ staff   │")
    print("  │ user1   │ User1234!    │ user1@resto.dev│ user    │")
    print("  │ user2   │ User5678!    │ user2@resto.dev│ user    │")
    print("  └─────────┴──────────────┴───────────────┴─────────┘")
    print()
    print("  🪑  Tables     : 10  (table 3 → occupied, table 6 → reserved)")
    print("  🍽️  Menu items : 20  (1 marked unavailable: Truffle Risotto)")
    print("  🏷️  Categories : 5   (Starters, Mains, Desserts, Drinks, Specials)")
    print("  📦  Inventory  : 15  (4 items below low-stock threshold of 10)")
    print("  📅  Reservations: 3  (confirmed / pending / cancelled)")
    print("  🧾  Orders     : 2   on table 3 (confirmed + pending)")
    print()
    print("  🚀  Start server:  uvicorn app.main:app --reload")
    print("  📖  Swagger UI:    http://127.0.0.1:8000/docs")
    print("=" * 58)
    print()


if __name__ == "__main__":
    asyncio.run(seed())