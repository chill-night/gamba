# Implementation Plan: Core Architecture & Tech Stack

**Branch**: `001-core-architecture` | **Date**: 2026-03-27 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `/specs/001-core-architecture/spec.md`

**Note**: This document results from the `/speckit.plan` command. Phases: Phase 0 (research.md) completed; Phase 1 (design documents) in progress.

## Summary

Build production-ready Polymarket trading bot foundation with strict 4-layer architecture, async-first async I/O via Python 3.10+ asyncio, SQLite persistence, and comprehensive test coverage via pytest-asyncio with test-first commitment. Core deliverable: bootstrapped container with health checks, configuration management, LLM integration for signal generation, paper trading executor with kill-switch enforcement, and APScheduler-based polling/reflection jobs.

## Technical Context

**Language/Version**: Python 3.10+ (asyncio, pattern matching PEP 634)
**Primary Dependencies**: aiohttp (HTTP), aiosqlite (database), Pydantic v2 (data models), APScheduler (scheduling), structlog (logging)
**Storage**: SQLite3 (local persistence, volume-mounted, migrations versioned)
**Testing**: pytest + pytest-asyncio (async test support), mocked adapters, layer isolation, TDD enforcement (test fixtures first, fixtures before implementation)
**Target Platform**: Linux server (Docker containerized, health checks on main process)
**Project Type**: CLI tool / scheduled daemon (trading bot with async polling + daily reflection)
**Performance Goals**: <2s poll cycle per market (10 markets concurrent), <100ms trade decision, sub-second kill-switch enforcement
**Constraints**: Zero magic numbers in code (all config in config.yaml), <40 lines per function, async throughout (no blocking I/O), paper-first (30-day burn-in gate before live upgrade)
**Scale/Scope**: Single-process daemon (no sharding), ~5 open positions typical, SQLite supports 1000+ trades, configuration-driven (no hardcoded policies)
**TDD Requirement**: Test fixtures in `tests/fixtures/` created BEFORE implementation; pytest-asyncio mocks all external adapters (ModelClient, NewsClient, PolymarketClient); Red-Green-Refactor workflow mandatory per Constitution Principle VII (NO EXCEPTIONS)

## Constitution Check

*GATE: All 11 NON-NEGOTIABLE principles aligned. ✅ PASS (re-checked 2026-03-27)*

| Principle | Status | Evidence |
|-----------|--------|----------|
| I. Strict 4-layer Architecture | ✅ | src/ structure: data/, intelligence/, decision_execution/, memory/; layer boundary enforcement in imports |
| II. Executor Pattern (Dependency Injection) | ✅ | BaseExecutor abstract class, PaperExecutor/LiveExecutor implementations; no "if paper"/"if live" in decision engine |
| III. External Adapters | ✅ | ModelClient, NewsClient, PolymarketClient (contracts/ specifies interface + error handling) |
| IV. Async-First Design | ✅ | All I/O via aiohttp, aiosqlite, asyncio; no sync blocking calls; APScheduler asyncio event loop |
| V. Type Safety & Pydantic | ✅ | Type hints on all functions; Pydantic v2 models for cross-layer data; structured data validation |
| VI. Code Simplicity | ✅ | Max 40 lines/function enforced in review; zero magic numbers (config.yaml only); single responsibility |
| VII. Test-Driven Development (NEW) | ✅ | **Mandatory**: test fixtures (tests/fixtures/) created BEFORE implementation code; pytest-asyncio (async test support); Red-Green-Refactor per milestone; failing test must predate implementation (code review gate) |
| VIII. Paper Mode Default | ✅ | execution_mode: "paper" unless explicitly set; paper_starting_balance in config (default: $1000) |
| IX. Kill Switch | ✅ | daily_loss_limit_pct enforced pre-trade; trade rejected with KillSwitchError if breached; manual restart required |
| X. Docker Containerization | ✅ | Dockerfile + docker-compose.yaml; identical dev/prod; health check on main process |
| XI. Makefile + Health Check | ✅ | Single CLI: `make run`, `make build`, `make test`, `make logs`, `make shell`; health endpoint checks process |

## Project Structure

### Documentation (this feature)

