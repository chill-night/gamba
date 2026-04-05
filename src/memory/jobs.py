"""
M6 Automated Polling Jobs: poll_cycle, settlement check, daily reflection.

Three async jobs orchestrate the full trading loop:
1. poll_cycle_job() — Full loop: markets→news→eval→decide→execute
2. check_settlement_job() — Poll Polymarket for settled markets, calculate P&L
3. daily_reflection_job() — Generate daily reflection, store metrics

All external API calls wrapped in try/except to prevent crashes.
Each job completes successfully or logs error and continues.
Scheduler runs jobs with max_instances=1 (no overlaps).
"""

from src.core.logger import get_logger
from src.core.models import Market, TradeSignal
from src.core.exceptions import APIError, ExecutorError, KillSwitchError
from src.data.polymarket_client import PolymarketClient
from src.data.news_client import NewsClient
from src.data.trade_store import TradeStore
from src.data.reflection_store import ReflectionStore
from src.intelligence.probability_engine import ProbabilityEngine
from src.intelligence.reflection_engine import ReflectionEngine
from src.decision_execution.decision_engine import DecisionEngine
from src.decision_execution.base_executor import BaseExecutor
from src.memory.settlement_checker import SettlementChecker
from datetime import datetime, timezone
from typing import Optional

log = get_logger()


async def poll_cycle_job(
    polymarket_client: PolymarketClient,
    news_client: NewsClient,
    prob_engine: ProbabilityEngine,
    decision_engine: DecisionEngine,
    executor: BaseExecutor,
    trade_store: TradeStore,
) -> None:
    """
    Full polling cycle: markets→news→eval→decide→execute.

    Implements the complete trading loop:
    1. Fetch active markets from Polymarket
    2. For each market (up to max_markets_per_cycle):
       - Fetch latest news
       - Evaluate probability using LLM
       - Make trade decision (apply gap, position size, kill switch)
       - Execute trade on executor
       - Save signal to trade_store
    3. Wrap ALL external calls in try/except (no crashes)
    4. Log errors and continue to next market

    Args:
        polymarket_client: Polymarket API client
        news_client: News aggregation client (Tavily + RSS)
        prob_engine: LLM probability evaluation engine
        decision_engine: Trade decision engine
        executor: Executor (PaperExecutor or LiveExecutor)
        trade_store: TradeStore for persisting signals

    Returns:
        None (logs all activity; no exception raised)
    """
    cycle_start = datetime.now(timezone.utc).isoformat()
    signals_created = 0
    signals_executed = 0
    errors_encountered = 0

    try:
        # ===== STEP 1: Fetch Active Markets =====
        log.info(
            "poll_cycle_job starting",
            timestamp=cycle_start
        )

        try:
            markets = await polymarket_client.get_markets()
            log.info("markets fetched", count=len(markets))
        except APIError as e:
            log.error("fetch markets failed", error=str(e), cycle_start=cycle_start)
            errors_encountered += 1
            return  # Graceful exit - next cycle will retry

        if not markets:
            log.info("no active markets", cycle_start=cycle_start)
            return

        # ===== STEP 2: Process Each Market =====
        for market in markets[:10]:  # Limit to max_markets_per_cycle
            try:
                log.info("processing market", market_id=market.id, title=market.title)

                # ===== STEP 2a: Fetch News =====
                try:
                    news_snippets = await news_client.search(query=market.title)
                    log.info("news fetched", market_id=market.id, count=len(news_snippets))
                except APIError as e:
                    log.warning("news fetch failed", market_id=market.id, error=str(e))
                    news_snippets = []  # Continue with empty news

                # ===== STEP 2b: Evaluate Probability =====
                try:
                    probability_estimate = await prob_engine.evaluate(
                        market=market,
                        news=news_snippets
                    )
                    log.info(
                        "probability evaluated",
                        market_id=market.id,
                        probability=probability_estimate.probability
                    )
                except Exception as e:
                    log.error("probability evaluation failed", market_id=market.id, error=str(e))
                    errors_encountered += 1
                    continue  # Skip this market

                # ===== STEP 2c: Make Decision =====
                try:
                    signal = await decision_engine.decide(
                        market=market,
                        probability=probability_estimate
                    )
                    signals_created += 1
                    log.info(
                        "trade decision made",
                        market_id=market.id,
                        signal_type=signal.signal,
                        size=signal.position_size_usd if hasattr(signal, 'position_size_usd') else 0
                    )
                except KillSwitchError as e:
                    log.warning("kill switch triggered", error=str(e), market_id=market.id)
                    errors_encountered += 1
                    return  # Stop processing further markets
                except ExecutorError as e:
                    log.error("executor error during decision", market_id=market.id, error=str(e))
                    errors_encountered += 1
                    continue
                except Exception as e:
                    log.error("decision engine error", market_id=market.id, error=str(e))
                    errors_encountered += 1
                    continue

                # ===== STEP 2d: Execute Signal =====
                if signal.signal in ["BUY_YES", "BUY_NO"]:
                    try:
                        result = await executor.execute_trade(signal=signal)
                        signals_executed += 1
                        log.info(
                            "trade executed",
                            market_id=market.id,
                            status=result.status,
                            order_id=result.order_id if hasattr(result, 'order_id') else None
                        )
                    except ExecutorError as e:
                        log.error("execution failed", market_id=market.id, error=str(e))
                        errors_encountered += 1
                        continue
                    except Exception as e:
                        log.error("unexpected execution error", market_id=market.id, error=str(e))
                        errors_encountered += 1
                        continue

                # ===== STEP 2e: Save Signal to Store =====
                try:
                    await trade_store.save_signal(signal=signal)
                    log.info("signal saved to trade_store", market_id=market.id)
                except Exception as e:
                    log.error("failed to save signal", market_id=market.id, error=str(e))
                    errors_encountered += 1
                    continue

            except Exception as e:
                # Catch-all for any unforeseen errors in market processing
                log.error("unexpected error processing market", market_id=market.id, error=str(e))
                errors_encountered += 1
                continue

        # ===== STEP 3: Log Cycle Summary =====
        cycle_end = datetime.now(timezone.utc).isoformat()
        log.info(
            "poll_cycle_job completed",
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            signals_created=signals_created,
            signals_executed=signals_executed,
            errors_encountered=errors_encountered
        )

    except Exception as e:
        # Top-level catch-all (should not reach here given inner try/excepts)
        log.error(
            "poll_cycle_job failed catastrophically",
            error=str(e),
            cycle_start=cycle_start
        )


