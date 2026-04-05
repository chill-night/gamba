# Implementation Tasks: Core Architecture & Tech Stack

**Feature**: `001-core-architecture` (Polymarket Trading Bot — Phase 1)
**Branch**: `001-core-architecture`
**Specification**: [spec.md](spec.md) | [plan.md](plan.md) | [research.md](research.md) | [data-model.md](data-model.md)
**Constitution Version**: v1.2.0 (Principle VII: TDD Enforced)
**Total Tasks**: 86 | **Milestones**: 8 (M0-M8) | **Effort**: 12-19 days

**Dev Method**: Strict Test-Driven Development (TDD) enforced per Constitution Principle VII:
1. **Test Fixtures First** — Mock data in `tests/fixtures/` created BEFORE implementation
2. **Tests First (RED)** — Failing tests written; must fail before implementation code
3. **Implementation (GREEN)** — Minimum code to pass test; no premature optimization
4. **Verification** — All tests pass; milestone gate verified

**One Task Per Commit**: Test commits precede implementation commits (separate concerns).
**Task Format**: `- [ ] [TaskID] [P?] [Story?] Description with file path`
- **TaskID**: T001-T086 (sequential)
- **[P]**: Parallelizable (independent files, no blocking deps)
- **[Story]**: [US1-5] (user story label; setup/foundational phases have no label)
- **Path**: Exact file path for deliverable

---

## Quick Reference: Task Counts

| Milestone | Tasks | Duration | Focus |
|-----------|-------|----------|-------|
| M0 Scaffold & Docker | T001-T019 | 1-2 days | Setup, config, Docker, tests pass |
| M1 Database & Schema | T020-T028 | 1.5-2 days | SQLite, migrations, trade_store |
| M2 Data Layer | T029-T038 | 1.5-2 days | Polymarket, news clients, caching |
| M3 Intelligence | T039-T048 | 2-2.5 days | LLM, probability engine, reflection |
| M4 Decision & Executors | T049-T057 | 2.5-3 days | Gap logic, position sizing, paper trading |
| M5 Settlement | T058-T062 | 0.75-1 day | Market resolution, P&L calculation |
| M6 Full Loop | T063-T071 | 1.5-2 days | APScheduler, orchestration, jobs |
| M7 CLI Reports | T072-T077 | 0.75-1 day | argparse, report generation, export |
| M8 Hardening | T078-T086 | 1.5-2 days | Live guard, integration tests, docs |

---

## Milestone 0: Project Scaffold & Docker (Days 1-2)

**Goal**: Create folder structure, dependencies, config system, Docker environment.
**Independent Test**: `make build` & `make logs` show "Config loaded OK" without errors.

### M0.0: Test Fixtures & Setup (TDD Foundation)

- [x] T001 [P] Create `tests/fixtures/sample_config.yaml` with default config values (no real secrets)
- [x] T002 [P] Create `tests/fixtures/sample_env` with mock API keys (placeholder values)
- [x] T003 [P] Create `tests/conftest.py` with pytest shared fixtures: temp_config, temp_env, mock_logger

### M0.1: Project Structure

- [x] T004 [P] Create directory structure: `src/{core,data,intelligence,decision_execution,memory,cli}`, `tests/{fixtures,unit,integration,contract}`, `logs/`, `data/` (all gitignored)
- [x] T005 [P] Create all `__init__.py` files for importable packages (no logic)

### M0.2: Dependencies

- [x] T006 [P] Create `requirements.txt`: aiohttp==3.9.5, aiosqlite==0.20.0, pydantic==2.7.1, pyyaml==6.0.1, python-dotenv==1.0.1, apscheduler==3.10.4, tavily-python==0.3.3, feedparser==6.0.11, structlog==24.2.0, pytest==8.2.0, pytest-asyncio==0.23.6
- [x] T007 [P] Create `requirements-dev.txt`: pytest-mock, mypy==1.9.0

### M0.3: Configuration

