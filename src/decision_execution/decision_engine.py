"""
Trade decision engine.

Implements core decision logic:
- Gap calculation (abs difference between LLM probability and market price)
- Kill switch enforcement
- Position sizing
- Max positions limit
- Trade direction determination

Never imports PaperExecutor or LiveExecutor directly. Executor is injected
as BaseExecutor dependency (Dependency Injection Pattern).
"""

from src.core.models import Config, Market, TradeSignal, ProbabilityEstimate, ExecutorBalance
from src.core.exceptions import KillSwitchError, ExecutorError
from src.decision_execution.base_executor import BaseExecutor
from src.core.logger import get_logger

log = get_logger()


class DecisionEngine:
    """
    Trade decision engine.

    Receives:
    - executor: BaseExecutor (PaperExecutor or LiveExecutor, injected)
    - config: Config (trading parameters)

    Decides:
    - Whether to trade based on gap to threshold
    - Trade direction (BUY_YES or BUY_NO)
    - Position size (min of % balance, absolute limit)
    - Kill switch enforcement (no trades if daily loss limit breached)
    """

    def __init__(self, executor: BaseExecutor, config: Config):
        """
        Initialize decision engine.

        Args:
            executor: BaseExecutor instance (PaperExecutor or LiveExecutor)
            config: Application configuration
        """
        self.executor = executor
        self.config = config

    async def decide(
        self, market: Market, probability: ProbabilityEstimate
    ) -> TradeSignal:
        """
        Make trade decision for a market.

        Implements decision logic in order:
        1. Check kill switch (daily loss limit)
        2. Calculate gap = abs(llm_probability - market_yes_price)
        3. Check if gap >= threshold
        4. Check if max open positions exceeded
        5. Calculate position size
        6. Determine trade direction (BUY_YES or BUY_NO)
        7. Return TradeSignal

        Args:
            market: Market with yes_price/no_price
            probability: LLM probability estimate (0.0-1.0)

        Returns:
            TradeSignal with signal (BUY_YES / BUY_NO / PASS), position size

        Raises:
            KillSwitchError: If daily loss limit breached
        """
        # ===== STEP 1: Kill Switch Check =====
        balance = await self.executor.get_balance()

        if self.config.risk.kill_switch_enabled:
            if balance.daily_loss_pct >= self.config.risk.daily_loss_limit_pct:
                raise KillSwitchError(
                    f"Daily loss limit breached: {balance.daily_loss_pct * 100:.1f}% >= "
                    f"{self.config.risk.daily_loss_limit_pct * 100:.1f}%"
                )

        # ===== STEP 2: Gap Calculation =====
        # CRITICAL: Use abs() to catch gaps in BOTH directions
        market_price = market.yes_price  # YES price from market
        gap = abs(probability.probability - market_price)

        # ===== STEP 3: Gap Threshold Check =====
        if gap < self.config.trading.gap_threshold:
            log.info(
                f"Gap too small",
                market_id=market.id,
                gap=gap,
                threshold=self.config.trading.gap_threshold,
                llm_prob=probability.probability,
                market_price=market_price
            )
            return TradeSignal(
                market_id=market.id,
                signal="PASS",
                probability=probability.probability,
                position_size_usd=0.0,
                reasoning=f"Gap {gap:.2%} below threshold {self.config.trading.gap_threshold:.2%}"
            )

        # ===== STEP 4: Position Count Check =====
        open_positions = await self.executor.get_open_positions()
        if len(open_positions) >= self.config.trading.max_open_positions:
            log.info(
                f"Max open positions reached",
                market_id=market.id,
                current=len(open_positions),
                max=self.config.trading.max_open_positions
            )
            return TradeSignal(
                market_id=market.id,
                signal="PASS",
                probability=probability.probability,
                position_size_usd=0.0,
                reasoning=f"Max open positions ({self.config.trading.max_open_positions}) reached"
            )

        # ===== STEP 5: Trade Direction Determination =====
        if probability.probability > market_price:
            # LLM thinks YES is more likely than market price → BUY_YES
            trade_direction = "BUY_YES"
            reasoning = f"YES underpriced: market={market_price:.1%}, model={probability.probability:.1%}"
        else:
            # LLM thinks YES is less likely than market price → BUY_NO
            trade_direction = "BUY_NO"
            reasoning = f"YES overpriced: market={market_price:.1%}, model={probability.probability:.1%}"

        # ===== STEP 6: Position Sizing =====
        available_balance = balance.available_balance

        # Three constraints on position size:
        # 1. Percentage of available balance
        pct_limit = available_balance * self.config.trading.max_position_pct

        # 2. Absolute dollar limit
        abs_limit = self.config.trading.max_position_abs

        # 3. Available balance (can't trade more than we have)
        available_limit = available_balance

        # Take minimum of all three constraints
        position_size = min(pct_limit, abs_limit, available_limit)

        log.info(
            f"Position sized",
            market_id=market.id,
            pct_limit=pct_limit,
            abs_limit=abs_limit,
            available_limit=available_limit,
            final_size=position_size
        )

        # ===== STEP 7: Create Trade Signal =====
        signal = TradeSignal(
            market_id=market.id,
            signal=trade_direction,
            probability=probability.probability,
            position_size_usd=position_size,
            reasoning=reasoning
        )

        log.info(
            f"Trade signal generated",
            market_id=market.id,
            signal=trade_direction,
            gap=gap,
            llm_prob=probability.probability,
            market_price=market_price,
            position_size=position_size
        )

        return signal
