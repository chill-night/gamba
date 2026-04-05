"""
Unit tests for PaperExecutor trade execution simulation.

Tests verify:
- Balance decreases after simulated trade
- Balance reads from database (not memory)
- Executor implements BaseExecutor interface
"""

import pytest
from unittest.mock import AsyncMock, MagicMock
import tempfile
import asyncio

from src.core.models import (
    TradeSignal, ExecutorBalance, Position
)
from src.core.exceptions import ExecutorError
from src.decision_execution.base_executor import BaseExecutor
from src.decision_execution.paper_executor import PaperExecutor


class TestPaperExecutorBasics:
    """Test basic PaperExecutor functionality."""

    @pytest.mark.asyncio
    async def test_balance_decreases_after_trade(self):
        """
        Balance should decrease after a successful trade execution.

        Initial balance: $10,000
        Trade size: $100
        After trade: $9,900 available
        """
        # Create temp database for this test
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            executor = PaperExecutor(
                db_path=db_path,
                initial_balance=10000.0
            )

            # Get balance before trade
            balance_before = await executor.get_balance()
            assert balance_before.available_balance == 10000.0

            # Execute a trade
            signal = TradeSignal(
                market_id="test-market-1",
                signal="BUY_YES",
                probability=0.60,
                position_size_usd=100.0,
                reasoning="Test trade"
            )

            result = await executor.execute_trade(signal)

            # Verify execution succeeded
            assert result["success"] is True
            assert result["fill_price"] > 0
            assert result["quantity"] > 0

            # Get balance after trade
            balance_after = await executor.get_balance()

            # Balance should have decreased by trade size
            assert balance_after.available_balance < balance_before.available_balance
            assert balance_before.available_balance - balance_after.available_balance >= 100.0

        finally:
            import os
            if os.path.exists(db_path):
                os.unlink(db_path)

    @pytest.mark.asyncio
    async def test_balance_reads_from_db_not_memory(self):
        """
        Balance must be read from database on each call, not from memory.

        This ensures executors can survive restarts and remain consistent.
        """
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            # Create first executor instance and trade
            executor1 = PaperExecutor(
                db_path=db_path,
                initial_balance=10000.0
            )

            signal = TradeSignal(
                market_id="test-market-1",
                signal="BUY_YES",
                probability=0.60,
                position_size_usd=100.0,
                reasoning="Test trade"
            )

            await executor1.execute_trade(signal)
            balance1 = await executor1.get_balance()
            balance1_available = balance1.available_balance

            # Create second executor instance (simulating restart)
            executor2 = PaperExecutor(
                db_path=db_path,
                initial_balance=10000.0  # Same initial, should recover from DB
            )

            # Second instance should see the same balance state
            balance2 = await executor2.get_balance()
            balance2_available = balance2.available_balance

            # Both should see the same reduced balance (from DB)
            assert balance1_available == balance2_available
            assert balance2_available < 10000.0

        finally:
            import os
            if os.path.exists(db_path):
                os.unlink(db_path)

    @pytest.mark.asyncio
    async def test_both_executors_implement_interface(self):
        """
        Verify both PaperExecutor and LiveExecutor implement BaseExecutor.

        This contract test ensures all executors have the same method signatures.
        """
        from src.decision_execution.live_executor import LiveExecutor

        # Check that both are subclasses of BaseExecutor
        assert issubclass(PaperExecutor, BaseExecutor)
        assert issubclass(LiveExecutor, BaseExecutor)

        # Check that all required methods exist
        required_methods = [
            "execute_trade",
            "get_balance",
            "get_open_positions",
            "check_settlement"
        ]

        for method_name in required_methods:
            assert hasattr(PaperExecutor, method_name), \
                f"PaperExecutor missing method: {method_name}"
            assert hasattr(LiveExecutor, method_name), \
                f"LiveExecutor missing method: {method_name}"


class TestPaperExecutorPositionTracking:
    """Test position tracking and retrieval."""

    @pytest.mark.asyncio
    async def test_get_open_positions_returns_list(self):
        """
        get_open_positions() should return list of open positions.
        """
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            executor = PaperExecutor(
                db_path=db_path,
                initial_balance=10000.0
            )

            # Initially no positions
            positions_before = await executor.get_open_positions()
            assert isinstance(positions_before, list)
            assert len(positions_before) == 0

            # Execute a trade to open a position
            signal = TradeSignal(
                market_id="test-market-1",
                signal="BUY_YES",
                probability=0.60,
                position_size_usd=100.0,
                reasoning="Test trade"
            )

            await executor.execute_trade(signal)

            # Should now have one position
            positions_after = await executor.get_open_positions()
            assert len(positions_after) >= 1
            assert positions_after[0]["market_id"] == "test-market-1"
            assert positions_after[0]["outcome"] in ["YES", "NO"]

        finally:
            import os
            if os.path.exists(db_path):
                os.unlink(db_path)
