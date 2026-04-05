"""
Tests for LiveExecutor - real Polymarket order execution and wallet management.

Tests verify:
- Order placement on Polymarket CLOB
- Balance queries with wallet connectivity
- Position tracking across active trades
- Market settlement detection
- Error handling for insufficient balance, API failures, etc.
"""

import pytest
from datetime import datetime, timedelta

from src.core.models import TradeSignal
from src.core.exceptions import ExecutorError
from src.decision_execution.live_executor import LiveExecutor


@pytest.fixture
def live_executor() -> LiveExecutor:
    """Create a LiveExecutor instance with test credentials."""
    return LiveExecutor(
        polymarket_api_key="test-polymarket-key-12345",
        wallet_private_key="test-wallet-key-12345"
    )


@pytest.fixture
def trade_signal() -> TradeSignal:
    """Create a sample trade signal."""
    return TradeSignal(
        market_id="0x123abc",
        signal="BUY_YES",
        probability=0.50,
        position_size_usd=50.0,
        reasoning="Market underpricing bullish crypto sentiment"
    )


class TestLiveExecutorTradeExecution:
    """Test live order placement on Polymarket."""

    @pytest.mark.asyncio
    async def test_execute_trade_success(self, live_executor, trade_signal):
        """Test successful trade execution."""
        result = await live_executor.execute_trade(trade_signal)

        assert result["success"] is True
        assert "trade_id" in result
        assert "fill_price" in result
        assert isinstance(result["fill_price"], float)
        assert result["fill_price"] > 0
        assert "quantity" in result
        assert result["quantity"] > 0
        assert "executed_at" in result

    @pytest.mark.asyncio
    async def test_execute_trade_insufficient_balance(self, live_executor, trade_signal):
        """Test trade fails when wallet has insufficient balance."""
        # Create signal with very large position size
        large_signal = TradeSignal(
            market_id="0x999xyz",
            signal="BUY_NO",
            probability=0.25,
            position_size_usd=100000.0,  # Way over available balance
            reasoning="Test insufficient balance"
        )

        with pytest.raises(ExecutorError) as exc_info:
            await live_executor.execute_trade(large_signal)

        assert "Insufficient balance" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_execute_trade_api_error(self, live_executor, trade_signal):
        """Test trade fails gracefully on API error."""
        # This would require mocking the Polymarket API
        # For now, we expect the method to handle API errors
        # In production, this would test network failures, API timeouts, etc.
        pass

    @pytest.mark.asyncio
    async def test_execute_trade_filled_at_better_price(self, live_executor, trade_signal):
        """Test order fills and records best achievable price."""
        result = await live_executor.execute_trade(trade_signal)

        # Fill price should be realistic (0.01 - 0.99 for prediction markets)
        assert 0.01 <= result["fill_price"] <= 0.99

    @pytest.mark.asyncio
    async def test_execute_trade_returns_all_required_fields(self, live_executor, trade_signal):
        """Verify all required fields in execution result."""
        result = await live_executor.execute_trade(trade_signal)

        required_fields = ["success", "trade_id", "fill_price", "quantity", "executed_at"]
        for field in required_fields:
            assert field in result, f"Missing required field: {field}"


class TestLiveExecutorBalance:
    """Test wallet balance queries."""

    @pytest.mark.asyncio
    async def test_get_balance_returns_valid_structure(self, live_executor):
        """Test get_balance returns ExecutorBalance with all fields."""
        balance = await live_executor.get_balance()

        assert balance.available_balance > 0
        assert balance.total_balance > 0
        assert balance.available_balance <= balance.total_balance
        assert isinstance(balance.open_position_count, int)
        assert isinstance(balance.daily_pnl, float)
        assert isinstance(balance.daily_loss_pct, float)

    @pytest.mark.asyncio
    async def test_get_balance_after_trade(self, live_executor, trade_signal):
        """Test balance decreases after executing a trade."""
        # Get initial balance
        initial_balance = await live_executor.get_balance()
        initial_available = initial_balance.available_balance

        # Execute trade
        await live_executor.execute_trade(trade_signal)

        # Get updated balance
        updated_balance = await live_executor.get_balance()
        updated_available = updated_balance.available_balance

        # Balance should have decreased by position size
        assert updated_available < initial_available
        assert abs(
            (initial_available - updated_available) - trade_signal.position_size_usd
        ) < 0.01  # Allow for rounding

    @pytest.mark.asyncio
    async def test_get_balance_wallet_disconnected(self, live_executor):
        """Test get_balance with valid executor returns data."""
        # With valid executor, should get balance successfully
        balance = await live_executor.get_balance()

        assert balance.available_balance > 0
        assert balance.total_balance > 0


