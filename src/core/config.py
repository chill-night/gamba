"""
Configuration loading and management for gamba trading bot.

Loads application config from:
1. config.yaml (application parameters)
2. .env file (secrets and environment overrides)
3. Environment variables (CLI overrides)

Implements singleton pattern - single Config instance per process.
"""

import os
import yaml
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

from src.core.models import Config
from src.core.exceptions import ConfigError


# Global singleton instance
_config_instance: Optional[Config] = None

# Config file paths
CONFIG_PATH = Path(__file__).parent.parent.parent / "config.yaml"
ENV_PATH = Path(__file__).parent.parent.parent / ".env"


def get_config() -> Config:
    """
    Get or create the global Config singleton.

    Loads configuration from:
    1. .env file (environment variables)
    2. config.yaml (application parameters)
    3. Environment variable overrides

    Validates required API keys are present.

    Returns:
        Config: Singleton configuration object

    Raises:
        ConfigError: If config.yaml doesn't exist or required env vars missing
    """
    global _config_instance

    if _config_instance is not None:
        return _config_instance

    # Load .env if it exists
    if ENV_PATH.exists():
        load_dotenv(ENV_PATH)

    # Convert CONFIG_PATH to Path if it's a string (for testing)
    config_path = Path(CONFIG_PATH) if isinstance(CONFIG_PATH, str) else CONFIG_PATH

    # Ensure config.yaml exists
    if not config_path.exists():
        raise ConfigError(
            f"Configuration file not found: {config_path}. "
            f"Please copy config.example.yaml to config.yaml and customize it."
        )

    # Load config.yaml
    try:
        with open(config_path, "r") as f:
            config_data = yaml.safe_load(f)
            if not config_data:
                config_data = {}
    except Exception as e:
        raise ConfigError(f"Failed to parse config.yaml: {e}")

    # Validate required environment variables
    required_env_vars = ["OPENROUTER_API_KEY", "TAVILY_API_KEY"]
    missing_vars = []

    for var_name in required_env_vars:
        if not os.getenv(var_name):
            missing_vars.append(var_name)

    if missing_vars:
        raise ConfigError(
            f"Missing required environment variables: {', '.join(missing_vars)}. "
            f"Please set them in .env file or export as environment variables. "
            f"Copy .env.example to .env and populate with your API keys."
        )

    # Apply environment variable overrides
    if os.getenv("EXECUTION_MODE"):
        if "mode" not in config_data:
            config_data["mode"] = {}
        config_data["mode"]["execution"] = os.getenv("EXECUTION_MODE")

    if os.getenv("LOG_LEVEL"):
        if "mode" not in config_data:
            config_data["mode"] = {}
        config_data["mode"]["log_level"] = os.getenv("LOG_LEVEL")

    # Create Config object (Pydantic will validate)
    try:
        _config_instance = Config(**config_data)
    except Exception as e:
        raise ConfigError(f"Configuration validation failed: {e}")

    return _config_instance


def reset_config():
    """
    Reset the global config singleton (useful for testing).
    """
    global _config_instance
    _config_instance = None
