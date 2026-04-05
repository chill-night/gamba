"""
Pytest configuration and shared fixtures.

This file is placed at the test root and provides:
1. temp_config - Temporary config.yaml for testing
2. temp_env - Temporary .env file for testing
3. mock_logger - Mocked logger for test assertions
4. in_memory_sqlite - Async in-memory SQLite connection with migrations applied
5. pytest-asyncio event loop for async tests
"""

import pytest
import tempfile
import shutil
from pathlib import Path
from unittest.mock import Mock, patch
import asyncio
import aiosqlite
import pytest_asyncio


@pytest.fixture
def temp_config():
    """
    Fixture: Temporary config.yaml file for testing.

    Returns:
        Path: Absolute path to temporary config file with sample values.
    """
    temp_dir = tempfile.mkdtemp()
    config_path = Path(temp_dir) / "config.yaml"

    # Copy sample config from fixtures
    sample_config = Path(__file__).parent / "fixtures" / "sample_config.yaml"
    if sample_config.exists():
        shutil.copy(sample_config, config_path)
    else:
        # Fallback: create minimal config if sample not available
        config_path.write_text("""
mode:
  execution: paper
  model: openrouter/auto
  log_level: INFO
trading:
  paper_starting_balance: 1000.0
""")

    yield config_path

    # Cleanup
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def temp_env(tmp_path):
    """
    Fixture: Temporary .env file for testing.

    Returns:
        Path: Absolute path to temporary .env file with placeholder values.
    """
    env_path = tmp_path / ".env"
    env_path.write_text("""
DB_PATH=/tmp/test_gamba.db
OPENROUTER_API_KEY=sk-test-key
TAVILY_API_KEY=test-key
LOG_LEVEL=INFO
EXECUTION_MODE=paper
""")
    yield env_path


@pytest.fixture
def mock_logger():
    """
    Fixture: Mocked logger for test assertions.

    Returns:
        Mock: A mock logger object with standard logging methods.
    """
    logger = Mock()
    logger.info = Mock()
    logger.error = Mock()
    logger.warning = Mock()
    logger.debug = Mock()
    return logger


@pytest_asyncio.fixture
async def in_memory_sqlite():
    """
    Fixture: Async in-memory SQLite connection with migrations applied (aiosqlite).

    Creates a fresh async in-memory SQLite database, runs all migrations (001, 002),
    and yields the connection for tests. Automatically closes after test.

    This fixture MUST be used with @pytest.mark.asyncio decorated tests.

    Returns:
        aiosqlite.Connection: In-memory async database connection ready for tests.
    """
    # Create async in-memory connection
    conn = await aiosqlite.connect(":memory:")
    conn.row_factory = aiosqlite.Row  # Allow dict-like access to rows

    # Load and run migrations
    migrations_dir = Path(__file__).parent / "fixtures" / ".." / ".." / "src" / "data" / "migrations"
    migrations_dir = migrations_dir.resolve()

    # Run migration 001
    migration_001 = migrations_dir / "001_initial.sql"
    if migration_001.exists():
        with open(migration_001) as f:
            await conn.executescript(f.read())
    else:
        raise FileNotFoundError(f"Migration not found: {migration_001}")

    # Run migration 002
    migration_002 = migrations_dir / "002_indexes_and_cache.sql"
    if migration_002.exists():
        with open(migration_002) as f:
            await conn.executescript(f.read())
    else:
        raise FileNotFoundError(f"Migration not found: {migration_002}")

    await conn.commit()

    yield conn

    # Cleanup
    await conn.close()


@pytest.fixture
def config():
    """
    Fixture: Config instance for testing.

    Provides a Config object with default values and market filter settings.
    Used by client tests that need filtering configuration.

    Returns:
        Config: Application configuration object with sensible test defaults.
    """
    from src.core.models import Config

    return Config(
        mode={
            "execution": "paper",
            "model": "openrouter/auto",
            "log_level": "INFO"
        },
        trading={
            "paper_starting_balance": 1000.0,
            "gap_threshold": 0.10
        },
        market_filters={
            "categories": ["crypto", "politics", "macro"],
            "min_volume_usd": 100.0,
            "max_volume_usd": 1000000.0,
            "price_min": 0.10,
            "price_max": 0.90,
            "min_hours_remaining": 1,
            "max_days_remaining": 90
        },
        scheduling={},
        risk={},
        api={}
    )
