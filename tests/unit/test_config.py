"""
Tests for configuration loading.

IMPORTANT: These are RED tests (expected to FAIL initially).
They define the desired behavior before implementation code exists.
This is core to the TDD workflow enforced by Constitution Principle VII.

To run these tests and verify they FAIL:
    pytest tests/unit/test_config.py -v

These tests will PASS after src/core/config.py is implemented.
"""

import pytest
import tempfile
import os
from pathlib import Path
from unittest.mock import patch, MagicMock


@pytest.fixture(autouse=True)
def reset_config():
    """Reset config singleton before each test."""
    from src.core import config
    config.reset_config()
    yield
    config.reset_config()


@pytest.fixture
def with_env_vars(monkeypatch):
    """Fixture to set required environment variables for testing."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-openrouter")
    monkeypatch.setenv("TAVILY_API_KEY", "test-key-tavily")
    return True


# RED: These tests are expected to FAIL until config.py is implemented
def test_config_loads_from_yaml(temp_config, with_env_vars):
    """
    Test that config loads from YAML file and returns Config object.

    Expected behavior:
    - get_config() loads config.yaml
    - Returns Config object with all required fields
    - Values match what's in the YAML file

    This test will FAIL with: ModuleNotFoundError (config module doesn't exist yet)
    """
    try:
        from src.core import config
        from src.core.config import get_config

        # Patch CONFIG_PATH to use our temp config
        with patch.object(config, 'CONFIG_PATH', temp_config):
            cfg = get_config()

        # Verify Config object has required sections
        assert hasattr(cfg, 'mode'), "Config missing 'mode' section"
        assert hasattr(cfg, 'trading'), "Config missing 'trading' section"
        assert hasattr(cfg, 'market_filters'), "Config missing 'market_filters' section"
        assert hasattr(cfg, 'scheduling'), "Config missing 'scheduling' section"
        assert hasattr(cfg, 'risk'), "Config missing 'risk' section"
        assert hasattr(cfg, 'api'), "Config missing 'api' section"

        # Verify default values
        assert cfg.mode.execution == "paper", f"Expected execution mode 'paper', got {cfg.mode.execution}"
        assert cfg.trading.paper_starting_balance == 1000.0
        assert cfg.trading.gap_threshold == 0.10

    except ImportError as e:
        pytest.fail(f"Failed to import config module: {e}")
    except Exception as e:
        pytest.fail(f"Config loading failed: {e}")


def test_config_missing_env_var_raises_error(temp_config):
    """
    Test that missing required environment variables raise ConfigError.

    Expected behavior:
    - If OPENROUTER_API_KEY not in .env or os.environ, raises ConfigError
    - Error message is clear about the missing variable

    This test will FAIL with: ModuleNotFoundError or ConfigError not raised
    """
    try:
        from src.core import config
        from src.core.config import get_config
        from src.core.exceptions import ConfigError

        # Create environ dict with only essential vars but missing API keys
        minimal_env = {
            "LOG_LEVEL": "INFO",
            "EXECUTION_MODE": "paper",
            "DB_PATH": "/tmp/test.db"
        }

        # Ensure OPENROUTER_API_KEY and TAVILY_API_KEY are missing
        with patch.dict(os.environ, minimal_env, clear=True):
            with patch.object(config, 'CONFIG_PATH', temp_config):
                with patch('src.core.config.load_dotenv'):  # Skip loading from .env file
                    # Should raise ConfigError when required vars are missing
                    with pytest.raises(ConfigError) as exc_info:
                        get_config()

                    assert 'OPENROUTER_API_KEY' in str(exc_info.value), \
                        f"ConfigError should mention OPENROUTER_API_KEY, got: {exc_info.value}"

    except ImportError as e:
        pytest.fail(f"Failed to import config module: {e}")


def test_get_config_singleton(temp_config, with_env_vars):
    """
    Test that get_config() returns the same instance on repeated calls (singleton pattern).

    Expected behavior:
    - First call to get_config() creates and caches Config instance
    - Subsequent calls return the cached instance (same object reference)
    - Ensures no re-parsing of config file on every call

    This test will FAIL with: ModuleNotFoundError or assertion fails
    """
    try:
        from src.core import config
        from src.core.config import get_config

        with patch.object(config, 'CONFIG_PATH', temp_config):
            # First call
            config1 = get_config()
            # Second call
            config2 = get_config()

            # Should be the exact same object
            assert config1 is config2, \
                f"get_config() should return singleton - got different instances"

    except ImportError as e:
        pytest.fail(f"Failed to import config module: {e}")
