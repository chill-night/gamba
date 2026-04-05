# Research: Core Architecture & Tech Stack

**Phase**: 0 (Research)
**Date**: 2026-03-25
**Input**: plan.md Technical Context section

## Overview

This document resolves technical details, validates library choices, and documents best practices for implementing the Polymarket trading bot architecture. All decisions are grounded in constitution requirements and production readiness.

---

## Python 3.10+ & asyncio

### Decision: Use Python 3.10+ with asyncio for all I/O

**Rationale**:
- Constitution requires async-first design (Principle IV)
- Python 3.10 introduces pattern matching (PEP 634) improving signal handling
- asyncio is stdlib; no external async runtime dependency
- aiohttp + aiosqlite provide mature async HTTP & database layers

**Alternatives Considered**:
- Python 3.12 — Newer, but 3.10 LTS is stable, widely deployed. Can upgrade later.
- Trio, Curio — Possible, but asyncio ecosystem is larger (aiohttp, aiosqlite, apscheduler all have asyncio support)
- Synchronous requests + threading — Violates constitution constraint; introduces race conditions

**Implementation Details**:
- Main entry point uses `asyncio.run()` with `asyncio.TaskGroup` for concurrent job management
- All database queries via aiosqlite (no synchronous sqlite3)
- All HTTP calls via aiohttp ClientSession (connection pooling, persistent)
- APScheduler configured with asyncio event loop

---

## Pydantic v2 & Type Hints

### Decision: Pydantic v2 for all structured data; mandatory type hints on every function

**Rationale**:
- Constitution requires type hints without exception (Principle V)
- Pydantic v2 is production-ready; better validation + serialization than raw dicts
- Eliminates cross-layer data contract ambiguity
- IDE autocomplete & static type checking (mypy, Pylance)

**Alternatives Considered**:
- dataclasses — Simpler but no validation; dict-like behavior lacks enforcement
- TypedDict — Static typing only; no runtime validation or serialization

**Implementation Details**:
- `src/core/models.py` defines all shapes: Market, TradeSignal, DailyReflection, Config, ModelResponse, ExecutorBalance
- Models inherit from `BaseModel` with validation rules (Field constraints)
- JSON serialization via `.model_dump_json()` for logging & storage
- Config model generated from config.yaml + .env (via pydantic-settings equivalent)

---

## aiohttp for HTTP Calls

### Decision: aiohttp for all external REST API calls (Polymarket, OpenRouter, Tavily, RSS)

**Rationale**:
- asyncio-native; no context switches to thread pool
- Connection pooling & session reuse reduce latency
- Built-in backoff/retry strategy for flaky APIs
- Lightweight; no web framework overhead (project requirement)

**Alternatives Considered**:
- httpx — Also async, slightly newer but less ecosystem maturity
- requests + asyncio.to_thread() — Breaks async-first principle; thread pool overhead
- websockets — Polymarket uses REST; unnecessary added complexity

**Implementation Details**:
- Global `aiohttp.ClientSession` created at startup, reused for all requests
- Exponential backoff in `model_client.py` for OpenRouter rate limit handling
- Timeout & retry logic for Polymarket (unreliable during high traffic)
- Headers/auth properly set for each adapter (see contracts/)

---

## aiosqlite for Database

### Decision: aiosqlite for async SQLite access; database as single source of truth

**Rationale**:
- Constitution requires SQLite as single source of truth (Data Architecture)
- aiosqlite is async-native, non-blocking queries
- No ORM complexity; raw SQL with parameter binding for clarity
- Local file persistence via Docker volume; no network DB dependency
- Migrations via numbered SQL files (001_initial.sql, 002_indexes.sql)

**Alternatives Considered**:
- Synchronous sqlite3 — Violates async-first principle; blocks event loop
- PostgreSQL — Overkill for single-process trader; adds infrastructure/secrets
- SQLAlchemy ORM — Adds abstraction; prefer raw SQL for explicitness in trading logic

**Implementation Details**:
- `db.py` manages connection pool & migration runner
- Migrations stored as numbered .sql files in `src/memory/migrations/`
- Schema includes: markets, trade_signals, daily_reflections, strategy_changelog, schema_version
- Concurrent queries handled via asyncio.Lock (simple app state prevents race conditions)
- Backup strategy: daily snapshots copied to ./logs (operator responsibility)

---

## APScheduler for Job Scheduling

### Decision: APScheduler with asyncio event loop for polling, reflection, settlement jobs

**Rationale**:
- Native asyncio event loop integration (no thread pool blocking)
- Supports cron-like scheduling + interval-based jobs
- Handles job max_instances to prevent overlapping execution
- Constitution requires scheduled reflection & kill-switch checks

