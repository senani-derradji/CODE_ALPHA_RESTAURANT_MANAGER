import asyncio

from app.database import AsyncSessionLocal, create_tables
from app import models
from app.security import hash_password


async def seed():
    await create_tables()

    async with AsyncSessionLocal() as db:
        # ── Users ──────────────────────────────────────────────────────────
        admin = models.User(
            username="admin",
            email="admin@restaurant.com",
            hashed_password=hash_password("Admin1234!"),
            role=models.UserRole.admin,
        )
        staff = models.User(
            username="staff1",
            email="staff1@restaurant.com",
            hashed_password=hash_password("Staff1234!"),
            role=models.UserRole.staff,
        )
        guest = models.User(
            username="guest",
            email="guest@restaurant.com",
            hashed_password=hash_password("Guest1234!"),
            role=models.UserRole.user,   # default role
        )
        db.add_all([admin, staff, guest])

        # ── Categories ──────────────────────────────────────────────────────
        starters = models.Category(name="Starters")
        mains    = models.Category(name="Main Course")
        desserts = models.Category(name="Desserts")
        drinks   = models.Category(name="Drinks")
        db.add_all([starters, mains, desserts, drinks])
        await db.flush()  # get IDs

        # ── Menu Items ──────────────────────────────────────────────────────
        db.add_all([
            models.MenuItem(name="Soup of the Day",       price=4.5,  category=starters),
            models.MenuItem(name="Caesar Salad",          price=6.0,  category=starters),
            models.MenuItem(name="Grilled Chicken",       price=14.0, category=mains),
            models.MenuItem(name="Beef Burger",           price=12.5, category=mains),
            models.MenuItem(name="Pasta Carbonara",       price=11.0, category=mains),
            models.MenuItem(name="Chocolate Cake",        price=5.5,  category=desserts),
            models.MenuItem(name="Ice Cream (2 scoops)",  price=4.0,  category=desserts),
            models.MenuItem(name="Fresh Orange Juice",    price=3.5,  category=drinks),
            models.MenuItem(name="Sparkling Water",       price=2.0,  category=drinks),
        ])

        # ── Tables ──────────────────────────────────────────────────────────
        db.add_all([
            models.Table(number=i, capacity=cap)
            for i, cap in enumerate([2, 2, 4, 4, 4, 6, 6, 8], start=1)
        ])

        # ── Inventory ───────────────────────────────────────────────────────
        db.add_all([
            models.InventoryItem(name="Chicken Breast", quantity=50,  unit="kg"),
            models.InventoryItem(name="Beef Patty",     quantity=30,  unit="kg"),
            models.InventoryItem(name="Pasta",          quantity=20,  unit="kg"),
            models.InventoryItem(name="Tomatoes",       quantity=8,   unit="kg"),   # low-stock
            models.InventoryItem(name="Olive Oil",      quantity=5,   unit="liters"),
            models.InventoryItem(name="Milk",           quantity=15,  unit="liters"),
            models.InventoryItem(name="Eggs",           quantity=60,  unit="units"),
            models.InventoryItem(name="Sugar",          quantity=3,   unit="kg"),   # low-stock
        ])

        await db.commit()

    print("✅  Database seeded successfully.")
    print("   Admin  → username: admin  / password: Admin1234!")
    print("   Staff  → username: staff1 / password: Staff1234!")
    print("   User   → username: guest  / password: Guest1234!")


if __name__ == "__main__":
    asyncio.run(seed())
