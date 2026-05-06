import hashlib
import os
from fastapi import Header
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings

# Development API key - accepts this key without database lookup
DEV_API_KEY = os.getenv("DEV_API_KEY", "dev-api-key-change-me")


def hash_api_key(api_key: str) -> str:
    """Hash an API key using SHA-256 with salt."""
    salted = f"{settings.api_key_salt}{api_key}"
    return hashlib.sha256(salted.encode()).hexdigest()


async def verify_api_key(
    db: AsyncSession,
    api_key: str
) -> bool:
    """Verify an API key exists and is active."""
    # Allow dev key for development
    if api_key == DEV_API_KEY:
        return True

    # Check database for hashed key
    key_hash = hash_api_key(api_key)
    result = await db.execute(
        text("SELECT id FROM api_keys WHERE key_hash = :hash AND is_active = TRUE"),
        {"hash": key_hash}
    )
    return result.fetchone() is not None


async def get_api_key(
    x_api_key: str = Header(..., description="API key for authentication")
) -> str:
    """Dependency to extract API key from header."""
    return x_api_key