**Alternatives Considered**:
- Pure asyncio.sleep() loops — Works but harder to manage multiple intervals
- Celery — Overkill for single-process bot; adds Redis/broker dependency
- APScheduler with ThreadPoolExecutor — Violates async-first principle

**Implementation Details**:
- Jobs defined in `scheduler/jobs.py`: poll_markets(), daily_reflection(), check_settlement()
- AsyncIOScheduler attached to main event loop
- Each job marked with max_instances=1 to prevent concurrent overlaps
- Times configurable via config.yaml (poll_interval_minutes, reflection_time)

---

## OpenRouter API for LLM Integration

### Decision: OpenRouter (OpenAI-compatible) as primary LLM provider; model string config-driven

**Rationale**:
- Cost-effective aggregator; access to multiple models (Claude, GPT-4, open-source)
- OpenAI-compatible API; minimal integration code
- Model easily swappable: change config.yaml, no code changes (adapter pattern)
- Supports longer context windows than native APIs
- Exponential backoff built into ModelClient for rate limits

**Alternatives Considered**:
- AWS Bedrock — Regional, requires more auth setup
- Anthropic Claude API directly — Single model lock-in
- Local LLM (Ollama) — Adds infrastructure; unreliable for trading signals

**Implementation Details**:
- `model_client.py` wraps OpenRouter API behind adapter interface
- Request format: standard OpenAI ChatCompletion
- Response validation: probability in [0.0, 1.0], JSON parseable, fields present
- Backoff strategy: exponential delay on 429 (rate limit)
- Fallback: if LLM unavailable, score = 0.5 (neutral), trade rejected

---

## Tavily News API + Feedparser RSS Fallback

### Decision: Tavily for primary news (1k searches/month free tier sufficient for Phase 1); automatic feedparser fallback

**Rationale**:
- Tavily provides real-time news search optimized for market signals
- Free tier: 1000 searches/month = ~30/day sustainable for 30-40 markets/cycle
- Fallback: feedparser + curated RSS feeds (zero cost, always available)
- News essential for confidence scoring; fallback prevents pipeline blocking
- Constitution requires adapters; NewsClient orchestrates both

**Alternatives Considered**:
- NewsAPI.org — Broader coverage but more expensive, slower
- Manual RSS feeds only — Misses real-time sentiment shifts
- No news integration — Significantly weakens signal quality

**Implementation Details**:
- `news_client.py` defines NewsClient interface; dispatches to Tavily or RSS
- Tavily daily budget tracked in config (default 30 searches, reset 24h)
- When budget exhausted: RSS feeds automatically activated via rss_client.py
- RSS feeds curated per category (crypto, politics, macro): Coindesk, Reuters, Politico
- News stored in trade_signal as JSON snippet; logged for reflection

---

## structlog for Structured Logging

### Decision: structlog for JSON structured logging to stdout + /app/logs/bot.log

**Rationale**:
- Constitution requires comprehensive logging of all decisions (Data Architecture)
- Structured JSON enables automated analysis of trade patterns
- stdout + file dual output: Docker logs capture + persistent file for inspection
- Minimal overhead; lazy evaluation of expensive computations
- Easy filtering by level, module, trade_id for debugging

**Alternatives Considered**:
- Standard logging module — Plain text, harder to parse at scale
- Sentry — Adds external dependency; overkill for Phase 1

**Implementation Details**:
- Configured in main.py: JSON formatter to both StreamHandler (stdout) + FileHandler (/app/logs/bot.log)
- Log levels: DEBUG (signal details), INFO (trades, jobs), WARNING (API errors), ERROR (failures)
- All trade signals logged with fields: market_id, probability, gap, decision, reasoning, news_snippets
- All rejections logged with raw LLM response for audit
- Rotation: log files rotated daily (operator responsibility in Phase 1)

---

## Docker for Containerization

### Decision: Docker + docker-compose with health check; local dev = production environment

**Rationale**:
- Constitution mandates Docker containerization from Day 1 (Deployment principle)
- Health check ensures automatic restart on process failure
- Volume mounts for data/logs persistence without rebuild
- Environment variables for secrets (no baking into image)
- Makefile abstracts Docker commands from developers

**Alternatives Considered**:
- venv only (local Python) — Breaks dev/prod parity, "works on my machine"
- Kubernetes — Overkill for Phase 1; adds resource overhead
- Podman — Functionally equivalent; Docker more standard