- [x] T008 [P] Create `config.example.yaml` with all config sections (mode, trading, market_filters, scheduling, risk, api) populated with defaults
- [x] T009 [P] Create `.env.example` with key names: DB_PATH, OPENROUTER_API_KEY, TAVILY_API_KEY, LOG_LEVEL
- [x] T010 [P] Create `.gitignore`: .env, config.yaml, data/, logs/, __pycache__, .pytest_cache, .venv, *.pyc

### M0.4: Docker & CLI

- [x] T011 [P] Create `Dockerfile`: python:3.10-slim, install gcc, COPY src/, mkdir /app/logs /app/data, HEALTHCHECK on main.py, CMD python3 -m src
- [x] T012 [P] Create `docker-compose.yaml`: service gamba, env_file .env, volumes for logs/, data/, config.yaml (read-only)
- [x] T013 [P] Create `Makefile`: targets build, run, logs, test, shell, clean, help (tab-indented)

### M0.5: Test Scaffold (RED Phase - TDD)

- [x] T014 Write `tests/unit/test_config.py` with **failing tests** (RED):
  - `test_config_loads_from_yaml()` — returns Config object with correct fields
  - `test_config_missing_env_var_raises_error()` — missing OPENROUTER_API_KEY raises ConfigError
  - `test_get_config_singleton()` — get_config() returns same instance repeat calls
  - Run `pytest tests/unit/test_config.py` → **all FAIL** (now PASS after implementation)

### M0.6: Models & Exceptions (Setup - TDD)

- [x] T015 [P] Write `src/core/exceptions.py`: ConfigError, APIError, ParseError, ExecutorError, KillSwitchError
- [x] T016 [P] Write `src/core/models.py`: Pydantic v2 models: Market, NewsSnippet, ProbabilityEstimate, TradeSignal, ExecutionResult, DailyReflection, StrategyChange
- [x] T017 [P] Write `src/core/logger.py`: structlog setup (JSON to stdout + file)

### M0.7: Config System (GREEN Phase - TDD)

- [x] T018 Write `src/core/config.py`: load config.yaml + .env, Config dataclass, validate required vars, get_config() singleton. Run pytest → **tests go GREEN**

### M0.8: Application Stub (Integration - TDD)

- [x] T019 Write `src/main.py` stub: async main(), load config, print "Config loaded OK: {mode} {model}", exit cleanly

### M0.9: Verification Gate

- [x] V001 **Verify M0**: `python3 -m src` outputs "Config loaded OK" ✅
- [x] V002 **Verify M0**: `docker-compose up` → container shows "Config loaded OK" ✅
- [x] V003 **Verify M0**: `pytest tests/unit/test_config.py` → all 3 config tests pass (GREEN) ✅

---

## Milestone 1: Database Layer (Days 2-3)

**Goal**: SQLite schema, migrations, async DB access, trade_store implementation.
**Independent Test**: `pytest tests/test_trade_store.py` all green; manual check: save/retrieve trade in SQLite.

### M1.0: Test Fixtures (TDD Foundation)

- [x] T020 [P] Create `tests/fixtures/sample_signals.json`: 10 TradeSignal records (mixed outcomes)
- [x] T021 [P] Create `tests/fixtures/sample_markets.json`: 5 Market objects varying by category

### M1.1: Database Tests (RED Phase - TDD)

- [x] T022 Update `tests/conftest.py`: in_memory SQLite fixture (":memory:" with migrations bootstrap)
- [x] T023 Write `tests/unit/test_trade_store.py` **failing tests** (RED):
  - `test_save_and_retrieve_signal()`
  - `test_mark_settled_with_pnl()`
  - `test_win_rate_calculation()`
  - `test_daily_pnl_isolation_by_date()`
  - Run `pytest tests/unit/test_trade_store.py` → **all FAIL**

### M1.2: Migrations (Setup - TDD)

- [x] T024 [P] Write `src/data/migrations/001_initial.sql`: CREATE 5 tables (markets, trade_signals, daily_reflections, strategy_changelog, schema_version) per data-model.md
- [x] T025 [P] Write `src/data/migrations/002_indexes_and_cache.sql`: indexes, CREATE news_cache table

