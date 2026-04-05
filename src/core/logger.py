"""
Structured logging setup using structlog.

Configures JSON logging to stdout and file for centralized observability.
All application logging goes through structlog for consistency and structured output.
"""

import structlog
import logging
import os
from pathlib import Path


def setup_logger(log_level: str = "INFO") -> structlog.BoundLogger:
    """
    Initialize structlog with JSON output to stdout and file.

    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR)

    Returns:
        Configured structlog logger instance
    """

    # Convert string log level to logging constant
    log_level_int = getattr(logging, log_level.upper(), logging.INFO)

    # Create logs directory if it doesn't exist
    logs_dir = Path(__file__).parent.parent.parent / "logs"
    logs_dir.mkdir(exist_ok=True)
    log_file = logs_dir / "gamba.log"

    # Configure standard Python logging first (required for structlog integration)
    logging.basicConfig(
        level=log_level_int,
        format='%(message)s',
        handlers=[
            logging.StreamHandler(),  # stdout
            logging.FileHandler(str(log_file))  # file
        ]
    )

    # Configure structlog to use stdlib logger
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer()  # JSON output
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    return structlog.get_logger()


def get_logger() -> structlog.BoundLogger:
    """
    Get a structlog logger instance.

    Returns:
        Configured structlog logger
    """
    return structlog.get_logger()
