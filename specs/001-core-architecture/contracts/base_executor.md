# Contract: BaseExecutor Interface

**Purpose**: Abstract interface for trade execution (paper or live)
**Location**: `src/trading/base_executor.py`
**Implementations**: `PaperExecutor`, `LiveExecutor`

## Interface Specification

Both `PaperExecutor` and `LiveExecutor` MUST implement this interface. The decision engine accepts an executor via dependency injection and calls only these methods. No executor-specific code appears in the decision engine.

```python
from abc import ABC, abstractmethod
from typing import Optional
from src.core.models import ExecutorBalance, TradeSignal

class BaseExecutor(ABC):
    """Abstract base executor for paper & live trading."""

    @abstractmethod
    async def execute_trade(
        self,
        signal: TradeSignal
    ) -> dict[str, str | float | bool]:
        """
        Execute a trade based on signal.

        Args:
            signal: TradeSignal with decision, position_size, entry_price

        Returns:
            {
                'success': bool,
                'trade_id': str,  # unique execution ID
                'fill_price': float,
                'quantity': float,
                'executed_at': str  # ISO 8601
            }

        Raises:
            ExecutorError: If trade fails
            KillSwitchError: If daily loss limit breached (pre-check)
        """
        ...

    @abstractmethod
    async def get_balance(self) -> ExecutorBalance:
        """
        Get current balance & open positions.

        Returns:
            ExecutorBalance with available, total, positions, pnl
        """
        ...

    @abstractmethod
    async def get_open_positions(self) -> list[dict]:
        """
        Get list of open positions.

        Returns:
            [
                {
                    'market_id': str,
                    'outcome': 'YES' | 'NO',
                    'quantity': float,
                    'entry_price': float,
                    'current_price': float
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
                'settled_at': str  # ISO 8601
            }
            or None if not settled
        """
        ...
```

## PaperExecutor Specifics

- Reads/writes SQLite balance for current session
- Simulates trade execution: checks balance, sizes position, updates balance
- Position size: min(gap_based_size, max_position_pct * balance, max_position_abs)
- No connection to Polymarket CLOB; all executions are recorded in trade_signals table
- Balance reset or loaded from database on startup (recoverable from crash)

## LiveExecutor Specifics (Phase 2)

- Connects to Polymarket CLOB API using wallet private key
- Executes real orders; balance comes from blockchain (Polygon)
- Validates gas fees, liquidity, price slippage
- Falls back to paper if connection fails (configurable safety)
- Phase 1 implementation: stub that logs, returns mock response (for testing)

## Validation Contract

All executor implementations MUST pass:

1. **Interface Contract Test** (`tests/contract/test_executor_interface.py`)
   - Both executors respond to same method signatures
   - Return types match specification
   - Exceptions raised as documented

2. **Kill Switch Test** (`tests/unit/test_decision_engine.py::test_kill_switch_triggers`)
   - If daily_loss_pct >= daily_loss_limit_pct, KillSwitchError raised before execute_trade

3. **Balance Consistency Test** (`tests/unit/test_paper_executor.py`)
   - get_balance().available_balance >= 0
   - total_balance = available + open_position_values
   - daily_pnl reflects realized trades

## Example Usage (in Decision Engine)

```python
class DecisionEngine:
    def __init__(self, executor: BaseExecutor, config: Config):
        self.executor = executor
        self.config = config

    async def decide(self, market: Market, signal: ModelResponse) -> TradeSignal:
        """Make trade decision for a market."""

        # Check kill switch
        balance = await self.executor.get_balance()
        if balance.daily_loss_pct >= self.config.risk.daily_loss_limit_pct:
            raise KillSwitchError("Daily loss limit breached")

        # Gap logic
        gap = abs(market.yes_price - signal.probability)
        if gap < self.config.trading.gap_threshold:
            return TradeSignal(decision="REJECTED", rejection_reason="Gap too small")

        # Position sizing
        available = balance.available_balance
        position_size = min(
            available * self.config.trading.max_position_pct,
            self.config.trading.max_position_abs
        )

        # Create trade signal
        signal = TradeSignal(
            market_id=market.id,
            decision="BUY_YES",
            position_size=position_size,
            entry_price=market.yes_price
        )

        # Execute trade
        try:
            result = await self.executor.execute_trade(signal)
            signal.trade_id = result['trade_id']
            signal.executed_at = result['executed_at']
        except ExecutorError as e:
            # Don't raise; log and continue
            signal.decision = "REJECTED"
            signal.rejection_reason = str(e)

        return signal
```

## No Executor Branching Rule

**FORBIDDEN** in decision engine:

```python
# BAD: Executor-specific branching
if config.execution_mode == "paper":
    balance = await paper_executor.get_balance()
else:
    balance = await live_executor.get_balance()
```

**REQUIRED** (via dependency injection):

```python
# GOOD: Single code path, executor abstraction
balance = await executor.get_balance()  # executor is injected; could be either impl
```

This ensures:
- Decision logic is executor-agnostic
- Paper & live modes use identical decision paths
- Swapping implementations requires only dependency injection change
- Testing can inject mock executor with predictable behavior