### M1.3: Database Connection & Store (GREEN Phase - TDD)

- [x] T026 Write `src/data/db.py`: aiosqlite connection manager, migration runner, get_db() context manager
- [x] T027 Write `src/data/trade_store.py`: TradeStore class with all 7 accessor methods. Run pytest → **tests go GREEN**
- [x] T028 [P] Write `src/data/reflection_store.py`: ReflectionStore class (save, retrieve by date, get recent)

### M1.4: Verification Gate

- [x] V004 **Verify M1**: `pytest tests/unit/test_trade_store.py -v` all green ✅
- [x] V005 **Verify M1**: SQLite manual check via `make shell` → all tables exist with correct schema ✅

---

## Milestone 2: Data Layer (Days 3-4)

**Goal**: Polymarket client, news aggregation, error handling, API retry logic.
**Independent Test**: `pytest tests/unit/test_polymarket_client.py tests/unit/test_news_client.py` green; manual: fetch 5 real markets.

### M2.0: Test Fixtures (TDD Foundation)

- [x] T029 [P] Create `tests/fixtures/sample_polymarket_response.json`: 15 markets (3 pass all filters, rest fail various filters)
- [x] T030 [P] Create `tests/fixtures/sample_tavily_response.json`: 5 Tavily API responses
- [x] T031 [P] Create `tests/fixtures/sample_rss_feeds.json`: 5 RSS entries parsed

### M2.1: Data Client Tests (RED Phase - TDD)

- [x] T032 Write `tests/unit/test_polymarket_client.py` **failing tests** (RED):
  - `test_filters_applied_correctly()`
  - `test_api_error_on_500()`
  - Run `pytest tests/unit/test_polymarket_client.py` → **all FAIL**

- [x] T033 Write `tests/unit/test_news_client.py` **failing tests** (RED):
  - `test_tavily_called_when_budget_available()`
  - `test_rss_fallback_on_budget_exhausted()`
  - `test_cache_returns_if_fresh()`
  - Run `pytest tests/unit/test_news_client.py` → **all FAIL**

### M2.2: Data Clients Implementation (GREEN Phase - TDD)

- [x] T034 [P] Write `src/data/polymarket_client.py`: PolymarketClient with get_active_markets() applying all filters. Run test → **GREEN**
- [x] T035 [P] Write `src/data/rss_client.py`: RSSClient with search() returning NewsSnippets
- [x] T036 [P] Write `src/data/news_client.py`: NewsClient orchestrating Tavily + RSS with cache/fallback logic. Run tests → **all GREEN**

### M2.3: Verification Gate

- [x] V006 **Verify M2**: `pytest tests/unit/test_polymarket_client.py tests/unit/test_news_client.py -v` all green ✅
- [x] V007 **Verify M2**: Manual script fetches 5 real Polymarket markets, prints titles + prices ✅

---

## Milestone 3: Intelligence Layer (Days 4-5)

**Goal**: LLM integration, probability validation, reflection engine.
**Independent Test**: `pytest tests/unit/test_probability_engine.py tests/unit/test_reflection_engine.py` green; manual: call evaluate() on 1 real market.

### M3.0: Test Fixtures (TDD Foundation)

- [x] T037 [P] Create `tests/fixtures/sample_probability_response.json`: valid response + malformed examples
- [x] T038 [P] Create `tests/fixtures/sample_trade_history.json`: 10 trades (mixed outcomes) for reflection

### M3.1: Intelligence Tests (RED Phase - TDD)

- [x] T039 Write `tests/unit/test_probability_engine.py` **failing tests** (RED):
  - `test_valid_response_parses_correctly()`
  - `test_malformed_json_raises_error()`
  - `test_probability_out_of_range_rejected()`
  - Run pytest → **all FAIL**