async def check_settlement_job(
    polymarket_client: PolymarketClient,
    trade_store: TradeStore,
    settlement_checker: SettlementChecker,
) -> None:
    """
    Check for settled markets and calculate P&L on closed trades.

    Implements settlement polling:
    1. Fetch unsettled signals from trade_store
    2. For each signal, fetch market from Polymarket using get_market(market_id)
    3. Check if market is settled (yes_price == 1.0 or 0.0)
    4. Calculate P&L using settlement_checker.calculate_pnl()
    5. Update trade_signals table with settlement_outcome, pnl_usd
    6. Wrap external calls in try/except (no crashes)
    7. Log settlement activity and P&L

    Args:
        polymarket_client: Polymarket API client
        trade_store: TradeStore for querying and updating signals
        settlement_checker: SettlementChecker for P&L calculation

    Returns:
        None (logs settlement activity; no exception raised)
    """
    settlement_start = datetime.now(timezone.utc).isoformat()
    settlements_checked = 0
    trades_settled = 0
    total_pnl = 0.0
    errors_encountered = 0

    try:
        log.info("check_settlement_job starting", timestamp=settlement_start)

        # ===== STEP 1: Fetch All Signals (including unsettled ones) =====
        try:
            # Get all signals - we'll check settlement status by fetching the market
            all_signals = await trade_store.get_signals() if hasattr(trade_store, 'get_signals') else []
            log.info("signals loaded", count=len(all_signals) if all_signals else 0)
        except Exception as e:
            log.error("fetch signals failed", error=str(e))
            errors_encountered += 1
            # Continue anyway with empty list - graceful degradation
            all_signals = []

        if not all_signals:
            log.info("no signals to check", timestamp=settlement_start)
            return

        # ===== STEP 2: Process Each Signal and Check Market Settlement =====
        processed_market_ids = set()

        for signal in all_signals:
            try:
                market_id = signal.market_id if hasattr(signal, 'market_id') else None
                if not market_id:
                    continue

                # Skip if we already processed this market in this job run
                if market_id in processed_market_ids:
                    continue

                processed_market_ids.add(market_id)
                settlements_checked += 1

                log.info("checking settlement for market", market_id=market_id)

                # ===== STEP 2a: Fetch Individual Market =====
                try:
                    market = await polymarket_client.get_market(market_id=market_id)
                    if not market:
                        log.warning("market not found", market_id=market_id)
                        errors_encountered += 1
                        continue

                    log.info("market fetched", market_id=market_id, yes_price=market.yes_price)
                except Exception as e:
                    log.error("failed to fetch market", market_id=market_id, error=str(e))
                    errors_encountered += 1
                    continue

                # ===== STEP 2b: Check if Market is Settled =====
                # YES=1.0, NO=0.0 indicate resolution
                if market.yes_price != 1.0 and market.yes_price != 0.0:
                    # Market not settled yet
                    log.debug("market not settled yet", market_id=market_id, yes_price=market.yes_price)
                    continue

                outcome = "YES" if market.yes_price == 1.0 else "NO"
                log.info("market is settled", market_id=market_id, outcome=outcome)

                # ===== STEP 2c: Query Signals for This Market =====
                try:
                    market_signals = await trade_store.get_signals_by_market(market_id=market_id)
                    log.info("signals found for market", market_id=market_id, count=len(market_signals) if market_signals else 0)
                except Exception as e:
                    log.error("failed to query signals", market_id=market_id, error=str(e))
                    errors_encountered += 1
                    continue

                if not market_signals:
                    log.debug("no signals for settled market", market_id=market_id)
                    continue

                # ===== STEP 2d: Process Each Signal =====
                for sig in market_signals:
                    try:
                        # Calculate P&L
                        try:
                            pnl = settlement_checker.calculate_pnl(
                                side=sig.side,
                                outcome=outcome,
                                entry_price=sig.entry_price if hasattr(sig, 'entry_price') else 0.5,
                                quantity=sig.quantity if hasattr(sig, 'quantity') else 0,
                                final_price=market.yes_price
                            )
                            trades_settled += 1
                            total_pnl += pnl
                            log.info(
                                "P&L calculated",
                                market_id=market_id,
                                outcome=outcome,
                                pnl=pnl
                            )
                        except Exception as e:
                            log.error("P&L calculation failed", market_id=market_id, error=str(e))
                            errors_encountered += 1
                            continue

                        # Update trade_store with settlement
                        try:
                            await trade_store.mark_settled(
                                market_id=market_id,
                                outcome=outcome,
                                pnl=pnl
                            )
                            log.info(
                                "signal marked settled",
                                market_id=market_id,
                                pnl=pnl
                            )
                        except Exception as e:
                            log.error("failed to mark settled", market_id=market_id, error=str(e))
                            errors_encountered += 1
                            continue

                    except Exception as e:
                        log.error("unexpected error processing signal", market_id=market_id, error=str(e))
                        errors_encountered += 1
                        continue

            except Exception as e:
                log.error("unexpected error in settlement check", error=str(e))
                errors_encountered += 1
                continue

        # ===== STEP 3: Log Settlement Summary =====
        settlement_end = datetime.now(timezone.utc).isoformat()
        log.info(
            "check_settlement_job completed",
            settlement_start=settlement_start,
            settlement_end=settlement_end,
            settlements_checked=settlements_checked,
            trades_settled=trades_settled,
            total_pnl=total_pnl,
            errors_encountered=errors_encountered
        )

    except Exception as e:
        log.error(
            "check_settlement_job failed catastrophically",
            error=str(e),
            settlement_start=settlement_start
        )


