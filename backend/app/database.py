from pymongo import AsyncMongoClient

from app.config import settings

client = AsyncMongoClient(
    settings.MONGODB_URL,
    tz_aware=True,
)

database = client[settings.MONGODB_DATABASE]


async def _ensure_sparse_unique_index(collection, field_name: str):
    existing_indexes = await collection.index_information()
    for index_name, index_info in existing_indexes.items():
        keys = index_info.get("key") or []
        if keys == [(field_name, 1)]:
            if index_info.get("unique") and index_info.get("sparse"):
                return
            await collection.drop_index(index_name)
            break

    await collection.create_index(field_name, unique=True, sparse=True)


async def connect_database():
    await client.admin.command("ping")

    await database.users.create_index(
        "email",
        unique=True,
    )

    await database.auth_tokens.create_index(
        "token_hash",
        unique=True,
    )

    await database.auth_tokens.create_index(
        "expires_at",
        expireAfterSeconds=0,
    )

    await _ensure_sparse_unique_index(database.companies, "company_email")
    await _ensure_sparse_unique_index(database.companies, "tenant_id")
    await _ensure_sparse_unique_index(database.companies, "company_id")

    # Company-admin invitation lookups and one-time token validation.
    await database.company_admin_invitations.create_index(
        "token_hash",
        unique=True,
        name="company_admin_invitation_token_hash_unique",
    )
    await database.company_admin_invitations.create_index(
        [("email", 1), ("tenant_id", 1), ("status", 1)],
        name="company_admin_invitation_lookup",
    )
    await database.company_admin_invitations.create_index(
        "expires_at",
        name="company_admin_invitation_expiry",
    )


async def close_database():
    await client.close()

#this is ai limit function.
async def connect_database():
    # ... your existing indexes ...
    await database.company_ai_usage.create_index(
        [("company_id", 1), ("date", 1)],
        unique=True,
    )
