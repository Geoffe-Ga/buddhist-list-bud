import os

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

# MONGO_URI now carries credentials, so it lives in .env rather than in a
# shell export. Loading here keeps `uvicorn backend.app.main:app` working
# with no extra setup. Real environment variables win over .env, so CI
# (which has no .env) is unaffected.
load_dotenv()

_client: AsyncIOMotorClient | None = None  # type: ignore[type-arg]


def get_client() -> AsyncIOMotorClient:  # type: ignore[type-arg]
    global _client
    if _client is None:
        uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
        _client = AsyncIOMotorClient(uri)
    return _client


def get_db() -> AsyncIOMotorDatabase:  # type: ignore[type-arg]
    db_name = os.getenv("MONGO_DB", "buddhist_dhammas")
    return get_client()[db_name]


def reset_client() -> None:
    """Reset the cached client. Used by tests to avoid stale event loops."""
    global _client
    _client = None