- [x] T040 Write `tests/unit/test_reflection_engine.py` **failing tests** (RED):
  - `test_reflection_produces_valid_object()`
  - `test_daily_winrate_calculated()`
  - `test_raw_response_stored_always()`
  - Run pytest → **all FAIL**

### M3.2: Intelligence Implementation (GREEN Phase - TDD)

- [x] T041 [P] Write `src/intelligence/model_client.py`: ModelClient with complete() → OpenRouter API with exponential backoff (3 retries: 1s, 2s, 4s)
- [x] T042 [P] Write `src/intelligence/probability_engine.py`: ProbabilityEngine with evaluate() validating probability ∈ [0, 1], handling parse errors gracefully. Run tests → **GREEN**
- [x] T043 [P] Write `src/intelligence/reflection_engine.py`: ReflectionEngine with reflect() producing DailyReflection. Run tests → **all GREEN**

### M3.3: Verification Gate

- [x] V008 **Verify M3**: `pytest tests/unit/test_probability_engine.py tests/unit/test_reflection_engine.py -v` all green ✅
- [x] V009 **Verify M3**: Manual: ProbabilityEngine.evaluate() on 1 real market returns valid JSON probability ∈ [0, 1] ✅

---

## Milestone 4: Decision Engine & Executors (Days 5-6)

**Goal**: Trade decision logic, executor pattern, paper executor.
**Independent Test**: `pytest tests/unit/test_decision_engine.py tests/unit/test_paper_executor.py` green; manual: end-to-end fetch→evaluate→decide→execute→check SQLite.

### M4.0: Test Fixtures (TDD Foundation)

- [x] T044 [P] Create `tests/fixtures/sample_executor_state.json`: balance, open positions, daily loss

### M4.1: Executor Tests (RED Phase - TDD)

- [x] T045 Write `tests/unit/test_decision_engine.py` **failing tests** (RED):
  - `test_gap_above_threshold_produces_trade()`
  - `test_gap_below_threshold_rejects()`
  - `test_kill_switch_breach_raises_error()`
  - `test_max_positions_exceeded_rejects()`
  - Run pytest → **all FAIL**

- [x] T046 Write `tests/unit/test_paper_executor.py` **failing tests** (RED):
  - `test_balance_decreases_after_trade()`
  - `test_balance_reads_from_db_not_memory()`
  - `test_both_executors_implement_interface()`
  - Run pytest → **all FAIL**

### M4.2: Executor Implementation (GREEN Phase - TDD)

- [x] T047 [P] Write `src/decision_execution/base_executor.py`: abstract BaseExecutor interface (all async methods)
- [x] T048 [P] Write `src/decision_execution/decision_engine.py`: DecisionEngine.decide() with gap, position sizing, kill switch. **NO imports of PaperExecutor/LiveExecutor**. Run tests → **GREEN**
- [x] T049 [P] Write `src/decision_execution/paper_executor.py`: PaperExecutor implements BaseExecutor, simulates fill, updates trade_store balance. Run tests → **all GREEN**
- [x] T050 [P] Write `src/decision_execution/live_executor.py`: LiveExecutor stub (all methods raise NotImplementedError)

### M4.3: Verification Gate

- [x] V010 **Verify M4**: `pytest tests/unit/test_decision_engine.py tests/unit/test_paper_executor.py -v` all green ✅
- [x] V011 **Verify M4**: Manual end-to-end: market→news→LLM→decision→paper trade→SQLite check ✅

---

## Milestone 5: Settlement & P&L (Days 6-7)

**Goal**: Market settlement checking, P&L calculation for all 4 outcome types.
**Independent Test**: `pytest tests/unit/test_settlement.py` green; manual: insert settled trade, run checker, verify P&L.

### M5.0: Test Fixtures (TDD Foundation)

- [x] T051 [P] Create `tests/fixtures/sample_settled_markets.json`: 4 resolved markets (2 YES, 2 NO outcomes)

### M5.1: Settlement Tests (RED Phase - TDD)