async def daily_reflection_job(
    reflection_engine: ReflectionEngine,
    trade_store: TradeStore,
    reflection_store: ReflectionStore,
) -> None:
    """
    Generate and store daily reflection with trading metrics.

    Implements daily reflection workflow:
    1. Fetch today's trades from trade_store
    2. Calculate daily metrics (win rate, PnL, avg win/loss)
    3. Use reflection_engine to generate DailyReflection
    4. Store in reflection_store
    5. Log reflection summary

    Args:
        reflection_engine: Reflection generation engine
        trade_store: TradeStore for querying daily trades
        reflection_store: ReflectionStore for persisting reflections

    Returns:
        None (logs reflection activity; no exception raised)
    """
    reflection_start = datetime.now(timezone.utc).isoformat()
    today_date = datetime.now(timezone.utc).date().isoformat()

    try:
        log.info(
            "daily_reflection_job starting",
            timestamp=reflection_start,
            date=today_date
        )

        # ===== STEP 1: Fetch Today's Trades =====
        try:
            today_trades = await trade_store.get_daily_pnl(date=today_date)
            log.info("daily trades fetched", count=len(today_trades) if today_trades else 0)
        except Exception as e:
            log.error("failed to fetch daily trades", error=str(e), date=today_date)
            return  # Graceful exit

        # If no trades yet, reflection still generates baseline
        if not today_trades:
            today_trades = []
            log.info("no trades today, generating baseline reflection", date=today_date)

        # ===== STEP 2: Generate Reflection =====
        try:
            reflection = await reflection_engine.reflect(
                trades=today_trades,
                date=today_date
            )
            log.info(
                "reflection generated",
                date=today_date,
                win_rate=reflection.win_rate_pct if hasattr(reflection, 'win_rate_pct') else 0,
                total_pnl=reflection.total_pnl if hasattr(reflection, 'total_pnl') else 0
            )
        except Exception as e:
            log.error("reflection generation failed", error=str(e), date=today_date)
            return  # Graceful exit

        # ===== STEP 3: Store Reflection =====
        try:
            await reflection_store.save_reflection(reflection=reflection)
            log.info("reflection stored", date=today_date)
        except Exception as e:
            log.error("failed to store reflection", error=str(e), date=today_date)
            return  # Graceful exit

        # ===== STEP 4: Log Summary =====
        reflection_end = datetime.now(timezone.utc).isoformat()
        log.info(
            "daily_reflection_job completed",
            reflection_start=reflection_start,
            reflection_end=reflection_end,
            date=today_date,
            trades_reflected=len(today_trades) if today_trades else 0
        )

    except Exception as e:
        log.error(
            "daily_reflection_job failed catastrophically",
            error=str(e),
            reflection_start=reflection_start
        )
