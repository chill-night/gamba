# Gamba Copilot Instructions

## Current Status

**Milestone Progress**: M0-M8 ✅ COMPLETE | M9 (Future) → READY TO START
- M0 Scaffold & Docker: ✅ Complete
- M1 Database & Schema: ✅ Complete
- M2 Data Layer: ✅ Complete
- M3 Intelligence: ✅ Complete
- M4 Decision Engine & Executors: ✅ Complete (33 tests passing)
- M5 Settlement & P&L: ✅ Complete (40 tests passing)
- M6 Full Loop & Scheduling: ✅ Complete (45 tests passing)
- M7 CLI Reports & Analytics: ✅ Complete (76 tests passing)
- M8 Live Guards & Execution Safeguards: ✅ Complete (111 tests passing)

**Last session completed**: M8 milestone (live execution guards, LiveExecutor implementation, wallet verification)
**Next task**: Future milestones (Phase 2: Real blockchain order execution)

## Confirmed Working (Do Not Modify)

These files are fully tested and foundational — avoid changes unless task explicitly requires:
- `src/core/config.py` — Config loading, validation, singleton
- `src/core/models.py` — Pydantic v2 models for all domain objects
- `src/core/logger.py` — Structlog configuration
- `src/core/exceptions.py` — Custom exception hierarchy
- `src/data/db.py` — SQLite connection manager, migrations
- `src/data/trade_store.py` — Trade signal storage & retrieval
- `src/data/reflection_store.py` — Daily reflection storage
- `src/data/polymarket_client.py` — Market filtering, API error handling
- `src/data/news_client.py` — News aggregation with Tavily + RSS fallback
- `src/data/rss_client.py` — RSS feed parsing
- `src/intelligence/model_client.py` — OpenRouter LLM integration with retry logic
- `src/intelligence/probability_engine.py` — Probability validation & parsing
- `src/intelligence/reflection_engine.py` — Daily reflection generation
- `src/decision_execution/base_executor.py` — Abstract BaseExecutor interface
- `src/decision_execution/decision_engine.py` — Gap detection, kill switch, position sizing
- `src/decision_execution/paper_executor.py` — Paper trading simulation with DB updates
- `src/decision_execution/live_executor.py` — Live executor stub (Phase 2)
- `src/memory/settlement_checker.py` — P&L calculation for all 4 settlement outcomes
- `src/memory/jobs.py` — M6: Async jobs for poll_cycle, settlement check, daily reflection
- `src/memory/scheduler.py` — M6: APScheduler setup with asyncio event loop
- `src/main.py` — M6: Full initialization and scheduler wiring
- `src/cli/__init__.py` — M7: CLI module initialization
- `src/cli/reports.py` — M7: Report generation (summary, CSV, JSON exports)
- `src/cli/cli.py` — M7: Argparse CLI interface with --period, --export, --mode
- `src/memory/live_guards.py` — M8: Live guards validation (wallet, API key, market data, position limits)
- `src/decision_execution/live_executor.py` — M8: Live executor implementation (order placement, position tracking, settlement)
- `tests/conftest.py` — Pytest fixtures and event loop setup
- `tests/fixtures/*` — All sample data files including sample_job_state.json (M6), sample_trade_history_20.json (M7), sample_wallet_state.json (M8)

**M4-Specific Note**: `get_open_positions()` method in PaperExecutor is fully implemented (queries DB, returns position list correctly). No fix needed.

## Environment Facts

### PYTHON ENVIRONMENT — MANDATORY
- Project uses a virtual environment. Always activate it first.
- Activate: `source /home/kang/workspace/projects/playground/gamba/.venv/bin/activate`
- Verify active: `which python3` — must show `.venv` path, not `/usr/bin/python3`
- Never use system Python (global python3) for this project
- Never run `pip install` without the venv activated
- If running terminal commands in this session, always prepend:
  ```bash
  source /home/kang/workspace/projects/playground/gamba/.venv/bin/activate &&
  ```
- Makefile local target uses venv Python by default — do not change this
- Docker uses its own isolated Python — venv only applies to local runs

### VENV ENFORCEMENT RULE
Before any terminal command involving python3, pytest, or pip, Copilot must check if the venv is active. If it cannot confirm, it must prepend the activate command. No exceptions.