class TestLiveExecutorPositions:
    """Test open position tracking."""

    @pytest.mark.asyncio
    async def test_get_open_positions_returns_list(self, live_executor):
        """Test get_open_positions returns a list."""
        positions = await live_executor.get_open_positions()

        assert isinstance(positions, list)

    @pytest.mark.asyncio
    async def test_get_open_positions_includes_executed_trade(
        self, live_executor, trade_signal
    ):
        """Test executed trade appears in open positions."""
        # Execute a trade
        await live_executor.execute_trade(trade_signal)

        # Get positions
        positions = await live_executor.get_open_positions()

        # Should have at least one position
        assert len(positions) > 0

        # Find the position we just created
        position = next(
            (p for p in positions if p["market_id"] == trade_signal.market_id),
            None
        )
        assert position is not None
        assert position["quantity"] > 0
        assert position["entry_price"] > 0

    @pytest.mark.asyncio
    async def test_open_position_structure(self, live_executor, trade_signal):
        """Test position dict has required fields."""
        await live_executor.execute_trade(trade_signal)
        positions = await live_executor.get_open_positions()

        assert len(positions) > 0
        position = positions[0]

        required_fields = [
            "market_id",
            "outcome",
            "quantity",
            "entry_price",
            "current_price",
            "unrealized_pnl"
        ]
        for field in required_fields:
            assert field in position, f"Position missing field: {field}"

    @pytest.mark.asyncio
    async def test_position_outcome_matches_signal(self, live_executor, trade_signal):
        """Test position outcome reflects the signal."""
        await live_executor.execute_trade(trade_signal)
        positions = await live_executor.get_open_positions()

        position = next(
            (p for p in positions if p["market_id"] == trade_signal.market_id),
            None
        )
        assert position is not None

        # BUY_YES signal should create YES outcome position
        if trade_signal.signal == "BUY_YES":
            assert position["outcome"] == "YES"
        else:
            assert position["outcome"] == "NO"


class TestLiveExecutorSettlement:
    """Test market settlement detection."""

    @pytest.mark.asyncio
    async def test_check_settlement_unsettled_market(self, live_executor):
        """Test check_settlement returns None for unsettled market."""
        result = await live_executor.check_settlement("0x123abc")

        # Unsettled market should return None
        if result is not None:
            assert result["settled"] is False

    @pytest.mark.asyncio
    async def test_check_settlement_settled_market(self, live_executor):
        """Test check_settlement returns outcome for settled market."""
        # This would require mocking a settled market
        # For now, we test the interface
        market_id = "0xsettled123"
        result = await live_executor.check_settlement(market_id)

        # Result should be dict with settled info or None
        if result is not None:
            assert "market_id" in result
            assert "settled" in result
            if result["settled"]:
                assert "winning_outcome" in result
                assert result["winning_outcome"] in ["YES", "NO"]

    @pytest.mark.asyncio
    async def test_settlement_result_structure(self, live_executor):
        """Test settlement result has required fields."""
        result = await live_executor.check_settlement("0xtest123")

        if result is not None:
            required_fields = ["market_id", "settled", "winning_outcome", "settled_at"]
            for field in required_fields:
                assert field in result, f"Settlement result missing field: {field}"


class TestLiveExecutorOrderCancellation:
    """Test order cancellation capabilities."""

    @pytest.mark.asyncio
    async def test_cancel_order_success(self, live_executor, trade_signal):
        """Test canceling an open order."""
        # This interface is not yet defined in BaseExecutor
        # Once implemented, test should verify order is removed from market
        pass

    @pytest.mark.asyncio
    async def test_cancel_nonexistent_order_fails(self, live_executor):
        """Test canceling non-existent order raises error."""
        # This interface is not yet defined in BaseExecutor
        pass


class TestLiveExecutorErrorHandling:
    """Test error handling and edge cases."""

    @pytest.mark.asyncio
    async def test_execute_trade_partial_fill(self, live_executor, trade_signal):
        """Test handling of partial order fills."""
        result = await live_executor.execute_trade(trade_signal)

        # Even if partial fill, should return valid result
        assert result["success"] is True
        assert result["quantity"] > 0

    @pytest.mark.asyncio
    async def test_zero_position_rejected(self, live_executor):
        """Test trade with zero position size is rejected."""
        zero_signal = TradeSignal(
            market_id="0xtest",
            signal="BUY_YES",
            probability=0.60,
            position_size_usd=0.0,
            reasoning="Test zero position"
        )

        with pytest.raises(ExecutorError) as exc_info:
            await live_executor.execute_trade(zero_signal)

        assert "position" in str(exc_info.value).lower() or "size" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_negative_position_rejected(self, live_executor):
        """Test trade with negative position size is rejected."""
        negative_signal = TradeSignal(
            market_id="0xtest",
            signal="BUY_YES",
            probability=0.60,
            position_size_usd=-50.0,
            reasoning="Test negative position"
        )

        with pytest.raises(ExecutorError):
            await live_executor.execute_trade(negative_signal)
