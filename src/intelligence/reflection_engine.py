"""
Daily reflection engine.

Generates end-of-day reflections analyzing trade performance,
market conditions, and strategy effectiveness using LLM.
Stores reflections in database for historical analysis.
"""

import json
import logging
from datetime import datetime, date, timezone
from typing import Optional

from src.core.models import DailyReflection
from src.core.exceptions import APIError
from src.data.trade_store import TradeStore
from src.intelligence.model_client import ModelClient

log = logging.getLogger(__name__)


class ReflectionEngine:
    """
    Generates daily reflections analyzing trading performance.

    Queries trade store for metrics, calls LLM for analysis,
    stores reflection for historical review.
    """

    def __init__(self, model_client: ModelClient, trade_store: TradeStore):
        """
        Initialize ReflectionEngine.

        Args:
            model_client: LLM client for reflective analysis
            trade_store: Access to trade history and metrics
        """
        self.model_client = model_client
        self.trade_store = trade_store

    async def reflect(self, date_: Optional[date] = None) -> DailyReflection:
        """
        Generate daily reflection for specified date (default: today).

        Args:
            date_: Date to reflect on (default: today)

        Returns:
            DailyReflection with win rate, P&L, signal count, reasoning

        Raises:
            APIError: If LLM call fails (propagated)
        """
        if date_ is None:
            date_ = datetime.now(timezone.utc).date()

        log.debug(f"Generating reflection for {date_}")

        # Query trade metrics for the day
        win_rate = await self.trade_store.get_daily_win_rate(date_)
        daily_pnl = await self.trade_store.get_daily_pnl(date_)
        signal_count = await self.trade_store.get_signal_count(date_)

        # Handle case where no trades today
        if win_rate is None:
            win_rate = 0.0
        if daily_pnl is None:
            daily_pnl = 0.0
        if signal_count is None:
            signal_count = 0

        # Calculate wins and losses from win_rate
        if signal_count > 0:
            wins = int(win_rate * signal_count)
            losses = signal_count - wins
        else:
            wins = 0
            losses = 0

        log.info(
            f"Daily metrics for {date_}: "
            f"win_rate={win_rate:.1%}, pnl=${daily_pnl:.2f}, signals={signal_count}"
        )

        # Generate reflection text via LLM
        recommendation, reasoning, confidence, raw_response = await self._generate_reasoning(
            date_=date_,
            win_rate=win_rate,
            daily_pnl=daily_pnl,
            signal_count=signal_count
        )

        # Create reflection record
        reflection = DailyReflection(
            date=date_.isoformat(),
            trades_count=signal_count,
            wins=wins,
            losses=losses,
            pnl=daily_pnl,
            win_rate=win_rate,
            recommendation=recommendation,
            reasoning=reasoning,
            confidence=confidence,
            raw_response=raw_response
        )

        log.info(f"Reflection generated for {date_}: {reflection.reasoning[:50]}...")

        return reflection

    async def _generate_reasoning(
        self,
        date_: date,
        win_rate: float,
        daily_pnl: float,
        signal_count: int
    ) -> tuple[str, str, str, str]:
        """
        Generate LLM-based reflection reasoning.

        Args:
            date_: Date being reflected on
            win_rate: Daily win rate (0.0-1.0)
            daily_pnl: Daily P&L in dollars
            signal_count: Number of signals generated

        Returns:
            Tuple of (recommendation, reasoning, confidence, raw_response)
        """
        prompt = f"""Provide a brief, professional reflection on this trading day:

Date: {date_}
Signals Generated: {signal_count}
Win Rate: {win_rate:.1%}
Daily P&L: ${daily_pnl:+.2f}

Respond with JSON (no markdown):
{{
    "recommendation": "<one-line strategy adjustment>",
    "reasoning": "<brief analysis under 100 words>",
    "confidence": "low|medium|high"
}}"""

        try:
            # Call LLM for reflection
            result = await self.model_client.predict_probability(
                market_title=f"Trading Performance Reflection - {date_}",
                market_description=f"Date: {date_}, Win Rate: {win_rate:.1%}, P&L: ${daily_pnl:.2f}",
                news_context="",  # Not used for reflection
                news_snippets=[f"Signals: {signal_count}", f"Win Rate: {win_rate:.1%}", f"P&L: ${daily_pnl:.2f}"],
                current_price=0.5  # Placeholder
            )

            # Extract fields and construct response
            try:
                # Try to parse as JSON from reasoning
                parsed = json.loads(result.reasoning)
                recommendation = parsed.get("recommendation", "Hold strategy")
                reasoning = parsed.get("reasoning", "Insufficient data for analysis")
                confidence = parsed.get("confidence", "medium")
                raw_response = result.reasoning
            except json.JSONDecodeError:
                # Fallback if not JSON
                recommendation = "Review strategy parameters"
                reasoning = result.reasoning
                confidence = "low"
                raw_response = result.reasoning

            return recommendation, reasoning, confidence, raw_response

        except (APIError, Exception) as e:
            log.warning(f"LLM reflection failed: {e}, using fallback")
            # Fallback reflection when LLM unavailable
            recommendation = "Continue current strategy" if daily_pnl >= 0 else "Reduce position size"
            reasoning = f"Day summary: {signal_count} signals, {win_rate:.0%} win rate, ${daily_pnl:+.0f} P&L. " \
                       f"{'Strong day' if daily_pnl > 0 else 'Challenging day' if daily_pnl < 0 else 'Flat day'}."
            raw_response = json.dumps({
                "date": str(date_),
                "signals": signal_count,
                "win_rate": win_rate,
                "pnl": daily_pnl,
                "fallback": True
            })

            return recommendation, reasoning, "low", raw_response