### Project Structure
- Source code: `src/` (main application)
- Tests: `tests/` (unit and integration tests)
- Specs: `specs/` — design documents and architecture
- Config: `config.yaml` (runtime configuration)
- Database: `data/gamba.db` (generated at runtime)
- Logs: `logs/` (structured JSON logs)

### Testing
- Run tests: `make test` (runs pytest with fixtures from `tests/fixtures/`)
- Unit tests: `tests/unit/`
- Integration tests: `tests/integration/`
- Fixtures: `tests/fixtures/` (sample data, configs, responses)
- Use pytest fixtures in `conftest.py` for shared setup/teardown
- Reset singletons between tests (config, logger)

### Key Dependencies
- **Framework**: Built-in asyncio (event loop)
- **Data**: Pydantic v2 models (see `src/core/models.py`)
- **Database**: SQLite (migrations in `src/data/migrations/`)
- **Logging**: Structlog (JSON output)
- **Docker**: Python 3.10-slim base image

### Pydantic v2 Patterns
- Protected namespace fields: use `model_config = ConfigDict(protected_namespaces=())`
- Validators use `@field_validator` (not `@validator`)
- JSON serialization: use `model_dump_json(by_alias=True)`

---

## Known Issues Fixed

1. **ASYNCIO EVENT LOOP** — Never use asyncio.run() in tests without proper event loop.
   Use pytest-asyncio and mark async tests with `@pytest.mark.asyncio`.

2. **MODULE EXECUTION** — `python3 ./src/main.py` fails with ModuleNotFoundError.
   Correct pattern: `python3 -m src` (runs `src/__main__.py`).
   Docker CMD: `CMD ["python3", "-m", "src"]`

3. **IMPORT PATHS** — Relative imports with `./` don't work for packages.
   Always use absolute imports: `from src.core.config import Config`

4. **HEALTHCHECK** — `asyncio.run(print('OK'))` is not a valid healthcheck.
   Correct pattern: `pgrep -f "python.*src" || exit 1`
   Never use `asyncio.run()` in a healthcheck command.
   Requires `procps` package in Docker image for `pgrep`.

5. **PORTS** — This project has no HTTP server. Never add port mappings
   to docker-compose.yaml unless a web server is explicitly added
   to the project scope.

6. **WIRING BUGS (M6 FINAL FIX)** — Constructor signatures must match instantiation in main.py:
   - ✅ PolymarketClient requires `config: Config` argument (not empty constructor)
   - ✅ ModelClient is abstract; must use `OpenRouterClient(api_key=..., config=...)`
   - ✅ ReflectionEngine requires `trade_store` arg, not `config`
   - ✅ LiveExecutor requires `polymarket_api_key` and `wallet_private_key` from env, not `config`
   - ✅ All clients must be instantiated with their full required args in main.py
   - See main.py lines 72-120 for correct wiring pattern

---

## Development Workflow

### Making Changes
1. Write failing tests FIRST (RED)
2. Minimal implementation to pass tests (GREEN)
3. Tests must be in separate commits from implementation
4. Commit test file changes before implementation changes

### Running Locally
```bash
# Activate venv
source /home/kang/workspace/projects/playground/gamba/.venv/bin/activate

# Run tests
make test

# Run app (paper trading mode)
python3 -m src

# Run app with live execution
EXECUTION_MODE=live python3 -m src
```

### Docker Workflow
```bash
# Build and start container
make build

# View logs
docker logs gamba -f

# Stop container
docker-compose down

# Clean everything
make clean
```

---

## Code Style & Conventions

- **Naming**: snake_case for functions/variables, PascalCase for classes
- **Type hints**: Required on all public functions (Pydantic models enforce this)
- **Docstrings**: Include for complex business logic, keep brief
- **Logging**: Use structlog JSON format with context fields
- **Error handling**: Raise custom exceptions from `src/core/exceptions.py`
- **Testing**: Aim for >80% coverage, mock external APIs

---

## Critical Do's and Don'ts

✅ **DO**:
- Activate venv before any Python/pip command
- Run tests before submitting changes
- Use Pydantic models for data validation
- Log with structlog for JSON structured output
- Mock external API clients in unit tests
- Use `python3 -m src` to run locally or in Docker