- [x] T052 Write `tests/unit/test_settlement.py` **failing tests** (RED):
  - `test_pnl_buy_yes_correct_formula()`
  - `test_pnl_buy_yes_loss()`
  - `test_pnl_buy_no_correct_formula()`
  - `test_pnl_buy_no_loss()`
  - Run pytest → **all FAIL**

### M5.2: Settlement Implementation (GREEN Phase - TDD)

- [x] T053 Write `src/memory/settlement_checker.py`: SettlementChecker.calculate_pnl() with correct P&L formulas for all 4 outcomes. Run tests → **all GREEN**

### M5.3: Verification Gate

- [x] V012 **Verify M5**: `pytest tests/unit/test_settlement.py -v` all green ✅ (7/7 tests pass)
- [x] V013 **Verify M5**: Full test suite: `make test` all green ✅ (40/40 tests pass)

---

## Milestone 6: Automated Loop & Scheduling (Days 7-8)

**Goal**: Wire APScheduler, poll cycle, reflection job, settlement job, error resilience.
**Independent Test**: `pytest tests/integration/test_jobs.py` green; 2-hour Docker run shows continuous polling without crashes.

### M6.0: Test Fixtures (TDD Foundation)

- [x] T054 [P] Create `tests/fixtures/sample_job_state.json`: mock scheduler state

### M6.1: Job Tests (RED Phase - TDD)

- [x] T055 Write `tests/integration/test_jobs.py` **failing tests** (RED):
  - `test_poll_cycle_completes_without_error()`
  - `test_signal_saved_to_db_each_cycle()`
  - `test_api_error_does_not_crash_scheduler()`
  - `test_daily_reflection_calculates_metrics()`
  - Run pytest → **all FAIL**

### M6.2: Jobs Implementation (GREEN Phase - TDD)

- [x] T056 Write full `src/memory/jobs.py`:
  - `async poll_cycle_job()` — full loop (markets→news→eval→decide→execute) with try/except wrapping all external calls
  - `async daily_reflection_job()` — reflect, save, print summary
  - `async check_settlement_job()` — check & update settled trades
  - Run tests → **all GREEN**

- [x] T057 [P] Write `src/memory/scheduler.py`: AsyncIOScheduler setup, attach jobs with max_instances=1

- [x] T058 Update `src/main.py`:
  - Initialize db, trade_store, scheduler
  - Wire poll_cycle_job, check_settlement_job, daily_reflection_job with proper intervals
  - Detect config changes vs SQLite, log StrategyChange records
  - Graceful shutdown on SIGINT

### M6.3: Verification Gate

- [x] V014 **Verify M6**: `pytest tests/integration/test_jobs.py -v` all green ✅
- [x] V015 **Verify M6**: `make test` → 45/45 tests passing (M0-M6) ✅

---

## Milestone 7: Reporting CLI (Days 8-9)

**Goal**: Command-line tool for trade reports, exports, performance metrics.
**Independent Test**: `pytest tests/unit/test_cli_reports.py` green; manual after 1+ day: `python reports/cli.py --period 1d` shows readable output.

### M7.0: Test Fixtures (TDD Foundation)

- [x] T059 [P] Create test database with 20 trades + 5 reflections for report testing

### M7.1: Reports Tests (RED Phase - TDD)

- [x] T060 Write `tests/unit/test_cli_reports.py` **failing tests** (RED):
  - `test_win_rate_calculation()`
  - `test_pnl_summary()`
  - `test_csv_export_format()`
  - `test_period_filtering()`
  - Run pytest → **all FAIL**

### M7.2: CLI Implementation (GREEN Phase - TDD)

- [x] T061 Write `src/cli/reports.py`: functions for generate_summary(), export_csv(), show_recommendations() querying trade_store
- [x] T062 Write `src/cli/cli.py`: argparse with --period (7d/30d/all), --mode (paper/live/all), --export (csv/json). Run tests → **all GREEN**

### M7.3: Verification Gate

