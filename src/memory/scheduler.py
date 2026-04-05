"""
APScheduler configuration and job orchestration for M6 full loop.

Manages async scheduler lifecycle:
- Initialize AsyncIOScheduler with asyncio event loop
- Register 3 polling jobs with max_instances=1 (prevent overlaps)
- Start/stop scheduler gracefully
- Handle errors without crashing application

Jobs are registered with intervals:
- poll_cycle_job: every N minutes (configurable via config.scheduling.poll_interval_minutes)
- check_settlement_job: every N minutes (configurable)
- daily_reflection_job: once daily at specific time (configurable)
"""

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime, timezone
from typing import Optional

from src.core.config import get_config
from src.core.logger import get_logger
from src.data.polymarket_client import PolymarketClient
from src.data.news_client import NewsClient
from src.data.trade_store import TradeStore
from src.data.reflection_store import ReflectionStore
from src.intelligence.probability_engine import ProbabilityEngine
from src.intelligence.reflection_engine import ReflectionEngine
from src.decision_execution.decision_engine import DecisionEngine
from src.decision_execution.base_executor import BaseExecutor
from src.memory.settlement_checker import SettlementChecker
from src.memory.jobs import poll_cycle_job, check_settlement_job, daily_reflection_job

log = get_logger()


class SchedulerManager:
    """
    Manages APScheduler lifecycle and job registration.

    Handles:
    - Scheduler initialization with asyncio event loop
    - Job scheduling with configurable intervals from config.yaml
    - Error handling (scheduler continues on job failures)
    - Graceful start/stop
    """

    def __init__(
        self,
        polymarket_client: PolymarketClient,
        news_client: NewsClient,
        prob_engine: ProbabilityEngine,
        decision_engine: DecisionEngine,
        reflection_engine: ReflectionEngine,
        executor: BaseExecutor,
        trade_store: TradeStore,
        reflection_store: ReflectionStore,
        settlement_checker: SettlementChecker,
    ):
        """
        Initialize scheduler manager with all dependencies.

        Args:
            polymarket_client: Polymarket API client
            news_client: News aggregation client
            prob_engine: LLM probability evaluation engine
            decision_engine: Trade decision engine
            reflection_engine: Daily reflection generation engine
            executor: Trade executor (PaperExecutor or LiveExecutor)
            trade_store: Trade signal storage
            reflection_store: Daily reflection storage
            settlement_checker: P&L calculation for settled trades
        """
        self.scheduler = AsyncIOScheduler()
        self.polymarket_client = polymarket_client
        self.news_client = news_client
        self.prob_engine = prob_engine
        self.decision_engine = decision_engine
        self.reflection_engine = reflection_engine
        self.executor = executor
        self.trade_store = trade_store
        self.reflection_store = reflection_store
        self.settlement_checker = settlement_checker
        self.config = get_config()

    async def start(self) -> None:
        """
        Start scheduler and register all polling jobs.

        Registers:
        1. poll_cycle_job — full trading loop (configurable interval)
        2. check_settlement_job — settlement checking (configurable interval)
        3. daily_reflection_job — daily reflection (at configured time)

        Each job:
        - Runs async
        - max_instances=1 (prevents overlaps if job takes longer than interval)
        - Errors logged but don't crash scheduler
        """
        self.scheduler.start()
        log.info("scheduler started", timestamp=datetime.now(timezone.utc).isoformat())

        # ===== Register poll_cycle_job =====
        poll_interval = self.config.scheduling.poll_interval_minutes
        self.scheduler.add_job(
            poll_cycle_job,
            IntervalTrigger(minutes=poll_interval),
            id="poll_cycle",
            max_instances=1,
            args=[
                self.polymarket_client,
                self.news_client,
                self.prob_engine,
                self.decision_engine,
                self.executor,
                self.trade_store,
            ],
            misfire_grace_time=30,
            coalesce=True,
        )
        log.info(
            "poll_cycle_job registered",
            interval_minutes=poll_interval,
            max_instances=1
        )

        # ===== Register check_settlement_job =====
        settlement_interval = self.config.scheduling.poll_interval_minutes  # Same as poll for now
        self.scheduler.add_job(
            check_settlement_job,
            IntervalTrigger(minutes=settlement_interval),
            id="check_settlement",
            max_instances=1,
            args=[
                self.polymarket_client,
                self.trade_store,
                self.settlement_checker,
            ],
            misfire_grace_time=30,
            coalesce=True,
        )
        log.info(
            "check_settlement_job registered",
            interval_minutes=settlement_interval,
            max_instances=1
        )

        # ===== Register daily_reflection_job =====
        # Parse reflection_time from config (format: "HH:MM", e.g., "23:00")
        reflection_time_str = self.config.scheduling.reflection_time
        try:
            hour, minute = map(int, reflection_time_str.split(":"))
            self.scheduler.add_job(
                daily_reflection_job,
                CronTrigger(hour=hour, minute=minute),
                id="daily_reflection",
                max_instances=1,
                args=[
                    self.reflection_engine,
                    self.trade_store,
                    self.reflection_store,
                ],
                misfire_grace_time=300,  # 5 min grace for missed daily job
                coalesce=True,
            )
            log.info(
                "daily_reflection_job registered",
                time=reflection_time_str,
                max_instances=1
            )
        except ValueError:
            log.error(
                "invalid reflection_time format in config",
                value=reflection_time_str,
                expected_format="HH:MM"
            )
            # Don't crash - continue with poll jobs only
            pass

    async def stop(self) -> None:
        """
        Stop scheduler gracefully.

        Cancels pending jobs and shuts down event loop.
        """
        if self.scheduler.running:
            self.scheduler.shutdown(wait=True)
            log.info("scheduler stopped", timestamp=datetime.now(timezone.utc).isoformat())

    def is_running(self) -> bool:
        """Check if scheduler is currently running."""
        return self.scheduler.running

    def get_jobs(self) -> list:
        """Get list of scheduled jobs."""
        return self.scheduler.get_jobs()