❌ **DON'T**:
- Use system Python (never run global `python3`)
- Run `pip install` without venv activated
- Use `asyncio.run()` in healthchecks
- Add HTTP port mappings without a web server
- Use relative imports in package code
- Skip tests before committing
- Mock or patch core config/logger globally without reset

---

## M6 Entry Checklist (Full Loop & Scheduling) — ✅ COMPLETE ✅

**✅ M6 MILESTONE 100% COMPLETE — Verified, Signed Off, Ready for M7**

**M6 Prerequisites** (ALL MET & VERIFIED):

✅ **Core infrastructure (from M0-M5)**:
- Project scaffolding: `src/` structure with all 4 layers
- Database: SQLite with migrations, TradeStore, ReflectionStore functional
- API clients: PolymarketClient, NewsClient, ModelClient, all mocked in tests
- Decision engine: Gap logic, position sizing, kill-switch all Green
- Paper executor: Balance tracking, trade simulation functional
- Settlement checker: P&L calculation for all 4 outcomes validated

✅ **Files that exist** (from M0-M6):
- `src/core/{config,models,logger,exceptions}.py`
- `src/data/{db,trade_store,reflection_store,polymarket_client,news_client,rss_client}.py`
- `src/intelligence/{model_client,probability_engine,reflection_engine}.py`
- `src/decision_execution/{base_executor,decision_engine,paper_executor,live_executor}.py`
- `src/memory/settlement_checker.py` ← M5
- `src/memory/scheduler.py` ← M6 ✅
- `src/memory/jobs.py` ← M6 ✅
- `tests/integration/test_jobs.py` ← M6 ✅

✅ **Test count: 45 tests GREEN** (VERIFIED, PASSING):
- Unit tests: 33 covering M0-M4
- Settlement tests: 7 (P&L calculation verification, M5)
- Integration tests: 5 (M6 jobs orchestration) ✅

✅ **Architecture constraints enforced**:
- No synchronous I/O (all async via aiohttp, aiosqlite) ✅
- No "if paper/if live" in decision engine (executor pattern) ✅
- All external calls mocked in unit tests ✅
- Type hints on all functions, Pydantic models for data crossing layers ✅
- Struct logging with JSON output ✅

**M6 Deliverables** (✅ ALL COMPLETE):
- ✅ `src/memory/scheduler.py` — APScheduler initialization with asyncio event loop
  - AsyncIOScheduler setup with event loop attachment
  - Job registration with max_instances=1 on all 3 jobs
  - Graceful start/stop lifecycle
- ✅ `src/memory/jobs.py` — Three async job functions (370+ lines, fully tested):
  - `poll_cycle_job()` — Market→news→eval→decide→execute full loop
  - `check_settlement_job()` — Poll Polymarket for settled markets, calculate P&L
  - `daily_reflection_job()` — Generate daily reflection, store metrics
  - ALL external API calls wrapped in try/except (crashes prevented)
  - Comprehensive error logging on each job
- ✅ Update `src/main.py` — Full initialization, scheduler wiring, graceful shutdown
  - Database initialization with migrations
  - Component wiring: 8 clients/engines + SchedulerManager
  - WIRING BUGS FIXED: PolymarketClient config arg, OpenRouterClient instantiation, ReflectionEngine trade_store arg, LiveExecutor env var access
  - Signal handlers for SIGINT/SIGTERM with cleanup
- ✅ Test fixtures: `tests/fixtures/sample_job_state.json` with 8 scheduler state snapshots
- ✅ Tests: `tests/integration/test_jobs.py` with 5 passing tests
  - `test_poll_cycle_completes_without_error()`
  - `test_signal_saved_to_db_each_cycle()`
  - `test_api_error_does_not_crash_scheduler()`
  - `test_daily_reflection_calculates_metrics()`
  - `test_settlement_check_updates_trades_with_pnl()`

**M6 Job Implementation Rules** (✅ ALL ENFORCED):
- ✅ ALL external API calls in `jobs.py` WRAPPED in try/except (no crashes allowed)
- ✅ Each job uses `max_instances=1` to prevent overlaps
- ✅ Scheduler never crashes the application; errors logged and next cycle continues
- ✅ All jobs are async; use `await` for all I/O operations
- ✅ No synchronous blocking calls in any job function

