"""
Unit tests for DecisionEngine trade decision logic.

Tests verify:
- Gap calculation (with abs() for both directions)
- Kill switch enforcement
- Position sizing
- Max open positions rejection
"""

import pytest
from unittest.mock import AsyncMock
from decimal import Decimal

from src.core.models import (
    Config, Market, TradeSignal, ProbabilityEstimate, ExecutorBalance,
    ModeConfig, TradingConfig, MarketFilterConfig, SchedulingConfig, RiskConfig, APIConfig
)
from src.core.exceptions import KillSwitchError, ConfigError
from src.decision_execution.decision_engine import DecisionEngine
from src.decision_execution.base_executor import BaseExecutor


def create_test_config(
    gap_threshold=0.10,
    daily_loss_limit_pct=0.10,
    max_position_abs=50.0,
    max_position_pct=0.05,
    max_open_positions=5
) -> Config:
    """Create a test Config with sensible defaults."""
    return Config(
        mode=ModeConfig(execution="paper", log_level="INFO"),
        trading=TradingConfig(
            paper_starting_balance=10000.0,
            gap_threshold=gap_threshold,
            max_position_pct=max_position_pct,
            max_position_abs=max_position_abs,
            max_open_positions=max_open_positions,
            max_markets_per_cycle=10
        ),
        market_filters=MarketFilterConfig(),
        scheduling=SchedulingConfig(),
        risk=RiskConfig(
            daily_loss_limit_pct=daily_loss_limit_pct,
            kill_switch_enabled=True
        ),
        api=APIConfig()
    )


class TestDecisionEngineGapLogic:
    """Test gap calculation and trade signal generation."""

    @pytest.fixture
    def mock_executor(self):
        """Create mock executor with realistic balance and positions."""
        executor = AsyncMock(spec=BaseExecutor)
        executor.get_balance.return_value = ExecutorBalance(
            available_balance=5000.0,
            total_balance=10000.0,
            daily_pnl=0.0,
            daily_loss_pct=0.0,
            open_position_count=0
        )
        executor.get_open_positions.return_value = []
        return executor

    @pytest.fixture
    def config_with_gaps(self):
        """Config with realistic trading parameters."""
        return create_test_config()

    @pytest.mark.asyncio
    async def test_gap_above_threshold_buy_yes(self, mock_executor, config_with_gaps):
        """
        Gap above threshold with LLM > market_price produces BUY_YES.

        Market price: 0.40 (market underpricing YES)
        LLM prob: 0.55
        Gap: abs(0.55 - 0.40) = 0.15 >= 0.10 threshold ✓
        → Should produce BUY_YES signal
        """
        engine = DecisionEngine(executor=mock_executor, config=config_with_gaps)

        market = Market(
            id="test-market-1",
            title="Will crypto rise?",
            category="crypto",
            settlement_date="2026-03-31T10:00:00Z",
            last_seen="2026-03-30T00:00:00Z",
            volume_24h_usd=50000.0,
            yes_price=0.40,
            no_price=0.60
        )

        probability = ProbabilityEstimate(probability=0.55)

        signal = await engine.decide(market=market, probability=probability)

        assert signal.signal == "BUY_YES"
        assert signal.market_id == "test-market-1"
        assert signal.probability == 0.55
        assert signal.position_size_usd > 0

    @pytest.mark.asyncio
    async def test_gap_above_threshold_buy_no(self, mock_executor, config_with_gaps):
        """
        Gap above threshold with LLM < market_price produces BUY_NO.

        Market price: 0.70 (market overpricing YES, underpricing NO)
        LLM prob: 0.50
        Gap: abs(0.50 - 0.70) = 0.20 >= 0.10 threshold ✓
        → Should produce BUY_NO signal
        """
        engine = DecisionEngine(executor=mock_executor, config=config_with_gaps)

        market = Market(
            id="test-market-2",
            title="Will crypto fall?",
            category="crypto",
            settlement_date="2026-03-31T10:00:00Z",
            last_seen="2026-03-30T00:00:00Z",
            volume_24h_usd=50000.0,
            yes_price=0.70,
            no_price=0.30
        )

        probability = ProbabilityEstimate(probability=0.50)

        signal = await engine.decide(market=market, probability=probability)

        assert signal.signal == "BUY_NO"
        assert signal.market_id == "test-market-2"
        assert signal.probability == 0.50
        assert signal.position_size_usd > 0

    @pytest.mark.asyncio
    async def test_gap_below_threshold_rejected(self, mock_executor, config_with_gaps):
        """
        Gap below threshold produces PASS signal (no trade).

        Market price: 0.45
        LLM prob: 0.50
        Gap: abs(0.50 - 0.45) = 0.05 < 0.10 threshold ✗
        → Should produce PASS (no trade)
        """
        engine = DecisionEngine(executor=mock_executor, config=config_with_gaps)

        market = Market(
            id="test-market-3",
            title="Small gap test",
            category="crypto",
            settlement_date="2026-03-31T10:00:00Z",
            last_seen="2026-03-30T00:00:00Z",
            volume_24h_usd=50000.0,
            yes_price=0.45,
            no_price=0.55
        )

        probability = ProbabilityEstimate(probability=0.50)

        signal = await engine.decide(market=market, probability=probability)

        assert signal.signal == "PASS"
        assert signal.position_size_usd == 0


