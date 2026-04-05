# gamba Development Guidelines

**Last Updated**: 2026-03-28
**Status**: Milestone 0 ✅ COMPLETE — Project Scaffold, Docker, Config system, and unit tests all passing.
**Constitution Version**: v1.2.0 (Principle VII: Test-Driven Development enforced)

---

## 🎯 Development Method: STRICT Test-Driven Development (TDD)

### Mandatory Workflow (NON-NEGOTIABLE - Constitution Principle VII)

**Before writing ANY implementation code**, follow this sequence in every task:

1. **Test Fixtures First** — Create mock data in `tests/fixtures/`
   - Sample data matching real API responses
   - Database fixtures with known state
   - Configuration templates
   - Created BEFORE any implementation code

2. **Failing Tests (RED)** — Write test code that MUST fail
   - All test functions written BEFORE implementation exists
   - Run `pytest` to verify tests FAIL (RED state)
   - Tests define expected behavior
   - Example: `test_config_loads_from_yaml()` fails because no config.py exists yet

3. **Implementation (GREEN)** — Write minimum code to pass tests
   - Implement only what the failing tests require
   - No premature optimization
   - No extra features
   - Run `pytest` to verify tests PASS (GREEN state)

4. **Refactor (if needed)** — Improve code while maintaining GREEN state
   - Rename, extract functions, reduce complexity
   - NO behavioral changes
   - Tests remain passing throughout

### Commit Discipline (One Task Per Commit)

**Critical**: Test commits MUST precede implementation commits:
```bash
# CORRECT workflow:
git commit -m "test: add failing config loader tests (RED)"
# ... now write implementation ...
git commit -m "feat(config): implement config.py with get_config() singleton (GREEN)"

# WRONG workflow (VIOLATES TDD):
git commit -m "test+feat: add tests AND config.py in one commit"
# This is FORBIDDEN and will be rejected in code review
```

### Code Review Gate

Reviewers verify:
- ✅ Failing test commit exists
- ✅ Test fails before implementation (RED state confirmed)
- ✅ Implementation commit follows test commit
- ✅ All tests pass after implementation (GREEN state confirmed)
- ✅ No logic changes in refactor commits (GREEN maintained)

---

## 🏗️ Active Technologies

**Core Stack** (001-core-architecture):
- **Language**: Python 3.10+ (asyncio, pattern matching PEP 634)
- **HTTP**: aiohttp (async, connection pooling, exponential backoff)
- **Database**: SQLite + aiosqlite (async, local persistence, migrations)
- **Data Models**: Pydantic v2 (runtime validation, type safety)
- **Scheduling**: APScheduler (asyncio event loop, no overlaps)
- **LLM**: OpenRouter (cost-effective, config-driven model selection)
- **News**: Tavily (primary) + RSS fallback (graceful degradation)
- **Logging**: structlog (JSON structured logs)
- **Configuration**: PyYAML + python-dotenv (secrets via .env)
- **Testing**: pytest + pytest-asyncio (async test support, TDD)
- **Containerization**: Docker + docker-compose (dev/prod parity)

---

## 📋 Current Project Status

**Milestone 0**: ✅ COMPLETE
**Milestone 1**: ✅ COMPLETE — Database Layer, SQLite migrations, TradeStore & ReflectionStore
**Milestone 2**: ✅ COMPLETE — Data Layer (Polymarket client, News aggregation, caching)
**Milestone 3**: ✅ COMPLETE — Intelligence Layer (LLM integration, probability engine, reflection)
**Milestone 4**: 🔄 NOT STARTED — Decision Engine & Executors
**All other milestones**: ⏳ PENDING

**Last session completed**: M3 — Intelligence Layer (LLM, probability, reflection)
**Next task**: M4.0 — Create test fixtures and write failing tests for decision engine

### ✅ Specification Phase Complete

