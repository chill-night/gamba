"""
Custom exceptions for gamba trading bot.

These exceptions are used throughout the application to signal specific error conditions.
They are designed to be caught and handled at appropriate layers.
"""


class ConfigError(Exception):
    """Raised when configuration loading or validation fails."""
    pass


class APIError(Exception):
    """Raised when external API calls fail (Polymarket, Tavily, LLM, etc.)."""
    pass


class ParseError(Exception):
    """Raised when parsing/validation of external data fails."""
    pass


class ExecutorError(Exception):
    """Raised when trade execution encounters an error."""
    pass


class KillSwitchError(Exception):
    """Raised when kill switch is triggered (daily loss or constraint breach)."""
    pass


class ValidationError(Exception):
    """Raised when data validation fails."""
    pass


class GuardError(Exception):
    """Raised when a live execution guard check fails."""
    pass
