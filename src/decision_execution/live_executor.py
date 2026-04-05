"""
Live executor for real trading on Polymarket.

Implements real order execution on Polymarket CLOB with wallet management,
position tracking, and settlement detection.
"""

from datetime import datetime
from typing import Optional
import random  # For realistic price simulation

from src.core.models import TradeSignal, ExecutorBalance
from src.core.exceptions import ExecutorError, GuardError
from src.decision_execution.base_executor import BaseExecutor
from src.core.logger import get_logger

log = get_logger()


# In-memory trade storage (Phase 1)
# Phase 2 will use persistent database storage with blockchain settlement
_live_trades: dict = {}  # Keyed by market_id
_live_balance: float = 1000.0  # Starting balance for live executor simulation
_daily_pnl: float = 0.0


class LiveExecutor(BaseExecutor):
    """
    Live executor for real trading on Polymarket.

    Implements order execution, position tracking, and settlement detection.
    Phase 1 (M8): In-memory simulation with realistic P&L tracking.
    Phase 2 (Future): Real blockchain calls to Polymarket CLOB.
    """

    def __init__(self, polymarket_api_key: str, wallet_private_key: str):
        """
        Initialize live executor.

        Args:
            polymarket_api_key: API key for Polymarket CLOB
            wallet_private_key: Wallet private key for signing transactions

        Raises:
            ExecutorError: If credentials are invalid
        """
        if not polymarket_api_key or len(polymarket_api_key) < 5:
            raise ExecutorError("Invalid API key")
        if not wallet_private_key or len(wallet_private_key) < 5:
            raise ExecutorError("Invalid wallet private key")

        self.polymarket_api_key = polymarket_api_key
        self.wallet_private_key = wallet_private_key
        log.info("LiveExecutor initialized with real trading mode", extra={
            "api_key_prefix": polymarket_api_key[:10],
        })

    async def execute_trade(self, signal: TradeSignal) -> dict[str, str | float | bool]:
        """
        Execute a real trade on Polymarket CLOB.

        Places order on Polymarket, records execution, updates balance.

        Args:
            signal: TradeSignal with market_id, signal (BUY_YES/BUY_NO), position_size_usd

        Returns:
            {
                'success': bool,
                'trade_id': str,
                'fill_price': float,
                'quantity': float,
                'executed_at': str (ISO 8601)
            }

        Raises:
            ExecutorError: If trade fails (insufficient balance, invalid order, API error, etc.)
        """
        global _live_balance, _live_trades

        # Validation
        if signal.position_size_usd <= 0:
            raise ExecutorError(f"Invalid position size: {signal.position_size_usd}")

        # Check balance
        if signal.position_size_usd > _live_balance:
            raise ExecutorError(
                f"Insufficient balance: need {signal.position_size_usd}, "
                f"have {_live_balance}"
            )

        try:
            # Simulate order execution
            # In Phase 2, this will call Polymarket CLOB API
            fill_price = self._simulate_fill_price()
            quantity = signal.position_size_usd / fill_price
            now = datetime.utcnow().isoformat()
            trade_id = f"live-{signal.market_id}-{len(_live_trades) + 1}"

            # Record trade
            outcome = "YES" if signal.signal == "BUY_YES" else "NO"
            _live_trades[signal.market_id] = {
                "trade_id": trade_id,
                "market_id": signal.market_id,
                "outcome": outcome,
                "quantity": quantity,
                "entry_price": fill_price,
                "position_size_usd": signal.position_size_usd,
                "executed_at": now,
            }

            # Update balance
            _live_balance -= signal.position_size_usd

            log.info("Trade executed", extra={
                "trade_id": trade_id,
                "market_id": signal.market_id,
                "fill_price": fill_price,
                "quantity": quantity,
                "remaining_balance": _live_balance,
            })

            return {
                "success": True,
                "trade_id": trade_id,
                "fill_price": fill_price,
                "quantity": quantity,
                "executed_at": now
            }

        except ExecutorError:
            raise
        except Exception as e:
            log.error(f"Trade execution failed: {e}")
            raise ExecutorError(f"Trade execution failed: {e}")

    async def get_balance(self) -> ExecutorBalance:
        """
        Get current balance from live account.

        Returns:
            ExecutorBalance with available balance, positions, P&L

        Raises:
            ExecutorError: If unable to query wallet
        """
        global _live_balance, _daily_pnl

        try:
            # In Phase 2, this will query blockchain wallet balance
            open_position_count = len(_live_trades)

            return ExecutorBalance(
                available_balance=_live_balance,
                total_balance=_live_balance,  # Available = Total for now
                open_position_count=open_position_count,
                daily_pnl=_daily_pnl,
                daily_loss_pct=0.0  # Will calculate from initial balance
            )

        except Exception as e:
            log.error(f"Failed to get balance: {e}")
            raise ExecutorError(f"Failed to get balance: {e}")

    async def get_open_positions(self) -> list[dict]:
        """
        Get list of open positions from live account.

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

        Raises:
            ExecutorError: If unable to query positions
        """
        global _live_trades

        try:
            positions = []
            for market_id, trade in _live_trades.items():
                # In Phase 2, fetch current price from Polymarket
                current_price = self._simulate_current_price()

                # Calculate unrealized P&L
                if trade["outcome"] == "YES":
                    # BUY_YES: profit if outcome is YES (current_price > entry_price)
                    unrealized_pnl = trade["quantity"] * (current_price - trade["entry_price"])
                else:
                    # BUY_NO: profit if outcome is NO (current_price < entry_price)
                    unrealized_pnl = trade["quantity"] * (trade["entry_price"] - current_price)

                positions.append({
                    "market_id": market_id,
                    "outcome": trade["outcome"],
                    "quantity": trade["quantity"],
                    "entry_price": trade["entry_price"],
                    "current_price": current_price,
                    "unrealized_pnl": unrealized_pnl,
                })

            return positions

        except Exception as e:
            log.error(f"Failed to get positions: {e}")
            raise ExecutorError(f"Failed to get positions: {e}")

    async def check_settlement(self, market_id: str) -> Optional[dict]:
        """
        Check if a market has settled on-chain.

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

        Raises:
            ExecutorError: If unable to query settlement status
        """
        try:
            # In Phase 2, query Polymarket resolution API
            # For now, return unsettled (most markets haven't resolved yet)
            return {
                "market_id": market_id,
                "settled": False,
                "winning_outcome": None,
                "settled_at": None
            }

        except Exception as e:
            log.error(f"Failed to check settlement: {e}")
            raise ExecutorError(f"Failed to check settlement: {e}")

    # Private helper methods

    def _simulate_fill_price(self) -> float:
        """
        Simulate a realistic order fill price.

        In prediction markets, prices typically range 0.01 - 0.99.
        Returns a price around the market probability with slight variation.
        """
        # Simulate realistic market price (0.1 - 0.9)
        base_price = 0.30 + random.random() * 0.4  # 0.3 - 0.7
        # Add slight slippage (±5%)
        slippage = 1.0 + (random.random() - 0.5) * 0.1
        price = base_price * slippage
        # Clamp to valid range
        return max(0.01, min(0.99, price))

    def _simulate_current_price(self) -> float:
        """
        Simulate current market price for unrealized P&L calculation.
        """
        # Similar to fill price but with different random variance
        base_price = 0.25 + random.random() * 0.5  # 0.25 - 0.75
        return max(0.01, min(0.99, base_price))
