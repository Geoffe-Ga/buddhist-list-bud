import pytest_asyncio
from dotenv import load_dotenv
from httpx import ASGITransport, AsyncClient

from backend.app.db import reset_client
from backend.app.main import app

# Loaded before any test module is imported, so the module-level Mongo lookups
# in test_dhammas.py and test_navigate.py see the credentialed MONGO_URI.
load_dotenv()


@pytest_asyncio.fixture
async def client():
    reset_client()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    reset_client()