```text
specs/001-core-architecture/
├── plan.md              # This file (/speckit.plan command output)
├── spec.md              # Feature specification (5 user stories, 15+ requirements)
├── research.md          # Phase 0 output (/speckit.plan command) - tech decisions + rationale
├── data-model.md        # Phase 1 output (/speckit.plan command) - Pydantic v2 models + SQLite schema
├── contracts/           # Phase 1 output (/speckit.plan command) - adapter interface specs
│   ├── base_executor.md
│   ├── model_client.md
│   ├── news_client.md
│   └── polymarket_client.md
├── quickstart.md        # Phase 1 output (/speckit.plan command) - setup guide + 30-day burn-in plan
└── tasks.md             # Phase 2 output (/speckit.tasks command) - 68 implementation tasks across 8 milestones
```

### Source Code (repository root)

```text
gamba/
├── .git/                          # Git repository
├── .github/
│   ├── agents/
│   │   └── copilot-instructions.md # AI agent context (Python 3.10+, asyncio, pytest-asyncio stack)
│   └── prompts/
│       └── speckit.plan.prompt.md # (External workflow prompts)
│
├── .specify/                      # Speckit workflow automation
│   ├── memory/
│   │   ├── constitution.md        # Project governance (11 NON-NEGOTIABLE principles, v1.2.0)
│   │   └── agent-context.md       # Agent state (updated by update-agent-context.sh)
│   └── scripts/bash/              # Workflow scripts
│       ├── setup-plan.sh
│       ├── update-agent-context.sh
│       └── ... (other speckit tooling)
│
├── src/                           # Main application (strict 4-layer architecture)
│   ├── __main__.py               # Entry point: asyncio.run(main())
│   ├── main.py                   # async def main() — startup, scheduler, shutdown
│   │
│   ├── core/                     # Core shared models & config
│   │   ├── __init__.py
│   │   ├── config.py             # TradingConfig, SchedulerConfig (Pydantic v2, loaded from config.yaml + .env)
│   │   ├── models.py             # Market, TradeSignal, DailyReflection, StrategyChange, NewsSnippet, ProbabilityEstimate, ExecutionResult
│   │   ├── exceptions.py         # KillSwitchError, ValidationError, AdapterError (custom exceptions)
│   │   └── logger.py             # structlog setup (JSON to stdout + file)
│   │
│   ├── data/                     # Data Layer (SQLite persistence)
│   │   ├── __init__.py
│   │   ├── db.py                 # Connection pool, migration runner, transaction management
│   │   ├── trade_store.py        # TradeStore: CRUD for markets, trade_signals, daily_reflections, strategy_changelog
│   │   └── migrations/           # Numbered SQL migrations
│   │       ├── 001_initial.sql   # Base schema: markets, trade_signals, daily_reflections, strategy_changelog, schema_version
│   │       └── 002_indexes.sql   # Performance: indexed columns, cached news table
│   │
│   ├── intelligence/             # Intelligence Layer (LLM, news, market analysis)
│   │   ├── __init__.py
│   │   ├── model_client.py       # ModelClient: OpenRouter adapter (exponential backoff, rate limit handling)
│   │   ├── news_client.py        # NewsClient: Tavily (primary) + RSS fallback with budget tracking
│   │   ├── probability_engine.py # ProbabilityEngine: orchestrates LLM + coerce output validation
│   │   ├── reflection_engine.py  # ReflectionEngine: analyzes past trades, generates recommendation
│   │   └── polymarket_client.py  # PolymarketClient: REST adapter (gamma-api.polymarket.com market filtering)
│   │
│   ├── decision_execution/       # Decision + Execution Layer (risk, position sizing, order placement)
│   │   ├── __init__.py
│   │   ├── base_executor.py      # BaseExecutor: abstract interface (execute_trade, get_balance, check_settlement)
│   │   ├── paper_executor.py     # PaperExecutor: simulates balance, PnL tracking, no real orders
│   │   ├── live_executor.py      # LiveExecutor: stub (Phase 2 - real order placement, settlement)
│   │   ├── decision_engine.py    # DecisionEngine: gap logic, position sizing, kill-switch check (dependency-injected executor)
│   │   └── position_sizing.py    # Position size formula (P&L breakeven calc, max % / abs constraints)
│   │
│   ├── memory/                   # Memory Layer (scheduling, logging, state persistence)
│   │   ├── __init__.py
│   │   ├── scheduler.py          # APScheduler initialization (asyncio event loop, job definitions)
│   │   ├── jobs.py               # poll_markets(), daily_reflection(), check_settlement() (async job definitions)
│   │   └── migrations/           # Database migration files (already listed in data/)
│   │
│   └── cli/                      # CLI interface (reporting, diagnostics)
│       ├── __init__.py
│       ├── cli.py                # Typer CLI (report, export, diagnostic commands)
│       └── report_formatter.py   # TabularData formatting (wins, losses, daily PnL)
│
├── tests/                        # Test suite (pytest + pytest-asyncio, TDD mandatory)
│   ├── __init__.py
│   ├── conftest.py               # Shared pytest fixtures (mock adapters, test database, event loop)
│   ├── fixtures/                 # **TDD: test data MUST be created here BEFORE implementation** (no implementation without fixture)
│   │   ├── __init__.py
│   │   ├── markets.py            # Fixture: sample Market data, market responses
│   │   ├── signals.py            # Fixture: TradeSignal setup, probability estimates, execution results
│   │   ├── reflections.py        # Fixture: DailyReflection, StrategyChange samples
│   │   ├── trades.py             # Fixture: historical trade data for PnL calculation
│   │   ├── adapters.py           # Fixture: mocked ModelClient, NewsClient, PolymarketClient
│   │   └── config.py             # Fixture: test TradingConfig, SchedulerConfig overrides
│   │
│   ├── unit/                     # Unit tests (layer-isolated, no external services)
│   │   ├── test_config.py        # TradingConfig loading, validation
│   │   ├── test_models.py        # Pydantic model validation
│   │   ├── test_position_sizing.py # Position calculation formulas
│   │   ├── test_probability_engine.py # LLM response validation, edge cases (out-of-range, malformed JSON)
│   │   ├── test_reflection_engine.py # Win rate calculation, recommendation logic
│   │   ├── test_decision_engine.py # Gap threshold, position sizing, kill switch
│   │   ├── test_paper_executor.py # Balance update, PnL tracking (no real orders)
│   │   └── test_exceptions.py    # KillSwitchError, ValidationError handling
│   │
│   ├── integration/              # Integration tests (layer interactions, mocked external services)
│   │   ├── test_trade_signal_pipeline.py # Market fetch → LLM signal → trade decision → paper execution
│   │   ├── test_settlement_flow.py # check_settlement workflow (P&L calculation for all 4 outcomes: YES_NO_YES, etc.)
│   │   ├── test_daily_reflection.py # Jobs: daily reflection job execution, recommendation generation
│   │   ├── test_scheduler.py    # APScheduler: job scheduling, no overlaps, timing validation
│   │   └── test_cli_reports.py   # CLI: report generation from database, export formats
│   │
│   ├── contract/                 # Contract tests (adapter interface compliance)
│   │   ├── test_model_client_contract.py # ModelClient fulfills contract (exponential backoff, rate limit handling)
│   │   ├── test_news_client_contract.py # NewsClient: Tavily primary, RSS fallback on budget exhausted
│   │   ├── test_polymarket_client_contract.py # PolymarketClient: market filtering, REST adapter
│   │   └── test_executor_contract.py # Executor interface: execute_trade, get_balance, check_settlement
│   │
│   └── async/                    # Async-specific tests (concurrency, event loop behavior)
│       ├── test_concurrent_trades.py # Multiple trades without race conditions
│       ├── test_db_concurrency.py # aiosqlite concurrent query handling
│       └── test_event_loop_integration.py # asyncio.TaskGroup, job wir ing verification
│
├── config.yaml                   # Application configuration (loads at startup, overridable via .env)
├── .env.example                  # Example environment variables (secrets template)
├── .env                          # Actual environment (NEVER committed; .env.example is template)
│
├── Dockerfile                    # Production container image (Python 3.10 slim, health check)
├── docker-compose.yaml           # Local dev orchestration (gamba service + volume mounts)
│
├── Makefile                      # Single CLI entry point (run, build, test, logs, shell, help)
├── requirements.txt              # Python dependencies (pip install -r requirements.txt)
├── requirements-dev.txt          # Dev-only packages (pytest, pytest-asyncio, etc.)
│
├── logs/                         # Application logs (created at runtime, volume-mounted)
├── README.md                     # Project overview, quick start, Phase 2 roadmap
├── .gitignore
└── .github/workflows/            # CI/CD (git push triggers tests) — future Phase 2
```