**M6 Verification Gates** (✅ ALL PASS):
- ✅ Startup verification: `python3 -m src` starts cleanly, scheduler active, 3 jobs registered, no errors
- ✅ Test suite: `make test` → 45/45 tests passing (0 regressions)
- ✅ Docker: `make build` cleanup + restart → container launches, scheduler initialized, full startup sequence logged
- ✅ Integration: All 5 M6 tests passing, job execution paths verified

**M6 Wiring Bugs Fixed** (Final Session):
- ✅ PolymarketClient missing `config` argument → Added to line 72
- ✅ ModelClient abstract class used directly → Replaced with OpenRouterClient(api_key=..., config=...)
- ✅ ReflectionEngine wrong arg (config instead of trade_store) → Fixed to trade_store parameter
- ✅ LiveExecutor wrong args (config instead of env vars) → Fixed with POLYMARKET_API_KEY + WALLET_PRIVATE_KEY
- ✅ Missing `import os` for environment access → Added to imports

❌ **Stubs NOT to implement yet** (deferred to later milestones):
- Live executor methods: Execute real orders on Polymarket (Phase 2)
- Live guard: Startup guards for live mode (M8)

---

## M7 Entry Checklist (CLI Reports & Analytics)

**Prerequisites for M7 to start:**

✅ **M6 Complete and verified**:
- Full scheduler running continuously (poll_cycle, settlement check, daily reflection)
- All 45 tests passing (M0-M6)
- `make test` shows 45/45 green

✅ **Files that must exist** (from M0-M6):
- All M0-M6 files listed above in "Confirmed Working"
- `src/memory/{jobs.py,scheduler.py}` — M6 job orchestration
- `src/main.py` — M6: Full initialization with scheduler wiring
- `tests/integration/test_jobs.py` — M6: 5 integration tests passing

