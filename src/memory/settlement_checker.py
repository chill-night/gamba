"""
Settlement checking and P&L calculation for resolved markets.

Handles market settlement status checking, outcome determination,
and P&L calculation for all 4 trade outcome types.
"""

from typing import Literal


class SettlementChecker:
    """
    Calculates P&L for settled trades using binary prediction market mechanics.

    For Polymarket binary outcomes:
    - BUY_YES at price P: You pay position_size dollars for position_size/P shares
      - If YES resolves ($1.00): PnL = position_size/P - position_size
      - If NO resolves ($0.00): PnL = 0 - position_size

    - BUY_NO at price (1-P): You pay position_size dollars for position_size/(1-P) shares
      - If NO resolves ($1.00): PnL = position_size/(1-P) - position_size
      - If YES resolves ($0.00): PnL = 0 - position_size

    Universal formula: PnL = position_size * (settlement_price / entry_price - 1)
    where settlement_price = 1.0 if prediction correct, 0.0 if prediction wrong
    """

    def calculate_pnl(
        self,
        signal: Literal["BUY_YES", "BUY_NO"],
        entry_price: float,
        position_size: float,
        settlement_price: float,
    ) -> float:
        """
        Calculate P&L for a settled trade.

        Args:
            signal: Trade signal type (BUY_YES or BUY_NO)
            entry_price: Price at which trade was executed (0.0-1.0)
            position_size: Dollar amount of the position
            settlement_price: Final settlement price (1.0 = correct, 0.0 = wrong)

        Returns:
            float: Profit/loss in dollars (positive = profit, negative = loss)

        Raises:
            ValueError: If entry_price is 0 or invalid prices
        """
        if entry_price <= 0.0 or entry_price > 1.0:
            raise ValueError(f"Invalid entry_price: {entry_price}")

        if settlement_price != 0.0 and settlement_price != 1.0:
            raise ValueError(f"Settlement price must be 0.0 or 1.0, got {settlement_price}")

        if position_size < 0.0:
            raise ValueError(f"Position size cannot be negative: {position_size}")

        # Handle zero position
        if position_size == 0.0:
            return 0.0

        # Universal formula: PnL = position_size * (settlement_price / entry_price - 1)
        pnl = position_size * (settlement_price / entry_price - 1.0)

        return pnl