**Structure Decision**: Single-process Python asyncio daemon (Option 1 variant: specialized layer subdirs). No frontend/backend split (not needed for this feature). Layer isolation via import boundaries: decision_execution imports from both intelligence + data but NOT vice versa; intelligence imports only from core + data; jobs orchestrate top-level but each layer is independently testable.



## Complexity Tracking

> No constitution violations requiring justification. All 11 NON-NEGOTIABLE principles are satisfied.

| Area | Status | Note |
|------|--------|------|
| Architecture Layers | ✅ | 4 layers (data, intelligence, decision+execution, memory) strictly isolated; imports flow only downward |
| Executor Pattern | ✅ | BaseExecutor + PaperExecutor/LiveExecutor (no "if paper"/"if live" in decision engine) |
| Testability | ✅ | Each layer independently testable; mocked adapters; pytest-asyncio for async tests |
| Async-First | ✅ | aiohttp + aiosqlite throughout; no synchronous I/O; APScheduler asyncio event loop |
| TDD Enforcement | ✅ | Test fixtures in tests/fixtures/ created before implementation; Red-Green-Refactor per milestone; pytest-asyncio supports all async tests |
| Configuration | ✅ | Zero magic numbers in code; all tuning in config.yaml; secrets via .env |

---

## Phase 0: Research (Status: ✅ COMPLETE)

