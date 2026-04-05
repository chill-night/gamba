"""
Failing tests for ReflectionEngine (RED phase).

These tests define the expected behavior of the ReflectionEngine class.
They will FAIL until reflection_engine.py is implemented.
"""

import pytest
import json
from pathlib import Path
from datetime import datetime, date, timezone
from unittest.mock import AsyncMock, patch, MagicMock
from src.core.models import DailyReflection, TradeSignal
from src.data.trade_store import TradeStore
from src.intelligence.reflection_engine import ReflectionEngine


class TestReflectionEngine:
    """Test daily reflection generation and metrics calculation."""

    @pytest.fixture
    def sample_trade_history(self):
        """Load sample trade history for reflection calculations."""
        fixture_path = Path(__file__).parent.parent / "fixtures" / "sample_trade_history.json"
        with open(fixture_path) as f:
            return json.load(f)

    @pytest.fixture
    def mock_trade_store(self, sample_trade_history):
        """Mock TradeStore with sample trades."""
        store = AsyncMock(spec=TradeStore)

        # Mock get_daily_win_rate for today
        # From sample: 7 wins, 3 losses = 70% win rate
        store.get_daily_win_rate = AsyncMock(return_value=0.70)

        # Mock get_daily_pnl
        # From sample: total PNL = 28+10-20+16+45-12+36-25+14+44 = 136
        store.get_daily_pnl = AsyncMock(return_value=136.0)

        # Mock get_signal_count
        store.get_signal_count = AsyncMock(return_value=10)

        return store

    @pytest.mark.asyncio
    async def test_reflection_produces_valid_object(self, mock_trade_store):
        """
        Test: ReflectionEngine.reflect() produces DailyReflection.

        Given:
        - Trade store with 10 trades (70% win rate, $136 PnL)
        - LLM generates reasoning

        Expected:
        - Returns DailyReflection object
        - All required fields populated
        - Timestamp is today (ISO format)
        """
        engine = ReflectionEngine(model_client=None, trade_store=mock_trade_store)

        # Mock the LLM client to avoid None errors
        from unittest.mock import AsyncMock, MagicMock
        engine.model_client = AsyncMock()
        engine.model_client.predict_probability = AsyncMock(
            return_value=MagicMock(
                probability=0.0,
                confidence=0.5,
                reasoning='{"recommendation": "Hold", "reasoning": "Good day", "confidence": "high"}'
            )
        )

        today = datetime.now(timezone.utc).date()
        reflection = await engine.reflect(date_=today)

        assert isinstance(reflection, DailyReflection)
        assert reflection.date == today.isoformat()
        assert reflection.win_rate == 0.70
        assert reflection.pnl == 136.0
        assert reflection.trades_count == 10
        assert reflection.recommendation is not None
        assert len(reflection.reasoning) > 0

    @pytest.mark.asyncio
    async def test_daily_winrate_calculated(self, mock_trade_store):
        """
        Test: Daily win rate is correctly proportional to settled trades.

        Given:
        - Trade store returns 0.70 win rate

        Expected:
        - Reflection.win_rate == 0.70
        - If all profitable: win_rate == 1.0
        - If all loss: win_rate == 0.0
        """
        engine = ReflectionEngine(model_client=None, trade_store=mock_trade_store)

        from unittest.mock import AsyncMock, MagicMock
        engine.model_client = AsyncMock()
        engine.model_client.predict_probability = AsyncMock(
            return_value=MagicMock(
                probability=0.0,
                confidence=0.5,
                reasoning='{"recommendation": "Hold", "reasoning": "Neutral", "confidence": "medium"}'
            )
        )

        today = datetime.now(timezone.utc).date()
        reflection = await engine.reflect(date_=today)

        assert 0.0 <= reflection.win_rate <= 1.0
        assert reflection.win_rate == 0.70

    @pytest.mark.asyncio
    async def test_daily_pnl_calculated(self, mock_trade_store):
        """
        Test: Daily P&L is sum of all settled trades' P&L.

        Given:
        - Trades: [+28, +10, -20, +16, +45, -12, +36, -25, +14, +44]
        - Total: $136

        Expected:
        - Reflection.pnl == 136.0
        """
        engine = ReflectionEngine(model_client=None, trade_store=mock_trade_store)

        from unittest.mock import AsyncMock, MagicMock
        engine.model_client = AsyncMock()
        engine.model_client.predict_probability = AsyncMock(
            return_value=MagicMock(
                probability=0.0,
                confidence=0.5,
                reasoning='{"recommendation": "Hold", "reasoning": "Positive day", "confidence": "high"}'
            )
        )

        today = datetime.now(timezone.utc).date()
        reflection = await engine.reflect(date_=today)

        assert reflection.pnl == 136.0

    @pytest.mark.asyncio
    async def test_raw_response_stored_always(self, mock_trade_store):
        """
        Test: Raw LLM response is always stored in reflection.

        Scenario:
        - LLM response: full JSON from API

        Expected:
        - Reflection.raw_response contains the raw JSON
        - Allows audit of what reasoning LLM gave
        """
        engine = ReflectionEngine(model_client=None, trade_store=mock_trade_store)

        from unittest.mock import AsyncMock, MagicMock
        engine.model_client = AsyncMock()
        engine.model_client.predict_probability = AsyncMock(
            return_value=MagicMock(
                probability=0.0,
                confidence=0.5,
                reasoning='{"recommendation": "Increase", "reasoning": "Strong signals", "confidence": "high"}'
            )
        )

        today = datetime.now(timezone.utc).date()
        reflection = await engine.reflect(date_=today)

        assert reflection.raw_response is not None
        assert isinstance(reflection.raw_response, str)
        assert len(reflection.raw_response) > 0

    @pytest.mark.asyncio
    async def test_zero_trades_produces_reflection(self, mock_trade_store):
        """
        Test: Even with zero trades, reflection is produced.

        Scenario:
        - No trades today
        - Trade store returns: win_rate=None, pnl=0, signal_count=0

        Expected:
        - DailyReflection is still created
        - win_rate=0
        - pnl=0
        """
        # Mock zero trades
        mock_trade_store.get_daily_win_rate = AsyncMock(return_value=None)
        mock_trade_store.get_daily_pnl = AsyncMock(return_value=0.0)
        mock_trade_store.get_signal_count = AsyncMock(return_value=0)

        engine = ReflectionEngine(model_client=None, trade_store=mock_trade_store)

        # Mock the LLM client
        engine.model_client = AsyncMock()
        engine.model_client.predict_probability = AsyncMock(
            return_value=MagicMock(
                probability=0.0,
                confidence=0.5,
                reasoning='{"recommendation": "Hold", "reasoning": "No activity", "confidence": "low"}'
            )
        )

        today = datetime.now(timezone.utc).date()
        reflection = await engine.reflect(date_=today)

        assert isinstance(reflection, DailyReflection)
        assert reflection.date == today.isoformat()
        assert reflection.pnl == 0.0
        assert reflection.trades_count == 0

    @pytest.mark.asyncio
    async def test_confidence_parameter_stored(self, mock_trade_store):
        """
        Test: LLM confidence is stored in reflection.

        Expected:
        - DailyReflection.confidence populated
        - Should be one of 'low', 'medium', 'high'
        """
        engine = ReflectionEngine(model_client=None, trade_store=mock_trade_store)

        from unittest.mock import AsyncMock, MagicMock
        engine.model_client = AsyncMock()
        engine.model_client.predict_probability = AsyncMock(
            return_value=MagicMock(
                probability=0.0,
                confidence=0.5,
                reasoning='{"recommendation": "Adjust", "reasoning": "Mixed signals", "confidence": "medium"}'
            )
        )

        today = datetime.now(timezone.utc).date()
        reflection = await engine.reflect(date_=today)

        assert reflection.confidence in ("low", "medium", "high")
