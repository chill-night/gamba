"""
Abstract base executor interface for trade execution.

All executors (PaperExecutor, LiveExecutor) must implement this interface.
DecisionEngine receives a BaseExecutor via dependency injection and never imports
specific executor implementations.
"""

from abc import ABC, abstractmethod
from typing import Optional

from src.core.models import TradeSignal, ExecutorBalance


class BaseExecutor(ABC):
    """
    Abstract base executor for paper & live trading.

    Provides dependency injection point for DecisionEngine. All executor-specific
    logic stays behind this interface.
    """

    @abstractmethod
    async def execute_trade(self, signal: TradeSignal) -> dict[str, str | float | bool]:
        """
        Execute a trade based on signal.

        Args:
            signal: TradeSignal with decision, position_size_usd, reasoning

        Returns:
            {
                'success': bool,
                'trade_id': str,  # unique execution ID
                'fill_price': float,
                'quantity': float,
                'executed_at': str  # ISO 8601 timestamp
            }

        Raises:
            ExecutorError: If trade fails
            KillSwitchError: If daily loss limit breached (pre-check in DecisionEngine)
        """
        ...

    @abstractmethod
    async def get_balance(self) -> ExecutorBalance:
        """
        Get current balance & open position count.

        Returns:
            ExecutorBalance with available, total, daily_pnl, daily_loss_pct, open_position_count
        """
        ...

    @abstractmethod
    async def get_open_positions(self) -> list[dict]:
        """
        Get list of currently open positions.

        Returns:
            [
                {
                    'market_id': str,
                    'outcome': 'YES' | 'NO',
                    'quantity': float,
                    'entry_price': float,
                    'current_price': float,
                    'unrealized_pnl': float
                },
                ...
            ]
        """
        ...

    @abstractmethod
    async def check_settlement(self, market_id: str) -> Optional[dict]:
        """
        Check if a market has settled and retrieve outcome.

        Args:
            market_id: Polymarket market ID

        Returns:
            {
                'market_id': str,
                'settled': bool,
                'winning_outcome': 'YES' | 'NO' | None,
                'settled_at': str  # ISO 8601 timestamp
            }
            or None if not settled
        """
        ...