**Output**: [research.md](research.md) (3200+ words)

Technology decisions finalized and justified:
- Python 3.10+ + asyncio (stdlib, ecosystem, async-native)
- Pydantic v2 (validation, type hints, JSON serialization)
- aiohttp (async HTTP, connection pooling, backoff logic)
- aiosqlite (async SQLite, non-blocking queries)
- APScheduler (asyncio integration, multi-job scheduling)
- OpenRouter (cost-effective LLM aggregation, config-driven model selection)
- Tavily + RSS fallback (news aggregation with graceful degradation)
- structlog (structured logging, JSON output)
- Docker + Makefile (containerization, simplified CLI)

---

## Phase 1: Design (Status: 🔄 IN PROGRESS)

**Outputs**: [data-model.md](data-model.md) | [contracts/](contracts/) | [quickstart.md](quickstart.md)

### 1a. Data Model (✅ READY)
- [data-model.md](data-model.md): 10 Pydantic v2 models, SQLite schema (5 tables), migrations (001_initial.sql, 002_indexes.sql)
- Key entities: Market, TradeSignal, DailyReflection, StrategyChange, NewsSnippet, ProbabilityEstimate, ExecutionResult, Config, ModelResponse

### 1b. Adapter Contracts (✅ READY)
- [base_executor.md](contracts/base_executor.md): Abstract BaseExecutor interface (execute_trade, get_balance, get_open_positions, check_settlement)
- [model_client.md](contracts/model_client.md): OpenRouter adapter + exponential backoff (1s, 2s, 4s retries on 429)
- [news_client.md](contracts/news_client.md): Tavily + RSS orchestrator with budget tracking (4-hour cache, fallback activation)
- [polymarket_client.md](contracts/polymarket_client.md): Polymarket REST adapter (market filtering, phase 2 trading endpoints placeholder)

### 1c. Quick Start (✅ READY)
- [quickstart.md](quickstart.md): 10-step setup, local Docker build verification, 30-day burn-in plan (200+ trades, >40% win rate on settled trades before phase 2 upgrade)

---

## Effort Estimate

**Total Duration**: 12-19 days (TDD adds 3-5 days upfront, reduces debugging time)

**Breakdown** (by Phase 2 milestone from tasks.md):
- M0 Setup (core structure, Makefile): 1-2 days
- M1 Database (schema, migrations, TradeStore): 1.5-2 days
- M2 Data (clients, news fallback): 1.5-2 days
- M3 Intelligence (ModelClient, validation, ReflectionEngine): 2-2.5 days
- M4 Decision+Executor (BaseExecutor, PaperExecutor, kill switch): 2.5-3 days
- M5 Settlement (check_settlement P&L calculation): 0.75-1 day
- M6 Full Loop (orchestration, APScheduler wiring): 1.5-2 days
- M7 Reports (CLI, export): 0.75-1 day
- M8 Hardening (integration tests, Phase 2 gate): 1.5-2 days

**TDD Overhead**: +3-5 days (fixtures + test writing); offset by reduced debugging and regression prevention.

---

## Next Steps

1. **Phase 0 Complete** ✅ Research document finalized
2. **Phase 1 In Progress** 🔄 Design artifacts ready for /speckit.tasks
3. **Phase 2 Pending** ⏳ `/speckit.tasks` will generate 68 implementation tasks (8 milestones with test-first structure)
4. **Phase 3 Pending** ⏳ `/speckit.implement` will execute tasks incrementally with TDD validation

---

**Document Version**: 1.0
**Last Updated**: 2026-03-27
**Author**: /speckit.plan workflow
**Status**: Phase 1 Ready for Task Generation
