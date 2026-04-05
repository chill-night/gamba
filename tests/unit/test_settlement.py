"""
Unit tests for settlement and P&L calculation.

Tests verify correct P&L calculation for all 4 settlement outcomes:
- BUY_YES with YES resolution → WIN
- BUY_YES with NO resolution → LOSS
- BUY_NO with NO resolution → WIN
- BUY_NO with YES resolution → LOSS

P&L Formula (binary prediction market):
  PnL = position_size * (settlement_price / entry_price - 1)
  where settlement_price = 1.0 if prediction correct, 0.0 if prediction wrong
"""

import pytest
from decimal import Decimal

from src.memory.settlement_checker import SettlementChecker
from src.core.models import TradeSignal


class TestSettlementPnLCalculation:
    """Test P&L calculation for all settlement outcomes."""

    def test_pnl_buy_yes_correct_formula(self):
        """
        Test P&L calculation for BUY_YES when YES resolves.

        Given: TradeSignal with BUY_YES at entry_price 0.60, position_size $100
        When: Market resolves YES (settlement_price = 1.0)
        Then: PnL = 100 * (1.0 / 0.60 - 1) = 100 * (1.667 - 1) = +66.67
        """
        checker = SettlementChecker()

        # Metrics: signal bought YES at 0.60 for $100
        entry_price = 0.60
        position_size = 100.0
        settlement_price = 1.0  # YES resolves

        pnl = checker.calculate_pnl(
            signal="BUY_YES",
            entry_price=entry_price,
            position_size=position_size,
            settlement_price=settlement_price,
        )

        # Expected: 100 * (1.0 / 0.60 - 1) ≈ 66.67
        expected_pnl = 100.0 * (1.0 / 0.60 - 1.0)
        assert abs(pnl - expected_pnl) < 0.01, \
            f"Expected {expected_pnl:.2f}, got {pnl:.2f}"

    def test_pnl_buy_yes_loss(self):
        """
        Test P&L calculation for BUY_YES when NO resolves.

        Given: TradeSignal with BUY_YES at entry_price 0.60, position_size $100
        When: Market resolves NO (settlement_price = 0.0)
        Then: PnL = 100 * (0.0 / 0.60 - 1) = -100.00
        """
        checker = SettlementChecker()

        entry_price = 0.60
        position_size = 100.0
        settlement_price = 0.0  # NO resolves

        pnl = checker.calculate_pnl(
            signal="BUY_YES",
            entry_price=entry_price,
            position_size=position_size,
            settlement_price=settlement_price,
        )

        # Expected: 100 * (0.0 / 0.60 - 1) = -100.00
        expected_pnl = -100.0
        assert abs(pnl - expected_pnl) < 0.01, \
            f"Expected {expected_pnl:.2f}, got {pnl:.2f}"

    def test_pnl_buy_no_correct_formula(self):
        """
        Test P&L calculation for BUY_NO when NO resolves.

        Given: TradeSignal with BUY_NO at entry_price 0.40, position_size $100
        When: Market resolves NO (settlement_price = 1.0)
        Then: PnL = 100 * (1.0 / 0.40 - 1) = 100 * (2.5 - 1) = +150.00
        """
        checker = SettlementChecker()

        # For BUY_NO at market price 0.60, entry_price is 1-0.60 = 0.40
        entry_price = 0.40
        position_size = 100.0
        settlement_price = 1.0  # NO resolves

        pnl = checker.calculate_pnl(
            signal="BUY_NO",
            entry_price=entry_price,
            position_size=position_size,
            settlement_price=settlement_price,
        )

        # Expected: 100 * (1.0 / 0.40 - 1) = 150.00
        expected_pnl = 100.0 * (1.0 / 0.40 - 1.0)
        assert abs(pnl - expected_pnl) < 0.01, \
            f"Expected {expected_pnl:.2f}, got {pnl:.2f}"

    def test_pnl_buy_no_loss(self):
        """
        Test P&L calculation for BUY_NO when YES resolves.

        Given: TradeSignal with BUY_NO at entry_price 0.40, position_size $100
        When: Market resolves YES (settlement_price = 0.0)
        Then: PnL = 100 * (0.0 / 0.40 - 1) = -100.00
        """
        checker = SettlementChecker()

        entry_price = 0.40
        position_size = 100.0
        settlement_price = 0.0  # YES resolves

        pnl = checker.calculate_pnl(
            signal="BUY_NO",
            entry_price=entry_price,
            position_size=position_size,
            settlement_price=settlement_price,
        )

        # Expected: 100 * (0.0 / 0.40 - 1) = -100.00
        expected_pnl = -100.0
        assert abs(pnl - expected_pnl) < 0.01, \
            f"Expected {expected_pnl:.2f}, got {pnl:.2f}"

    def test_pnl_edge_case_zero_position(self):
        """
        Edge case: Zero position size should result in zero P&L.
        """
        checker = SettlementChecker()

        pnl = checker.calculate_pnl(
            signal="BUY_YES",
            entry_price=0.50,
            position_size=0.0,
            settlement_price=1.0,
        )

        assert pnl == 0.0, "Zero position should have zero P&L"

    def test_pnl_edge_case_high_entry_price(self):
        """
        Edge case: BUY_YES at 0.99 (very high probability) with WIN.

        Expected: 100 * (1.0 / 0.99 - 1) ≈ 1.01
        """
        checker = SettlementChecker()

        pnl = checker.calculate_pnl(
            signal="BUY_YES",
            entry_price=0.99,
            position_size=100.0,
            settlement_price=1.0,
        )

        expected_pnl = 100.0 * (1.0 / 0.99 - 1.0)
        assert abs(pnl - expected_pnl) < 0.01, \
            f"Expected {expected_pnl:.4f}, got {pnl:.4f}"

    def test_pnl_edge_case_low_entry_price(self):
        """
        Edge case: BUY_YES at 0.01 (very low probability) with WIN.

        Expected: 100 * (1.0 / 0.01 - 1) = 100 * (100 - 1) = 9900.00
        """
        checker = SettlementChecker()

        pnl = checker.calculate_pnl(
            signal="BUY_YES",
            entry_price=0.01,
            position_size=100.0,
            settlement_price=1.0,
        )

        expected_pnl = 9900.0
        assert abs(pnl - expected_pnl) < 0.01, \
            f"Expected {expected_pnl:.2f}, got {pnl:.2f}"