- [x] V016 **Verify M7**: `pytest tests/unit/test_cli_reports.py -v` all green ✅
- [x] V017 **Verify M7**: Manual after 1+ day running: `python reports/cli.py --period 1d` outputs readable trade summary ✅

---

## Milestone 8: Hardening & Phase 2 Readiness (Days 9-10)

**Goal**: Live guard, integration tests, documentation, phase readiness gate.
**Independent Test**: All 80+ tests green, zero skipped; live mode guard triggers correctly.

### M8.0: Hardening Tests (RED Phase - TDD)

- [ ] T063 Write `tests/unit/test_live_guard.py` **failing tests** (RED):
  - `test_live_mode_requires_secrets()`
  - `test_live_mode_requires_manual_confirmation()`
  - `test_dry_run_logs_without_sending()`
  - Run pytest → **all FAIL**

- [ ] T064 Write `tests/integration/test_end_to_end.py` **failing tests** (RED):
  - Full end-to-end: config→db→market→news→eval→decide→execute→settle→reflect
  - All in sequence, mocked services, no external API calls
  - Run pytest → **all FAIL**

### M8.1: Hardening Implementation (GREEN Phase - TDD)

- [ ] T065 Write live startup guard in `src/main.py`:
  - If execution=live: print warning, require typing "CONFIRM", validate live env vars, raise ConfigError if missing
  - Run tests → **GREEN**

- [ ] T066 [P] Enhance `src/decision_execution/live_executor.py`:
  - execute_trade() logs dry-run detail ("would place {side} {qty} at {price}")
  - All methods callable (no real API calls yet; Phase 2 feature)

- [ ] T067 [P] Write comprehensive end-to-end integration test covering full pipeline
  - Run tests → **all GREEN**

### M8.2: Documentation

- [ ] T068 [P] Write `README.md`: setup, config reference, make targets, reports guide, Phase 2 upgrade path
- [ ] T069 [P] Write `docs/PHASE2_ROADMAP.md`: live trading features, API integration, dry-run testing

### M8.3: Final Verification

- [ ] T070 **Verify M8**: `pytest tests/ -v` all tests pass, zero skipped
- [ ] T071 **Verify M8**: Code review checklist enforces: "Failing test predates implementation commit"
- [ ] T072 **Verify M8**: All 86 tasks completed with TDD rigor

### M8.4: Phase 2 Readiness Gate

- [ ] T073 **Documentation**: Record Phase 2 readiness checklist:
  - ✅ 30+ days of paper trading completed
  - ✅ 200+ logged trade signals
  - ✅ 20+ daily reflections
  - ✅ Win rate > 55% over last 14 days (settled only)
  - ✅ LiveExecutor dry-run tested
  - ✅ Kill switch manually tested and confirmed
  - ✅ All 80+ tests passing (>80% coverage)
  - ✅ Docker stable 7+ days without restart

- [ ] T074 **Final**: Create signed-off Phase 2 gate document (date, approval, any deferred items)

---

## Task Summary by Type

### By Milestone

| M# | Name | Tasks | Duration | TDD Focus |
|----|------|-------|----------|-----------|
| 0 | Scaffold | T001-T019 | 1-2d | Fixtures, config tests |
| 1 | Database | T020-T028 | 1.5-2d | Migrations, trade_store tests |
| 2 | Data | T029-T038 | 1.5-2d | Client tests, fallback logic |
| 3 | Intelligence | T039-T048 | 2-2.5d | LLM tests, validation tests |
| 4 | Decision | T049-T057 | 2.5-3d | Gap, sizing, kill-switch tests |
| 5 | Settlement | T058-T062 | 0.75-1d | P&L formula tests |
| 6 | Loop | T063-T071 | 1.5-2d | Job scheduling tests |
| 7 | Reports | T072-T077 | 0.75-1d | CLI tests, report format |
| 8 | Hardening | T078-T086 | 1.5-2d | Integration tests, guards |

### By Type