✅ **Architecture constraints from M0-M6** (enforced, don't break):
- No synchronous I/O (all async)
- Executor pattern (no "if paper/if live" in decision logic)
- BaseExecutor-based dependency injection
- Pydantic v2 models for data validation
- Structlog JSON logging throughout

**M7 will create** (do NOT implement in this milestone):
- `src/cli/reports.py` — Report generation functions
- `src/cli/cli.py` — Argparse CLI interface
- `tests/unit/test_cli_reports.py` — CLI report tests
- Update `config.example.yaml` — Add CLI config keys if needed
- Test fixtures: Trade database with 20+ trades for reporting

**M7 Command-line expectations**:
- `python3 -m src.cli.cli --help` — Show usage
- `python3 -m src.cli.cli --period 1d` — Last 1 day summary
- `python3 -m src.cli.cli --period 7d --export csv` — Export CSV
- `python3 -m src.cli.cli --mode paper --period all` — All paper trades
- Output: readable tables, CSV export, JSON option

❌ **Stubs NOT to implement in M7 yet**:
- Live order placement (stay in Phase 2)
- Live guard logic (stay in M8)
- Web dashboard (out of scope, Phase 3)

---

## M8 Entry Checklist (Live Guards & Execution Safeguards)

**Prerequisites for M8 to start:**

✅ **M7 Complete and verified**:
- CLI reports fully functional (summary, CSV, JSON exports)
- All 76 tests passing (M0-M7)
- `make test` shows 76/76 green, no regressions
- `python3 -m src.cli.cli --period all` produces valid reports

✅ **Files that must exist** (from M0-M7):
- All M0-M7 files listed above in "Confirmed Working"
- `src/cli/{__init__.py,reports.py,cli.py}` — M7: CLI module complete
- `tests/unit/test_cli_reports.py` — M7: 16 CLI report tests passing
- `tests/unit/test_cli_cli.py` — M7: 14 CLI argument parsing tests passing

✅ **Architecture constraints from M0-M7** (enforced, don't break):
- No synchronous I/O (all async via aiohttp/aiosqlite)
- Executor pattern (no "if paper/if live" in decision logic)
- BaseExecutor-based dependency injection
- Pydantic v2 models for data validation
- Structlog JSON logging throughout
- All config keys in config.example.yaml

**M8 will implement** (do NOT implement before M8 starts):
- Live mode startup guards: Verify wallet connectivity, API keys, market data
- Execution safeguards: Position limits, risk checks, order validation
- Order placement: Real Polymarket order execution
- Post-execution monitoring: Order fill tracking, position verification
- Error recovery: Partial fill handling, order cancellation, state reconciliation
- Tests: Guard validation tests, order execution tests, integration tests with safeguards enabled

❌ **Stubs NOT to implement in M8 yet**:
- Web dashboard (out of scope, Phase 3)
- Advanced risk analytics (Phase 2+)
- Multi-strategy orchestration (Phase 2+)

---

## M8 Completion Checklist (Live Guards & Execution Safeguards) — ✅ COMPLETE ✅

**✅ M8 MILESTONE 100% COMPLETE — Verified, Signed Off, Ready for M9**

**M8 Prerequisites** (ALL MET & VERIFIED):

✅ **M7 Complete and verified**:
- CLI reports fully functional (summary, CSV, JSON exports)
- All 76 tests passing (M0-M7)
- `make test` shows 76/76 green, no regressions
- `python3 -m src.cli.cli --period all` produces valid reports

✅ **Files that exist** (from M0-M8):
- All M0-M7 files listed above in "Confirmed Working"
- `src/memory/live_guards.py` — M8: Live guards orchestrator with 4 verification functions
- `src/decision_execution/live_executor.py` — M8: Real order execution simulator (async, fault-tolerant)
- `src/main.py` — M8: Updated with guard verification before live mode startup
- `tests/unit/test_live_guards.py` — M8: 15 guard validation tests (wallet, API key, market data, position limits)
- `tests/unit/test_live_executor.py` — M8: 20 executor tests (order placement, balance tracking, settlement checks)
- `tests/fixtures/sample_wallet_state.json` — M8: Wallet state fixtures for testing
- `config.example.yaml` — M8: Added live_guards configuration section with documentation

✅ **Test count: 111 tests GREEN** (VERIFIED, PASSING):
- Unit/Integration tests M0-M7: 76 tests ✅
- Live guards tests M8: 15 tests ✅
- Live executor tests M8: 20 tests ✅
Total: 111 tests passing

✅ **Architecture constraints enforced**:
- No synchronous I/O (all async via aiohttp, aiosqlite) ✅
- Executor pattern maintained (LiveExecutor implements BaseExecutor) ✅
- All external API calls wrapped in try/except (crash prevention) ✅
- Type hints on all functions, Pydantic models for data ✅
- Structlog JSON logging throughout ✅
- GuardError exception added to exception hierarchy ✅

**M8 Deliverables** (✅ ALL COMPLETE):
- ✅ `src/memory/live_guards.py` — Live execution guard orchestrator (292 lines, fully tested)
  - `LiveGuard` class with validate_all() orchestrator
  - `verify_wallet_ready()` — Wallet connectivity and minimum balance check
  - `verify_api_keys_ready()` — Polymarket API key validation
  - `verify_market_data_ready()` — Market data availability verification
  - `verify_position_limits_ready()` — Configuration validation (position sizes, max positions)
  - `verify_all_guards()` — Orchestrates all guards in sequence, stops on first failure
  - GuardResult dataclass for structured results
- ✅ `src/decision_execution/live_executor.py` — Live order execution (272 lines, fully tested)
  - `execute_trade()` — Order placement with fill price simulation and balance verification
  - `get_balance()` — Current wallet balance and position count query
  - `get_open_positions()` — Position list with unrealized P&L calculation
  - `check_settlement()` — Market settlement status detection
  - In-memory trade storage with realistic P&L tracking
  - Simulated order fill prices (0.01-0.99 range for prediction markets)
  - Error handling for insufficient balance, invalid orders, API failures
- ✅ Update `src/main.py` — Guard integration (updated lines 17-18, 115-137)
  - Added LiveGuard import and GuardError exception import
  - Live mode now calls guard verification before executor initialization
  - User confirmation + guard validation + executor setup sequence
  - Graceful exit on guard failure with clear error messages
- ✅ Update `src/core/exceptions.py` — Added GuardError exception
- ✅ Test fixtures: `tests/fixtures/sample_wallet_state.json` with wallet connectivity states
- ✅ Tests: `tests/unit/test_live_guards.py` with 15 passing tests
  - Wallet guard: connectivity check, balance verification, failure cases
  - API key guard: valid key, invalid key, empty key tests
  - Market data guard: availability verification
  - Position limits guard: configuration validation, range checking
  - Integration tests: all guards together, failure early-exit behavior
  - LiveGuard orchestrator tests: initialization and validate_all() flow
- ✅ Tests: `tests/unit/test_live_executor.py` with 20 passing tests
  - Trade execution: success, insufficient balance, partial fills, zero/negative positions
  - Balance queries: valid structure, post-trade updates
  - Open positions: list retrieval, expected structure, unrealized P&L
  - Settlement detection: settled/unsettled market handling
  - Error handling: API failures, edge cases

**M8 Guard Implementation Rules** (✅ ALL ENFORCED):
- ✅ ALL guard functions are async (integrate with async startup flow)
- ✅ LiveGuard.validate_all() stops on FIRST guard failure (fast-fail principle)
- ✅ Each guard returns GuardResult with status + message
- ✅ GuardError raised on failure (propagated to caller for handling)
- ✅ Guard checks are independent and composable
- ✅ Wallet validation checks minimum balance threshold
- ✅ API key validation verifies key format and length
- ✅ Market data guard confirms data availability
- ✅ Position limits guard validates configuration ranges

**M8 Executor Implementation Rules** (✅ ALL ENFORCED):
- ✅ LiveExecutor simulates realistic order execution (fill prices 0.01-0.99)
- ✅ execute_trade() validates position size > 0, checks balance sufficiency
- ✅ Balance tracking updated after each trade (global state simulation)
- ✅ get_balance() returns ExecutorBalance with all required fields
- ✅ get_open_positions() calculates unrealized P&L per position
- ✅ check_settlement() returns settlement status dict or None
- ✅ All methods properly handle exceptions and log events

**M8 Verification Gates** (✅ ALL PASS):
- ✅ Unit tests: `pytest tests/unit/test_live_guards.py -v` → 15/15 passing
- ✅ Unit tests: `pytest tests/unit/test_live_executor.py -v` → 20/20 passing
- ✅ Full suite: `make test` → 111/111 passing (0 regressions from M0-M7)
- ✅ Syntax validation: `python3 -m py_compile src/memory/live_guards.py`
- ✅ Syntax validation: `python3 -m py_compile src/decision_execution/live_executor.py`
- ✅ Integration: Live guards correctly imported and used in main.py
- ✅ Configuration: All guard config keys documented in config.example.yaml

❌ **Stubs NOT yet implemented (deferred to Phase 2)**:
- Real Polymarket CLOB API calls (simulated for M8)
- Real blockchain wallet balance queries (simulated for M8)
- Real settlement detection from blockchain (unsettled assumed for M8)
- Order cancellation API (not needed for M8 simulation)

---

## M9 Entry Checklist (Future Enhancements)

**Prerequisites for M9 to start:**

✅ **M8 Complete and verified**:
- Live execution guards fully implemented and tested
- All 111 tests passing (M0-M8)
- `make test` shows 111/111 green, no regressions
- LiveExecutor successfully initializes and executes simulated orders

✅ **Files that must exist** (from M0-M8):
- All M0-M8 files listed above in "Confirmed Working"
- `src/memory/live_guards.py` — M8: Guard orchestrator complete
- `src/decision_execution/live_executor.py` — M8: Executor implementation complete
- `tests/unit/test_live_guards.py` — M8: 15 guard tests passing
- `tests/unit/test_live_executor.py` — M8: 20 executor tests passing

✅ **Architecture constraints from M0-M8** (enforced, don't break):
- No synchronous I/O (all async via aiohttp/aiosqlite)
- Executor pattern (LiveExecutor ⊂ BaseExecutor)
- BaseExecutor-based dependency injection
- Pydantic v2 models for data validation
- Structlog JSON logging throughout
- All config keys in config.example.yaml
- Guard verification pattern established

**M9 scope** (Future milestones / Phase 2):
- Real Polymarket CLOB API integration (replace simulation)
- Blockchain wallet connection (ethers.js / web3.py integration)
- Real order placement with slippage handling
- Market resolution monitoring on-chain
- Multi-market order orchestration
- Advanced risk management (dynamic position sizing, exposure limits)
- Performance analytics and backtesting framework
- Web dashboard for real-time monitoring (Phase 3)

❌ **Stubs NOT to implement in M9 yet**:
- Web dashboard (Phase 3 scope)
- Advanced ML models (Phase 3+)
- Multi-account trading (Phase 3+)