**Implementation Details**:
- Base image: python:3.10-slim (50MB base, minimal attack surface)
- RUN apt-get: gcc for Pydantic/aiosqlite compilation
- COPY requirements.txt + pip install (cacheable layer)
- COPY src/ ./src/ (application layer)
- RUN mkdir -p /app/logs /app/data (volume mount targets)
- HEALTHCHECK: `pgrep -f "python.*main.py"` every 30s (fast process check)
- CMD: `python3 ./src/main.py` (entrypoint)

---

## Makefile as Developer Interface

### Decision: Makefile with 5 core targets; no direct Docker commands for developers

**Rationale**:
- Constitution requires Makefile as single entry point (Deployment principle)
- Developers run `make run`, not `docker-compose up --build -d`
- Abstract complexity; standardize workflow
- Eases onboarding; clear command documentation

**Implementation Details**:
- `make run` — Direct Python execution (requires local venv, useful for debugging)
- `make build` — docker-compose up --build -d (build image, start container)
- `make test` — pytest tests/ -v (unit + integration tests)
- `make logs` — docker-compose logs -f gamba (tail container logs)
- `make shell` — docker-compose exec gamba /bin/bash (debug inside container)
- `make clean` — docker-compose down --rmi local --volumes (clean slate)
- `make help` — Display all targets with descriptions

---

## Requirements File & Dependency Pinning

### Decision: requirements.txt with pinned versions; minimal dependencies

**Rationale**:
- Pinned versions ensure reproducible builds (no surprise breaks)
- Minimal deps per constitution (Principle VI simplicity, Phase 2 upgrade readiness)
- All chosen libraries mature & well-maintained

**Core Dependencies**:
- asyncio (stdlib)
- aiohttp==3.9.x (HTTP)
- aiosqlite==0.19.x (database)
- pydantic==2.7.x (validation)
- pyyaml==6.x (config)
- python-dotenv==1.0.x (.env loading)
- apscheduler==3.10.x (scheduling)
- structlog==24.x (logging)
- pytest==7.x (testing)
- pytest-asyncio==0.23.x (async tests)
- feedparser==6.x (RSS fallback)
- tavily-python==0.3.x (news API, optional for Phase 1)

**Alternatives Considered**:
- Unpinned versions — Risk of breaking changes
- Heavy frameworks (FastAPI, Django) — Violates "no web framework" requirement

---

## Config Management (config.yaml + .env)

### Decision: PyYAML for config.yaml (parameters), python-dotenv for .env (secrets)

**Rationale**:
- Constitution requires all tuning in config.yaml (Principle VI)
- YAML human-readable; more expressive than JSON
- .env for secrets (API keys); loaded via EnvironmentVars (Pydantic)
- config.yaml read-only mounted in Docker; reusable across environments

**Implementation Details**:
- config.example.yaml checked into repo; .gitignore includes config.yaml
- config.yaml loaded via Config dataclass in src/core/config.py
- .env loaded via python-dotenv; merged into os.environ
- Model defaults specified in Config class (Pydantic Field defaults)
- Runtime validation: missing required keys raise ConfigError at startup

---

## Testing Strategy: pytest + pytest-asyncio

### Decision: pytest for synchronous tests; pytest-asyncio for async tests; all external APIs mocked

**Rationale**:
- Constitution requires independent unit tests per layer (Testing principle)
- No real API calls in tests; all dependencies mocked
- pytest-asyncio native support for async test functions
- Fixtures enable layer isolation & parameterized testing

**Implementation Details**:
- conftest.py defines shared fixtures: mock_market_data, mock_llm_response, test_db
- test_*.py organized by layer (model_client, decision_engine, paper_executor, etc.)
- Mocking done via unittest.mock (stdlib); no external mocking library
- Trade history fixture (sample_trade_history.json) for reflection engine tests
- Integration test (test_integration.py) exercises full pipeline with mocks

---

## Test-Driven Development (TDD): pytest-asyncio & Red-Green-Refactor (NEW)

### Decision: Mandatory TDD workflow per Constitution Principle VII—test fixtures created BEFORE implementation; Red-Green-Refactor cycle; failing test predates implementation code

**Rationale**:
- Constitution Principle VII (Test-Driven Development) is NON-NEGOTIABLE
- Red-Green-Refactor ensures code is testable by design
- Test fixtures in `tests/fixtures/` created upfront prevent "testing after"
- pytest-asyncio allows test fixtures to be async, matching production async code
- Code review enforcement: failing test MUST predate implementation commit

**Enforcement Rules** (NO EXCEPTIONS):
1. **Test Fixtures First**: Before ANY implementation file is created, test data fixtures are defined in `tests/fixtures/`
   - `markets.py`: Sample Market data (no implementation code uses this yet)
   - `signals.py`: TradeSignal fixtures (probability ranges, decision outcomes)
   - `adapters.py`: Mocked ModelClient, NewsClient responses
   - These fixtures define contract & expected behavior BEFORE code exists
