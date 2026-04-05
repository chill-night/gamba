"""
Main entry point for gamba trading bot.

Initializes application, loads configuration, starts scheduler, and runs event loop.
This is the primary executable for the application.
"""

import asyncio
import os
import sys
import signal
from pathlib import Path
from datetime import datetime

from src.core.config import get_config
from src.core.logger import setup_logger, get_logger
from src.core.exceptions import ConfigError, GuardError
from src.data.db import DatabaseManager
from src.data.polymarket_client import PolymarketClient
from src.data.news_client import NewsClient
from src.data.trade_store import TradeStore
from src.data.reflection_store import ReflectionStore
from src.intelligence.probability_engine import ProbabilityEngine
from src.intelligence.reflection_engine import ReflectionEngine
from src.intelligence.model_client import OpenRouterClient
from src.decision_execution.decision_engine import DecisionEngine
from src.decision_execution.paper_executor import PaperExecutor
from src.decision_execution.live_executor import LiveExecutor
from src.memory.scheduler import SchedulerManager
from src.memory.settlement_checker import SettlementChecker
from src.memory.live_guards import LiveGuard


# Database file path (relative to project root)
DB_PATH = str(Path(__file__).parent.parent / "data" / "gamba.db")


async def main():
    """
    Main application entry point.

    Loads configuration, initializes components, starts polling/scheduling loop,
    handles graceful shutdown on signals.
    """

    # Initialize config and logger
    try:
        config = get_config()
    except ConfigError as e:
        print(f"❌ Config Error: {e}", file=sys.stderr)
        return 1

    # Setup logging
    logger = setup_logger(config.mode.log_level)
    log = get_logger()

    scheduler_manager = None
    db_manager = None

    try:
        # Log startup
        log.info("gamba starting",
                 execution_mode=config.mode.execution,
                 model=config.mode.model,
                 timestamp=datetime.now().isoformat())

        # Verify config loaded successfully
        print(f"✅ Config loaded OK: {config.mode.execution} {config.mode.model}")

        # ===== INITIALIZE DATABASE =====
        log.info("initializing database", db_path=DB_PATH)
        db_manager = DatabaseManager(db_path=DB_PATH)
        await db_manager.initialize()
        log.info("database initialized")

        # ===== INITIALIZE DATA LAYER =====
        polymarket_client = PolymarketClient(config=config)
        news_client = NewsClient(config=config)
        trade_store = TradeStore(conn=db_manager.conn)
        reflection_store = ReflectionStore(conn=db_manager.conn)
        log.info("data layer initialized")

        # ===== INITIALIZE INTELLIGENCE LAYER =====
        openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
        if not openrouter_api_key:
            raise ConfigError("OPENROUTER_API_KEY not set in environment")
        model_client = OpenRouterClient(api_key=openrouter_api_key, config=config)
        prob_engine = ProbabilityEngine(model_client=model_client)
        reflection_engine = ReflectionEngine(model_client=model_client, trade_store=trade_store)
        log.info("intelligence layer initialized")

        # ===== INITIALIZE EXECUTION LAYER =====
        if config.mode.execution == "paper":
            executor = PaperExecutor(
                db_path=DB_PATH,
                initial_balance=config.trading.paper_starting_balance
            )
            log.info("paper executor initialized",
                     initial_balance=config.trading.paper_starting_balance)
        elif config.mode.execution == "live":
            # Live mode requires manual confirmation and validated env vars
            log.warning("LIVE MODE DETECTED - requires manual confirmation and guards")
            user_input = input(
                "⚠️  LIVE MODE: Type 'CONFIRM' to proceed with real trading: "
            )
            if user_input != "CONFIRM":
                log.error("live mode confirmation not provided")
                return 1

            polymarket_api_key = os.getenv("POLYMARKET_API_KEY")
            wallet_private_key = os.getenv("WALLET_PRIVATE_KEY")
            if not polymarket_api_key or not wallet_private_key:
                raise ConfigError("POLYMARKET_API_KEY and WALLET_PRIVATE_KEY required for live mode")

            # Verify live guards before initializing executor
            log.info("verifying live execution guards")
            try:
                live_guard = LiveGuard(
                    wallet_private_key=wallet_private_key,
                    api_key=polymarket_api_key,
                    min_wallet_balance=0.5,  # Minimum 0.5 ETH
                    max_open_positions=config.trading.max_open_positions,
                    max_position_pct=config.trading.max_position_pct,
                    max_position_abs=config.trading.max_position_abs,
                )
                await live_guard.validate_all()
                log.info("✅ all live guards passed - live mode enabled")
            except GuardError as e:
                log.error(f"❌ live guard failed: {e}")
                return 1

            executor = LiveExecutor(polymarket_api_key=polymarket_api_key, wallet_private_key=wallet_private_key)
            log.info("live executor initialized (REAL ORDERS)")
        else:
            raise ConfigError(f"Unknown execution mode: {config.mode.execution}")

        decision_engine = DecisionEngine(executor=executor, config=config)
        log.info("decision engine initialized")

        # ===== INITIALIZE SETTLEMENT CHECKER =====
        settlement_checker = SettlementChecker()
        log.info("settlement checker initialized")

        # ===== INITIALIZE AND START SCHEDULER =====
        log.info("initializing scheduler")
        scheduler_manager = SchedulerManager(
            polymarket_client=polymarket_client,
            news_client=news_client,
            prob_engine=prob_engine,
            decision_engine=decision_engine,
            reflection_engine=reflection_engine,
            executor=executor,
            trade_store=trade_store,
            reflection_store=reflection_store,
            settlement_checker=settlement_checker,
        )

        await scheduler_manager.start()
        log.info("scheduler started and all jobs registered",
                 jobs_count=len(scheduler_manager.get_jobs()))

        # ===== SETUP GRACEFUL SHUTDOWN =====
        stop_event = asyncio.Event()
        loop = asyncio.get_running_loop()

        def signal_handler(signum, frame):
            """Handle SIGINT/SIGTERM gracefully."""
            log.info("shutdown signal received", signum=signum)
            stop_event.set()

        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, signal_handler, sig, None)

        log.info("gamba initialized successfully, scheduler running")
        print("✅ Gamba running - press Ctrl+C to stop")

        # ===== MAIN EVENT LOOP =====
        await stop_event.wait()

        log.info("shutdown in progress")
        return 0

    except Exception as e:
        log.error("fatal error", error=str(e), exc_info=True)
        print(f"❌ Fatal Error: {e}", file=sys.stderr)
        return 2

    finally:
        # ===== CLEANUP =====
        try:
            if scheduler_manager and scheduler_manager.is_running():
                log.info("stopping scheduler")
                await scheduler_manager.stop()
            if db_manager:
                log.info("closing database connection")
                await db_manager.close()
            log.info("gamba shutdown complete")
        except Exception as e:
            log.error("error during shutdown", error=str(e))


if __name__ == "__main__":
    # Run async main
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
