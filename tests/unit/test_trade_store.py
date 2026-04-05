"""
Failing tests for TradeStore (RED phase).

These tests define the expected behavior of the TradeStore class.
They will FAIL until trade_store.py is implemented.
"""

import pytest
import json
from datetime import datetime, timedelta
from src.core.models import TradeSignal, Market
from src.data.trade_store import TradeStore


class TestTradeStoreBasic:
    """Test basic save and retrieve operations."""

    @pytest.mark.asyncio
    async def test_save_and_retrieve_signal(self, in_memory_sqlite):
        """
        Test: Save a TradeSignal and retrieve it by ID.

        Scenario:
        - Save a BUY_YES signal for market 0x001a
        - Retrieve it by signal ID
        - Verify all fields match

        Expected: Signal is stored and retrieved with all fields intact
        """
        store = TradeStore(in_memory_sqlite)

        # Create a test signal
        signal = TradeSignal(
            market_id="0x001a",
            signal="BUY_YES",
            probability=0.75,
            position_size_usd=25.0,
            reasoning="Strong technical + news alignment"
        )

        # Save it
        signal_id = await store.save_signal(signal)
        assert signal_id is not None
        assert isinstance(signal_id, int)

        # Retrieve it
        retrieved = await store.get_signal(signal_id)
        assert retrieved is not None
        assert retrieved.market_id == "0x001a"
        assert retrieved.signal == "BUY_YES"
        assert retrieved.probability == 0.75
        assert retrieved.position_size_usd == 25.0

    @pytest.mark.asyncio
    async def test_mark_settled_with_pnl(self, in_memory_sqlite):
        """
        Test: Mark a signal as settled and record P&L.

        Scenario:
        - Save a BUY_YES signal
        - Mark it as settled with WIN outcome and +$10 PnL
        - Retrieve it and verify settlement status

        Expected: Signal can be marked settled with P&L recorded
        """
        store = TradeStore(in_memory_sqlite)

        signal = TradeSignal(
            market_id="0x002b",
            signal="BUY_YES",
            probability=0.65,
            position_size_usd=20.0,
            reasoning="Bullish outlook"
        )

        signal_id = await store.save_signal(signal)

        # Mark as settled
        await store.mark_settled(signal_id, outcome="WIN", pnl=10.0)

        # Retrieve and verify
        retrieved = await store.get_signal(signal_id)
        assert retrieved.settled is True
        assert retrieved.outcome == "WIN"
        assert retrieved.pnl == 10.0

    @pytest.mark.asyncio
    async def test_win_rate_calculation(self, in_memory_sqlite):
        """
        Test: Calculate win rate from settled signals.

        Scenario:
        - Save 10 signals with mixed outcomes (6 WIN, 4 LOSS)
        - Mark them all as settled
        - Get win rate
        - Verify: 6 / 10 = 0.60 (60%)

        Expected: Win rate correctly calculated as wins / settled count
        """
        store = TradeStore(in_memory_sqlite)

        # Create 10 signals
        signals = [
            TradeSignal(
                market_id=f"0x{i:04x}",
                signal="BUY_YES",
                probability=0.7,
                position_size_usd=20.0,
                reasoning="Test signal"
            )
            for i in range(10)
        ]

        # Save and settle them
        signal_ids = []
        for i, signal in enumerate(signals):
            sid = await store.save_signal(signal)
            signal_ids.append(sid)

            # 6 WIN, 4 LOSS
            outcome = "WIN" if i < 6 else "LOSS"
            await store.mark_settled(sid, outcome=outcome, pnl=5.0 if outcome == "WIN" else -5.0)

        # Get win rate for today
        today = datetime.now().strftime("%Y-%m-%d")
        win_rate = await store.get_daily_win_rate(today)

        assert win_rate == pytest.approx(0.6, rel=0.01)  # 6/10 = 0.60

    @pytest.mark.asyncio
    async def test_daily_pnl_isolation_by_date(self, in_memory_sqlite):
        """
        Test: Daily P&L is isolated by calendar date.

        Scenario:
        - Save and settle 5 signals TODAY with +$50 total PnL
        - Save and settle 3 signals YESTERDAY with +$30 total PnL
        - Verify today's PnL = $50 and yesterday's = $30

        Expected: Daily P&L correctly summed by date, not mixed
        """
        store = TradeStore(in_memory_sqlite)

        today = datetime.now().strftime("%Y-%m-%d")
        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

        # Today: 5 signals with +$50 total
        for i in range(5):
            signal = TradeSignal(
                market_id=f"0x{i:04x}",
                signal="BUY_YES",
                probability=0.7,
                position_size_usd=20.0,
                reasoning="Today signal"
            )
            today_timestamp = f"{today}T10:00:00"
            sid = await store.save_signal(signal, evaluated_at=today_timestamp)
            await store.mark_settled(sid, outcome="WIN", pnl=10.0)

        # Yesterday: 3 signals with +$30 total
        for i in range(10, 13):
            signal = TradeSignal(
                market_id=f"0x{i:04x}",
                signal="BUY_YES",
                probability=0.7,
                position_size_usd=20.0,
                reasoning="Yesterday signal"
            )
            yesterday_timestamp = f"{yesterday}T10:00:00"
            sid = await store.save_signal(signal, evaluated_at=yesterday_timestamp)
            await store.mark_settled(sid, outcome="WIN", pnl=10.0)

        # Verify daily totals
        today_pnl = await store.get_daily_pnl(today)
        yesterday_pnl = await store.get_daily_pnl(yesterday)

        assert today_pnl == pytest.approx(50.0, rel=0.01)
        assert yesterday_pnl == pytest.approx(30.0, rel=0.01)
