"""
Tests for live execution guards and startup validation.

Guards verify environment is safe for live trading:
- Wallet connectivity and minimum balance
- API key validity
- Market data availability
- Position limits and risk checks
"""

import pytest
import json
from pathlib import Path

from src.memory.live_guards import (
    LiveGuard,
    verify_wallet_ready,
    verify_api_keys_ready,
    verify_market_data_ready,
    verify_position_limits_ready,
    verify_all_guards,
)
from src.core.exceptions import GuardError


@pytest.fixture
def wallet_states():
    """Load sample wallet states from fixture."""
    fixture_path = Path(__file__).parent.parent / "fixtures" / "sample_wallet_state.json"
    with open(fixture_path, "r") as f:
        return json.load(f)


class TestWalletGuard:
    """Test wallet connectivity and balance verification."""

    @pytest.mark.asyncio
    async def test_verify_wallet_ready_success(self, wallet_states):
        """Test wallet guard passes when wallet is connected and has balance."""
        # Mock environment
        api_key = "valid-key"
        wallet_private_key = "valid-private-key"
        min_balance = 0.5

        # This test will initially fail (RED) — guard function doesn't exist yet
        # Once implemented, should call and validate wallet connectivity
        result = await verify_wallet_ready(wallet_private_key, min_balance, api_key)
        assert result.status == "ready"
        assert result.message == "Wallet connected and balance sufficient"

    @pytest.mark.asyncio
    async def test_verify_wallet_disconnected(self, wallet_states):
        """Test wallet guard fails when wallet is not connected."""
        wallet_private_key = "invalid-key"
        min_balance = 0.5
        api_key = "valid-key"

        with pytest.raises(GuardError) as exc_info:
            await verify_wallet_ready(wallet_private_key, min_balance, api_key)

        assert "Wallet not connected" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_verify_wallet_insufficient_balance(self, wallet_states):
        """Test wallet guard fails when balance below minimum."""
        wallet_private_key = "low-balance-key"
        min_balance = 1.0  # Requires 1.0, but wallet only has 0.01
        api_key = "valid-key"

        with pytest.raises(GuardError) as exc_info:
            await verify_wallet_ready(wallet_private_key, min_balance, api_key)

        assert "Insufficient balance" in str(exc_info.value)


class TestAPIKeyGuard:
    """Test API key validation for Polymarket."""

    @pytest.mark.asyncio
    async def test_verify_api_keys_ready_success(self):
        """Test API key guard passes with valid key."""
        api_key = "valid-polymarket-key"
        result = await verify_api_keys_ready(api_key)

        assert result.status == "ready"
        assert result.message == "API key valid"

    @pytest.mark.asyncio
    async def test_verify_api_keys_invalid(self):
        """Test API key guard fails with invalid key."""
        api_key = "invalid-key"

        with pytest.raises(GuardError) as exc_info:
            await verify_api_keys_ready(api_key)

        assert "API key invalid" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_verify_api_keys_empty(self):
        """Test API key guard fails when key is missing."""
        with pytest.raises(GuardError) as exc_info:
            await verify_api_keys_ready("")

        assert "API key required" in str(exc_info.value)


class TestMarketDataGuard:
    """Test market data availability check."""

    @pytest.mark.asyncio
    async def test_verify_market_data_ready_success(self):
        """Test market data guard passes when data available."""
        result = await verify_market_data_ready()

        assert result.status == "ready"
        assert result.message == "Market data available"


class TestPositionLimitsGuard:
    """Test position limits and risk checks."""

    @pytest.mark.asyncio
    async def test_verify_position_limits_ready_success(self):
        """Test position limits guard passes with valid config."""
        max_open_positions = 5
        max_position_pct = 0.05
        max_position_abs = 50.0

        result = await verify_position_limits_ready(
            max_open_positions, max_position_pct, max_position_abs
        )

        assert result.status == "ready"
        assert result.message == "Position limits configured"

    @pytest.mark.asyncio
    async def test_verify_position_limits_invalid_config(self):
        """Test position limits guard fails with invalid config."""
        # Invalid: max_position_pct > 1.0
        with pytest.raises(GuardError) as exc_info:
            await verify_position_limits_ready(
                max_open_positions=5,
                max_position_pct=1.5,
                max_position_abs=50.0
            )

        assert "Invalid position limits" in str(exc_info.value)


class TestGuardResult:
    """Test LiveGuard result structure."""

    def test_guard_result_success(self):
        """Test creating a successful guard result."""
        result = LiveGuard.GuardResult(status="ready", message="All checks passed")

        assert result.status == "ready"
        assert result.message == "All checks passed"

    def test_guard_result_failed(self):
        """Test creating a failed guard result."""
        result = LiveGuard.GuardResult(status="failed", message="Wallet not connected")

        assert result.status == "failed"
        assert result.message == "Wallet not connected"


class TestAllGuardsIntegration:
    """Integration tests for verifying all guards together."""

    @pytest.mark.asyncio
    async def test_verify_all_guards_success(self, wallet_states):
        """Test all guards pass together."""
        config = {
            "wallet_private_key": "valid-private-key",
            "api_key": "valid-polymarket-key",
            "min_wallet_balance": 0.5,
            "max_open_positions": 5,
            "max_position_pct": 0.05,
            "max_position_abs": 50.0,
        }

        results = await verify_all_guards(config)

        assert len(results) >= 4  # At least 4 guards run
        assert all(r.status == "ready" for r in results)

    @pytest.mark.asyncio
    async def test_verify_all_guards_stops_on_first_failure(self):
        """Test that verification stops on first failed guard."""
        config = {
            "wallet_private_key": "invalid-key",
            "api_key": "valid-polymarket-key",
            "min_wallet_balance": 0.5,
            "max_open_positions": 5,
            "max_position_pct": 0.05,
            "max_position_abs": 50.0,
        }

        # Should raise GuardError from verify_wallet_ready (first guard)
        with pytest.raises(GuardError):
            await verify_all_guards(config)


class TestLiveGuardOrchestration:
    """Test LiveGuard orchestrator class."""

    @pytest.mark.asyncio
    async def test_live_guard_initialization(self):
        """Test LiveGuard can be initialized."""
        guard = LiveGuard(
            wallet_private_key="test-key",
            api_key="test-api-key",
            min_wallet_balance=0.5,
            max_open_positions=5,
            max_position_pct=0.05,
            max_position_abs=50.0,
        )

        assert guard.wallet_private_key == "test-key"
        assert guard.api_key == "test-api-key"

    @pytest.mark.asyncio
    async def test_live_guard_validate_all(self):
        """Test LiveGuard.validate_all() orchestrates all guards."""
        guard = LiveGuard(
            wallet_private_key="valid-private-key",
            api_key="valid-polymarket-key",
            min_wallet_balance=0.5,
            max_open_positions=5,
            max_position_pct=0.05,
            max_position_abs=50.0,
        )

        # Should return True when all guards pass
        is_ready = await guard.validate_all()

        assert is_ready is True