All design documents finalised in `/specs/001-core-architecture/`:
- **spec.md** (5 user stories, 15+ functional requirements)
- **plan.md** (technical context, constitution check ✅ PASS, effort 12-19 days)
- **research.md** (tech decisions, TDD + pytest-asyncio strategies)
- **data-model.md** (10 Pydantic models, SQLite schema with migrations)
- **contracts/** (4 adapter interfaces: base_executor, model_client, news_client, polymarket_client)
- **quickstart.md** (setup guide, 30-day burn-in plan)
- **tasks.md** (86 tasks across 8 milestones, TDD-structured)

### ✅ Milestone 0 Complete

**Completed**: Milestone 0 — Project Scaffold & Docker

All 19 M0 tasks completed (T001-T019) + 3 verification gates (V001-V003):
1. ✅ **T001-T003**: Test fixtures (config.yaml, .env, conftest.py)
2. ✅ **T004-T013**: Infrastructure (12 dirs, Docker, Makefile, requirements)
3. ✅ **T014**: Failing tests for config loader (RED)
4. ✅ **T015-T017**: Models, exceptions, logger setup
5. ✅ **T018**: Config implementation to pass tests (GREEN)
6. ✅ **T019**: Main.py stub with idle loop
7. ✅ **V001-V003**: All verification gates passed

### 📊 Progress

- **M0 Completion**: 1-2 days execution
- **Tests**: 3/3 config tests passing (GREEN) ✅
- **Docker**: Image builds, container runs with config healthy check ✅
- **Next**: M1 Database Layer (expected 1.5-2 days)

---

## ⚠️ Known Issues Fixed in M0

The following corrections were made during M0 implementation and must not be repeated in future milestones:

**1. MAKEFILE FORMAT**

The help target must always use the grep/awk pattern, never hardcoded echo statements. The exact required format is:

```makefile
.DEFAULT_GOAL := help

target: ## description
	command

help: ## show available commands
	@echo "Available commands:"
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS=":.*?## "}; {printf "  %-10s %s\n", $$1, $$2}'
```

**Important**: Makefile targets must always be indented with real TAB characters, never spaces.

**2. PYDANTIC PROTECTED NAMESPACE**

Any Pydantic model with fields that start with `model_` must include:

```python
from pydantic import ConfigDict

class YourModel(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    # ... existing fields unchanged
```

This was needed for the API config model due to `model_requests_per_hour` field. Without this, Pydantic v2 raises UserWarning about namespace conflicts.

**3. DOCKER IDLE LOOP**

`main.py` must hold the container alive with a signal-aware asyncio idle loop so the container does not exit 0 immediately after startup. The scheduler wiring comes in M6 — until then the idle loop is the placeholder.

Use `asyncio.Event()` with signal handlers:

```python
async def main():
    # ... config load and print ...

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop_event.set)

    log.info("waiting for scheduler (placeholder until M6)")
    await stop_event.wait()
```

---

## ✅ Confirmed Working — M0 Outputs

These files exist and are verified working. Do not recreate or overwrite them in future milestones unless a task explicitly says to modify them:

**src/**
- `core/config.py` ✅ — singleton `get_config()`, validates env vars, loads config.yaml + .env
- `core/models.py` ✅ — 20+ Pydantic v2 models, ConfigDict fix applied for protected namespaces
- `core/exceptions.py` ✅ — ConfigError, APIError, ParseError, ExecutorError, KillSwitchError
- `core/logger.py` ✅ — structlog JSON to stdout + /app/logs/bot.log
- `main.py` ✅ — async entry point, signal handlers, idle loop keepalive
- `__main__.py` ✅ — enables `python3 -m src` entry point

**tests/**
- `conftest.py` ✅ — temp_config, temp_env, mock_logger, event_loop fixtures with autouse reset_config
- `unit/test_config.py` ✅ — 3 tests passing (load YAML, missing env validation, singleton pattern)

**Infrastructure:**
- `Dockerfile` ✅ — python:3.10-slim, gcc, health check, CMD uses `python3 -m src`
- `docker-compose.yml` ✅ — gamba service, 3 volume mounts (logs, data, config read-only)
- `Makefile` ✅ — 6 targets (local, build, logs, test, shell, clean) with grep/awk help
- `requirements.txt` ✅ — 12 packages pinned (aiohttp, pydantic, structlog, pytest, etc.)
- `config.example.yaml` ✅ — full schema with Tavily + RSS block, all defaults documented
- `.env.example` ✅ — all keys documented with help comments
- `.gitignore` ✅ — data/, logs/, .env, config.yaml excluded

### ✅ Milestone 1 Complete

**Database Layer** — All 9 tasks + 2 gates complete. Do NOT modify these in future milestones:

**src/data/**
- `migrations/001_initial.sql` ✅ — 5 core tables (markets, trade_signals, daily_reflections, strategy_changelog, schema_version)
- `migrations/002_indexes_and_cache.sql` ✅ — Performance indexes + news_cache table
- `db.py` ✅ — DatabaseManager with async migration runner, get_db() context manager
- `trade_store.py` ✅ — TradeStore with save_signal/get_signal/mark_settled/get_daily_win_rate/get_daily_pnl (async-only)
- `reflection_store.py` ✅ — ReflectionStore with save/retrieve by date/get recent (async-only)

**tests/**
- `conftest.py` ✅ — **UPDATED** in_memory_sqlite async fixture (aiosqlite with migrations)
- `unit/test_trade_store.py` ✅ — 4 async tests passing (save/retrieve, settlement, win rate, daily P&L isolation)

**src/core/models.py** ✅ — **EXPANDED** DailyReflection with all fields (reasoning, confidence, raw_response, parameter_suggestion)

### ✅ Milestone 2 Complete

**Data Layer** — All 7 tasks + 2 gates complete. Do NOT modify these in future milestones:

**src/data/**
- `polymarket_client.py` ✅ — PolymarketClient with get_active_markets() applying all filters (category, volume, time filters)
- `rss_client.py` ✅ — RSSClient with search() returning NewsSnippets, parses RSS feeds
- `news_client.py` ✅ — NewsClient orchestrating Tavily + RSS with cache/fallback logic, budget tracking

**tests/**
- `unit/test_polymarket_client.py` ✅ — 2 async tests (filters applied correctly, API error on 500)
- `unit/test_news_client.py` ✅ — 3 async tests (Tavily budget, RSS fallback, cache TTL)

**test fixtures/**
- `sample_polymarket_response.json` ✅ — 15 markets (3 pass all filters, 12 fail various filters)
- `sample_tavily_response.json` ✅ — 5 Tavily API responses
- `sample_rss_feeds.json` ✅ — 5 RSS entries parsed

### ✅ Milestone 3 Complete

**Intelligence Layer** — All 5 tasks + 2 gates complete. Do NOT modify these in future milestones:

**src/intelligence/**
- `model_client.py` ✅ — ModelClient abstract base + OpenRouterClient with exponential backoff (3 retries: 1s, 2s, 4s)
- `probability_engine.py` ✅ — ProbabilityEngine with evaluate() validating probability ∈ [0, 1], graceful error handling
- `reflection_engine.py` ✅ — ReflectionEngine with reflect() producing DailyReflection, LLM-based reasoning with fallback

**tests/**
- `unit/test_probability_engine.py` ✅ — 5 async tests (valid parsing, malformed JSON, out-of-range, edge cases)
- `unit/test_reflection_engine.py` ✅ — 6 async tests (reflection generation, win rate, P&L, confidence, zero trades)

**test fixtures/**
- `sample_probability_response.json` ✅ — 14 LLM responses (valid, malformed, errors, edge cases)
- `sample_trade_history.json` ✅ — 10 historical trades for reflection testing

---

## 📍 Environment Facts

- **Project path**: `/home/kang/workspace/projects/playground/gamba`
- **Python**: 3.10 (matches Dockerfile base image)
- **Run locally**: `python3 -m src` (from project root)
- **Run tests**: `python3 -m pytest tests/ -v` (from project root)
- **PYTHONPATH**: Must be set to project root if running scripts directly
- **Docker service name**: `gamba`
- **DB path inside container**: `/app/data/gamba.db`
- **DB path locally**: `./data/gamba.db` (mounted from container)
- **Log path**: `./logs/bot.log` (mounted from container `/app/logs/bot.log`)
- **Config mounting**: `config.yaml` is mounted read-only into container — config changes only need a container restart, not a rebuild

---

## � Clarifications Resolved — Do Not Re-Ask

These items were clarified during M0-M3 implementation. Do not question them in M4+:

1. **DailyReflection model**: Expanded in place (no wrapper class). All 11 fields:
   - `date`, `trades_count`, `wins`, `losses`, `pnl`, `win_rate`, `recommendation`, `reasoning`, `confidence`, `raw_response`, `parameter_suggestion`
   - Date stored as ISO string (YYYY-MM-DD)
   - Confidence is Literal["low", "medium", "high"] (not float)

2. **Async compatibility**: All layers are async-only via DatabaseManager. No sync/async detection.
   - Tests use same async path as production code
   - No synchronous wrappers anywhere

3. **Budget reset**: NewsClient checks UTC midnight date on each search call.
   - Lazy reset (not rolling from first search)
   - Comparison: today's date vs date of last search

4. **Cache TTL**: 4 hours for news (not 30 minutes)
   - Implemented in NewsClient._query_cache

5. **HTTP Sessions**: Dependency injection pattern on all clients.
   - PolymarketClient, NewsClient, RSSClient all accept optional session in constructor
   - Create internally if None passed
   - Never hardcoded singleton sessions

6. **ModelClient error handling**: JSON and validation errors are logged but NOT retried.
   - This is correct per spec (permanent errors, not transient)
   - Only retries: 429, 500-599 (with exponential backoff)
   - No retries: 400, 401, 403, 404, JSON parse errors, probability out of range

7. **ReflectionEngine fallback**: Hardcoded recommendations when LLM unavailable.
   - Acceptable for M3 (production will have proper fallback strategy in M6+)

---

## ✅ M4 Entry Checklist — Read Before Starting

These conditions must ALL be met before M4 proceeds:

- [ ] `make test` is fully green (23 tests pass): ✅ CONFIRMED
- [ ] DailyReflection model has all 11 fields: ✅ CONFIRMED
- [ ] BaseExecutor abstract interface is NOT yet written (M4 creates it)
- [ ] decision_engine.py does NOT exist yet (M4 creates it)
- [ ] paper_executor.py does NOT exist yet (M4 creates it)
- [ ] live_executor.py does NOT exist yet (M4 creates it)
- [ ] The words "if paper" and "if live" must NEVER appear in decision_engine.py
  - All executor selection happens via dependency injection
  - DecisionEngine._executor is set at runtime, no conditionals on execution mode
- [ ] Kill switch logic lives ONLY in decision_engine.py (not in executors)
  - Checked BEFORE trade execution
  - Raises KillSwitchError if daily_loss_limit_pct breached
- [ ] live_executor.py is a STUB in M4 — NotImplementedError on all methods
  - Methods: execute_trade, check_balance, get_position, liquidate
  - Phase 2 will implement real API calls

---

## �🏛️ Architecture & Constraints (Constitution Principles)

### Strict 4-Layer Architecture
```
src/
├── core/              # Shared models, config, exceptions
├── data/              # SQLite, trade_store, reflection_store (Data Layer)
├── intelligence/      # LLM, probability engine, reflection engine (Intelligence Layer)
├── decision_execution/ # DecisionEngine, BaseExecutor, PaperExecutor, LiveExecutor
└── memory/            # APScheduler jobs, orchestration (Memory Layer)
```

**Boundary Rules**:
- decision_execution imports from intelligence + data + core (but NOT vice versa)
- intelligence imports from data + core (but NOT from decision_execution)
- Cross-layer coupling forbidden

### Critical Code Patterns

1. **Executor Pattern (NO if/else branching)**:
   ```python
   # CORRECT: Dependency injection
   class DecisionEngine:
       def __init__(self, executor: BaseExecutor):
           self.executor = executor  # Never knows if it's Paper or Live

   # WRONG: Conditional branching
   if execution_mode == "paper":
       trades.append(...)
   elif execution_mode == "live":
       orders.submit(...)
   # ❌ Forbidden in DecisionEngine
   ```

2. **Async-First (No Blocking I/O)**:
   ```python
   # CORRECT:
   async def get_markets():
       async with aiohttp.ClientSession() as session:
           return await session.get(...)

   # WRONG:
   def get_markets():
       return requests.get(...)  # ❌ Blocks event loop
   ```

3. **Type Safety (Pydantic Models)**:
   ```python
   # CORRECT: Pydantic models cross layer boundaries
   async def evaluate(market: Market, news: list[NewsSnippet]) -> ProbabilityEstimate:
       ...

   # WRONG: Raw dicts
   def evaluate(market: dict, news: list[dict]) -> dict:  # ❌ No validation
       ...
   ```

4. **Config-Driven (Zero Magic Numbers)**:
   ```python
   # CORRECT: All tuning in config.yaml
   gap_threshold = config.trading.gap_threshold  # e.g., 0.10

   # WRONG: Hardcoded
   if probability - market_price > 0.1:  # ❌ Magic number
       trade()
   ```

5. **Kill Switch Enforcement**:
   ```python
   # In DecisionEngine.decide():
   if today_loss_pct >= config.risk.daily_loss_limit_pct:
       raise KillSwitchError("Daily loss limit breached. Manual restart required.")
   ```

---

## 🧪 Testing Commands

```bash
# Run all tests
make test

# Run specific test file
pytest tests/unit/test_config.py -v

# Run with coverage
pytest tests/ --cov=src --cov-report=html

# Watch mode (TDD workflow)
pytest tests/unit/test_config.py -v --tb=short -x

# Fixture inspection
pytest --fixtures tests/
```

---

## 📝 File Paths & Conventions

### Source Code Structure
- **Models**: `src/core/models.py` (Pydantic v2)
- **Config**: `src/core/config.py` (loads config.yaml + .env)
- **Exceptions**: `src/core/exceptions.py`
- **Logger**: `src/core/logger.py`
- **Database**: `src/data/db.py`, `src/data/trade_store.py`, `src/data/reflection_store.py`
- **Clients**: `src/data/polymarket_client.py`, `src/data/news_client.py`, `src/data/rss_client.py`
- **LLM**: `src/intelligence/model_client.py`, `src/intelligence/probability_engine.py`
- **Reflection**: `src/intelligence/reflection_engine.py`
- **Decision**: `src/decision_execution/decision_engine.py`
- **Executors**: `src/decision_execution/base_executor.py`, `src/decision_execution/paper_executor.py`, `src/decision_execution/live_executor.py`
- **Jobs**: `src/memory/jobs.py` (poll_cycle, daily_reflection, check_settlement)
- **Scheduler**: `src/memory/scheduler.py`
- **CLI**: `src/cli/cli.py`, `src/cli/reports.py`

### Test Structure
- **Fixtures**: `tests/fixtures/` (sample data created BEFORE tests written)
- **Unit Tests**: `tests/unit/test_*.py` (layer-isolated, mocked dependencies)
- **Integration Tests**: `tests/integration/test_*.py` (multiple layers, orchestrated)
- **Contract Tests**: `tests/contract/test_*_contract.py` (adapter interface compliance)

### Configuration
- **Config Template**: `config.example.yaml`
- **Env Template**: `.env.example`
- **Migrate .env**: `cp .env.example .env` and populate with real secrets
- **Migrations**: `src/data/migrations/001_initial.sql`, `002_indexes_and_cache.sql`

---

## 🚀 Make Targets (CLI Entry Point)

```bash
make build    # docker-compose up --build -d
make run      # docker-compose up (foreground)
make logs     # docker-compose logs -f
make test     # pytest tests/ -v
make shell    # docker-compose exec gamba bash
make clean    # docker-compose down + rmi + remove volumes
make help     # show all targets
```

---

## 📌 Milestone 0 Quick Reference

**Goal**: Project scaffold, Docker, config system, first failing tests

### Tasks (TDD-ordered):
- [ ] T001-T003: Test fixtures (config, env, conftest)
- [ ] T004-T013: Infrastructure (folders, requirements, Docker, Makefile)
- [ ] T014: Failing tests for config loading (RED)
- [ ] T015-T017: Models, exceptions, logger (setup, still RED tests)
- [ ] T018: Config implementation (GREEN - tests pass)
- [ ] T019: Main.py stub (integration check)
- [ ] V001-V003: Verification (manual checks)

### Verification Gates (must all pass):
- ✅ `python3 ./src/main.py` outputs "Config loaded OK"
- ✅ `make build` succeeds, `docker-compose ps` shows gamba running
- ✅ `make test` shows all config tests passing (GREEN)

**Duration**: 1-2 days
**Parallelizable**: T004-T013 can develop in parallel (different files)
**Next Milestone**: M1 (Database) can start after T019 verification

---

## 🔍 Code Style Guidelines

- **Python 3.10+** conventions (PEP 484, 586, 613)
- **Type hints** on ALL functions (no exceptions)
- **Async/await** for all I/O (never synchronous)
- **Max 40 lines per function** (strict limit, split longer ones)
- **Docstrings**: Brief descriptions on public functions, explain why (not what)
- **Error handling**: Try/except wrapped around external calls; log then continue
- **Logging**: Use structlog (JSON to stdout + file)
- **Naming**: snake_case for functions/variables, PascalCase for classes

---

## ✅ Constitution Compliance Checklist

Before commit, verify:
- [ ] **I. 4-layer architecture**: No cross-layer coupling
- [ ] **II. Executor pattern**: No if/else branching on execution mode in DecisionEngine
- [ ] **III. External adapters**: All third-party API calls behind adapter classes
- [ ] **IV. Async-first**: All I/O async (aiohttp, aiosqlite, asyncio)
- [ ] **V. Type safety**: Pydantic models on all cross-layer data, type hints everywhere
- [ ] **VI. Code simplicity**: <40 lines/function, all magic numbers in config.yaml
- [ ] **VII. Test-Driven**: Failing test predates implementation; commit separately
- [ ] **VIII. Paper mode**: Default execution: "paper" unless explicitly toggled
- [ ] **IX. Kill switch**: daily_loss_limit_pct enforced pre-trade
- [ ] **X. Docker**: Containerized from start (dev/prod parity)
- [ ] **XI. Makefile**: Single CLI entry point with health check

---

## 🔗 Related Documents

- **Specification**: `/specs/001-core-architecture/spec.md`
- **Plan**: `/specs/001-core-architecture/plan.md`
- **Research**: `/specs/001-core-architecture/research.md`
- **Data Model**: `/specs/001-core-architecture/data-model.md`
- **Contracts**: `/specs/001-core-architecture/contracts/`
- **Tasks**: `/specs/001-core-architecture/tasks.md` (86 tasks, 8 milestones, TDD-ordered)
- **Constitution**: `/.specify/memory/constitution.md` (v1.2.0, 11 NON-NEGOTIABLE principles)

---

## 🎓 TDD Learning Resources (Quick Reference)

1. **Red**: Write test that describes desired behavior → run → FAIL
2. **Green**: Write minimum code to make test pass → run → PASS
3. **Refactor**: Improve implementation while keeping test passing → run → PASS
4. **Repeat**: Move to next test, never break green state

**Example from M0**:
```python
# RED: test fails (config.py doesn't exist yet)
def test_config_loads_from_yaml():
    config = get_config()
    assert config.mode.execution == "paper"
# pytest → FAIL ❌

# GREEN: implement minimum to pass
# src/core/config.py
def get_config():
    return Config.from_yaml("config.yaml")

# pytest → PASS ✅

# REFACTOR: improve error handling, add validation
# (keep test passing throughout)
```

---

<!-- MANUAL ADDITIONS START -->

**Enforced TDD Note**: All 86 tasks follow Red-Green-Refactor cycle. Test commits MUST precede implementation commits. This is a NON-NEGOTIABLE project standard enforced in code review.

**Next Steps**: Begin with Milestone 0 Task 0.1. Create `tests/fixtures/sample_config.yaml` (test data BEFORE any implementation).

<!-- MANUAL ADDITIONS END -->

