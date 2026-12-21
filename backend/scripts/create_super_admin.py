
import asyncio
import getpass

from app.core.permissions import ROLE_SUPER_ADMIN
from app.core.security import hash_password
from app.database import (
    close_database,
    connect_database,
    database
)
from app.services.auth_service import utc_now


async def create_super_admin():
    await connect_database()

    try:
        full_name = input("Super Admin full name: ").strip()
        email = input("Super Admin email: ").strip().lower()
        password = getpass.getpass("Super Admin password: ")

        if not full_name or not email or not password:
            print("All fields are required.")
            return

        existing = await database.users.find_one({
            "email": email
        })

        if existing:
            print("A user with this email already exists.")
            return

        admin_data = {
            "full_name": full_name,
            "email": email,
            "password_hash": hash_password(password),
            "role": ROLE_SUPER_ADMIN,
            "tenant_id": None,
            "is_verified": True,
            "is_active": True,
            "token_version": 0,
            "created_at": utc_now(),
            "updated_at": utc_now(),
        }

        await database.users.insert_one(admin_data)

        print("Super Admin created successfully!")

    finally:
        await close_database()


if __name__ == "__main__":
    asyncio.run(create_super_admin())