2. **Red Phase**: Write failing test in `tests/unit/` or `tests/integration/` that exercises the fixture
   - `@pytest.mark.asyncio` decorates all async test functions
   - Test MUST fail before implementation (red)
3. **Green Phase**: Implement minimum code to pass the test
   - No premature optimization
   - No extra features beyond what test requires
4. **Refactor Phase**: Improve code while keeping test passing (green)
   - Simplify, extract functions, reduce complexity
   - No behavioral changes
5. **Code Review Gate**: Reviewer verifies fixture commit → test commit → implementation commit (in that order)

**Why pytest-asyncio for async fixtures**:
- Default asyncio loop scope allows sharing test database state across async tests
- `@pytest.fixture(scope="session")` with async-aware setup/teardown
- APScheduler mock fixtures created as async, matching production scheduler patterns
- Parametrized fixtures enable testing multiple market conditions, LLM responses, executor states

**Example Workflow** (Milestone 1: Database Setup):
```
1. Commit: T001 — "test(fixtures): add trade signal fixture data (markets, signals, reflections)"
   - Creates tests/fixtures/signals.py with TradeSignal mocks

2. Commit: T002 — "test(m1): add failing test for trade_store.list_signals()"
   - Creates tests/unit/test_trade_store.py with test_list_signals() (FAILS)

3. Commit: T003 — "feat(m1): implement TradeStore.list_signals() in src/data/trade_store.py"
   - Minimal implementation to pass test (GREEN)

4. Commit: T004 — "refactor(m1): simplify TradeStore with better error handling"
   - Improvements while keeping test green

5. Code Review: Verify fixture→test→impl order, no implementation without failing test
```

All 68 tasks in tasks.md follow this pattern (test commits BEFORE implementation commits).

---

## Summary Table

| Component | Choice | Why | Alternatives Rejected |
|-----------|--------|-----|----------------------|
| Language | Python 3.10+ | asyncio, pattern matching, LTS | Python 3.8 (no match), 3.12 (newer) |
| Async Runtime | asyncio (stdlib) | No external dep, aiohttp/aiosqlite native | Trio (ecosystem), threads (blocks) |
| Data Models | Pydantic v2 | Runtime validation, JSON serialization | dataclasses (no validation) |
| HTTP | aiohttp | asyncio-native, connection pooling | httpx (newer), requests (thread) |
| Database | SQLite + aiosqlite | Local, persistent, non-blocking | PostgreSQL (overkill), sync sqlite3 |
| Scheduling | APScheduler + asyncio | Multiple intervals, no overlap | asyncio loops (manual), Celery (overkill) |
| LLM | OpenRouter | Cost-effective, OpenAI-compatible, swappable | AWS Bedrock (regional), Anthropic (lock-in) |
| News | Tavily + RSS fallback | Real-time + always-available | NewsAPI (cost), RSS-only (slow) |
| Logging | structlog | Structured JSON, dual output | stdlib logging (unstructured) |
| Containerization | Docker + compose | Dev/prod parity, health check | venv-only (breaks parity) |
| Config | PyYAML + .env | Human-readable, secrets separate | JSON (less readable), ConfigParser |
| Testing | pytest + pytest-asyncio + TDD | Async support, Red-Green-Refactor mandate, mocking | unittest (verbose), nose (unmaintained) |

---

## Open Questions Resolved

1. **Should we use a web framework for reporting?**
   **A**: No. Constitution requirement + Phase 1 scope doesn't need web API. CLI via argparse sufficient.

2. **How do we handle LLM rate limits?**
   **A**: Exponential backoff in ModelClient. Non-critical failures (score=0.5) don't crash bot.

3. **What if Tavily budget exhausted mid-cycle?**
   **A**: RSS fallback automatically activates. News quality degrades but bot continues.

4. **Can health check false-positive during startup?**
   **A**: No. HEALTHCHECK has start-period=40s. Allows full initialization before checks.

5. **How do we manage secrets across dev/prod?**
   **A**: .env loaded locally (gitignored). Docker-compose passes via environment: section. Same mechanism.

6. **What's the upgrade path to Phase 2 (live trading)?**
   **A**: Change config execution → "live", swap PaperExecutor → LiveExecutor, upgrade API keys. Schema/reflection unchanged.

---

## Next Steps (Phase 1: Design)

- [ ] Create data-model.md with all Pydantic models + SQLite schema
- [ ] Create contracts/ with adapter interfaces (BaseExecutor, ModelClient, etc.)
- [ ] Create quickstart.md with setup & run instructions
- [ ] Run /speckit.update-agent-context to add new tech stack to agent files

