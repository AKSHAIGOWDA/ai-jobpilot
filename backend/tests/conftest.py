"""Pytest fixtures for AI JobPilot backend tests."""
from __future__ import annotations

import os
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# Configure test environment before importing app
os.environ["APP_ENV"] = "test"
os.environ["DB_TYPE"] = "sqlite"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_jobpilot.db"
os.environ["DEBUG"] = "false"

from app.core.database import create_all_tables, drop_all_tables, AsyncSessionLocal
from app.main import app


@pytest_asyncio.fixture(scope="function", autouse=True)
async def setup_test_db():
    """Create a fresh SQLite database for each test function."""
    await create_all_tables()
    yield
    await drop_all_tables()


@pytest_asyncio.fixture
async def client():
    """Async HTTP test client against FastAPI app."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