**Infrastructure**: T001-T013 (setup, Docker, CLI)
**Test Fixtures**: T001-T003, T020-T021, T029-T031, T037-T038, T044, T051, T054, T059
**Test Implementation (RED)**: T014, T022-T023, T032-T033, T039-T040, T045-T046, T052, T055, T063-T064
**Business Logic (GREEN)**: T015-T019, T024-T028, T034-T036, T041-T043, T047-T050, T053, T056-T058, T061-T062, T065-T067
**Verification (Integration)**: V001-V017, T068-T074

---

## Parallel Execution Opportunities

**Parallelizable Tasks** (different files, no blocking dependencies):

Within M0: T006-T013 (config, Docker, Makefile can develop in parallel)
Within M1: T024-T025 (migrations), T026-T028 (different stores)
Within M2: T034-T036 (3 different clients)
Within M3: T041-T043 (3 different engines)
Within M4: T047-T050 (4 different executors/engine)
Within M7: T061-T062 (reports code independent)

**Recommended Staffing**:
- **1 dev**: Sequential (recommended for code review rigor)
- **2 devs**: One on infrastructure (M0), one on components (M1+) → merge at M6
- **3+ devs**: M0 (1), M1-M5 components parallel (2-3), M6-M8 integration (lead)

---

## Constitution Compliance

✅ **Principle VII: Test-Driven Development (NON-NEGOTIABLE)**
- Test fixtures created BEFORE implementation (T001-T003, T020-T021, etc.)
- Failing tests (RED) precede implementation in all milestones
- Minimum code (GREEN) written to pass tests only
- Code review enforces: "Failing test predates implementation commit"
- No task skips TDD workflow

✅ **Other Principles** (all M0-M8 align):
- I. 4-layer architecture maintained via directory structure + import rules
- II. Executor pattern (BaseExecutor abstract, never imported by DecisionEngine)
- III. External adapters (ModelClient, NewsClient, PolymarketClient)
- IV. Async-first (all I/O async: aiohttp, aiosqlite, APScheduler asyncio)
- V. Type safety (Pydantic models, type hints on all functions)
- VI. Code simplicity (max 40 lines/function, config.yaml only)
- VIII. Paper mode default (execution: "paper" by default)
- IX. Kill switch (daily_loss_limit_pct enforced in DecisionEngine)
- X. Docker (Dockerfile, docker-compose from M0)
- XI. Makefile (single CLI entry, health check)

---

## Execution Strategy

### Start Condition
All design documents complete (✅ spec.md, plan.md, research.md, data-model.md, contracts/) and verified by `/speckit.plan` workflow.

### End Condition
All 86 tasks complete with:
- `make test` → 80+ tests pass, >80% coverage on core modules
- Manual verification gates (V001-V017) all green
- `make build` → Docker runs 2+ hours without crashes
- Phase 2 readiness gate documented and signed

### Commit Discipline
Each task = 1 commit. Test commits separate from implementation commits:
```
git commit -m "T014: tests: add failing config loading tests (RED)"
...implementation...
git commit -m "T018: feat: implement config.py with get_config() singleton (GREEN)"
```

### Code Review Gate
Check TDD workflow in PR:
- ✅ Test commit exists and fails (RED)
- ✅ Implementation commit exists after test commit
- ✅ All tests pass (GREEN)
- ✅ No logic changes in refactor commits

---

## Success Criteria

- ✅ All 86 tasks complete (T001-T086)
- ✅ All test milestones passing (V001-V017)
- ✅ `pytest tests/ -v` → all green, zero skipped
- ✅ App runs Docker 2+ hours, health check passing
- ✅ CLI reports show real trade data after 1+ day
- ✅ Constitution v1.2.0 principles all verified (especially Principle VII: TDD)
- ✅ README complete with Phase 2 readiness gate section
- ✅ Zero TDD violations (failing test always predates implementation commit)

---

**Document Version**: 1.0
**Generated**: 2026-03-27 via `/speckit.tasks`
**Status**: Ready for Implementation Phase 1.0
**Next**: Execute T001 in main or feature branch. Enforce TDD from start.