class TestDecisionEngineKillSwitch:
    """Test kill switch enforcement."""

    @pytest.mark.asyncio
    async def test_kill_switch_breach_raises_error(self):
        """
        Kill switch triggers when daily_loss_pct >= limit.

        Config limit: 10%
        Current loss: 10% (at threshold)
        → Should raise KillSwitchError BEFORE executing trade
        """
        mock_executor = AsyncMock(spec=BaseExecutor)
        mock_executor.get_balance.return_value = ExecutorBalance(
            available_balance=9000.0,  # Lost 1000 from 10000
            total_balance=9000.0,
            daily_pnl=-1000.0,
            daily_loss_pct=0.10,  # Exactly at 10% loss limit
            open_position_count=2
        )

        config = create_test_config(daily_loss_limit_pct=0.10)
        engine = DecisionEngine(executor=mock_executor, config=config)

        market = Market(
            id="test-market",
            title="Any question",
            category="crypto",
            settlement_date="2026-03-31T10:00:00Z",
            last_seen="2026-03-30T00:00:00Z",
            volume_24h_usd=50000.0,
            yes_price=0.40,
            no_price=0.60
        )

        probability = ProbabilityEstimate(probability=0.55)

        with pytest.raises(KillSwitchError):
            await engine.decide(market=market, probability=probability)

    @pytest.mark.asyncio
    async def test_kill_switch_no_breach_allows_trade(self):
        """
        Kill switch does NOT trigger when loss is below limit.

        Config limit: 10%
        Current loss: 5%
        → Should proceed normally to gap check
        """
        mock_executor = AsyncMock(spec=BaseExecutor)
        mock_executor.get_balance.return_value = ExecutorBalance(
            available_balance=9500.0,  # Lost 500 from 10000
            total_balance=9500.0,
            daily_pnl=-500.0,
            daily_loss_pct=0.05,  # Below 10% limit
            open_position_count=1
        )

        config = create_test_config(daily_loss_limit_pct=0.10)
        engine = DecisionEngine(executor=mock_executor, config=config)

        market = Market(
            id="test-market",
            title="Any question",
            category="crypto",
            settlement_date="2026-03-31T10:00:00Z",
            last_seen="2026-03-30T00:00:00Z",
            volume_24h_usd=50000.0,
            yes_price=0.40,
            no_price=0.60
        )

        probability = ProbabilityEstimate(probability=0.55)

        signal = await engine.decide(market=market, probability=probability)

        # Should have proceeded to gap check, gap is sufficient
        assert signal.signal == "BUY_YES"


class TestDecisionEnginePositionSizing:
    """Test position sizing logic."""

    @pytest.mark.asyncio
    async def test_max_positions_exceeded_rejected(self):
        """
        Trade rejected when open position count exceeds max.

        Max open positions: 5
        Current positions: 5
        → Should produce PASS (even if gap would trigger buy)
        """
        mock_executor = AsyncMock(spec=BaseExecutor)
        mock_executor.get_balance.return_value = ExecutorBalance(
            available_balance=5000.0,
            total_balance=10000.0,
            daily_pnl=0.0,
            daily_loss_pct=0.0,
            open_position_count=5  # At max
        )
        mock_executor.get_open_positions.return_value = [
            {"market_id": f"market-{i}"} for i in range(5)
        ]

        config = create_test_config(max_open_positions=5)
        engine = DecisionEngine(executor=mock_executor, config=config)

        market = Market(
            id="test-market-6",
            title="Any question",
            category="crypto",
            settlement_date="2026-03-31T10:00:00Z",
            last_seen="2026-03-30T00:00:00Z",
            volume_24h_usd=50000.0,
            yes_price=0.40,
            no_price=0.60
        )

        # Large gap would normally trigger trade
        probability = ProbabilityEstimate(probability=0.60)

        signal = await engine.decide(market=market, probability=probability)

        # But should be rejected due to max positions
        assert signal.signal == "PASS"
        assert signal.position_size_usd == 0
