# Feature Specification: Core Architecture & Tech Stack

**Feature Branch**: `001-core-architecture`
**Created**: 2026-03-25
**Status**: Draft
**Input**: Tech stack specification for Polymarket trading bot

## User Scenarios & Testing

### User Story 1 - Bootstrap Core Application (Priority: P1)

Initialize a production-ready Python asyncio application with Docker, executing in containerized environment with health checks, database persistence, and configuration management.

**Why this priority**: Foundation that all other features depend on. Enables local development with production parity.

**Independent Test**: Application starts, health check passes, database migrations run, config loads without errors.

**Acceptance Scenarios**:

1. **Given** the application is built and container started, **When** health check probes port/process, **Then** container reports healthy
2. **Given** container restarted, **When** startup completes, **Then** database and config state are recovered
3. **Given** config.yaml modified, **When** container restarted, **Then** new configuration is applied without rebuild
4. **Given** developer runs `make run`, **When** app starts, **Then** logs appear in ./logs and application is ready

---

### User Story 2 - Market Data & Signal Generation (Priority: P1)

Fetch Polymarket data, generate probability signals via LLM, validate responses, and store evaluation results in database.

**Why this priority**: Core trading signal pipeline. Everything else depends on this.

**Independent Test**: Market data fetched, LLM signal generated, response validated, trade decision recorded in database.

**Acceptance Scenarios**:

1. **Given** markets available on Polymarket, **When** polling cycle runs, **Then** top N markets are evaluated for signals
2. **Given** LLM response is invalid (probability out of range), **When** signal evaluated, **Then** trade is rejected with log of raw response
3. **Given** signal generated with gap threshold met, **When** decision engine runs, **Then** trade signal is stored with full context
4. **Given** news unavailable from Tavily, **When** fallback activated, **Then** RSS feeds supply news snippets without error

---

### User Story 3 - Paper Trading with Killswitch (Priority: P1)

Execute paper trades with simulated balance, enforce daily loss limits, and maintain transaction history for reflection.

**Why this priority**: Safety-critical. Must verify killswitch and risk management before any live trading.

**Independent Test**: Paper trades recorded, daily loss tracked, killswitch triggers when limit breached, manual restart required.

**Acceptance Scenarios**:

1. **Given** paper trading mode active, **When** trade executed, **Then** SQLite balance updated and trade_signals record created
2. **Given** daily loss exceeds configured limit, **When** pre-trade check runs, **Then** killswitch halts all trading, logs event
3. **Given** killswitch triggered, **When** new trade requested, **Then** trade rejected with KillSwitchError
4. **Given** day ends, **When** reflection job runs, **Then** daily performance calculated and recommendation generated

---

### User Story 4 - Scheduling & Automation (Priority: P1)

Run polling cycle on schedule, execute daily reflection, check settlement status periodically.

**Why this priority**: Enables continuous operation. Required for 30-day burn-in period.

**Independent Test**: Jobs execute on schedule, timestamps recorded, no overlap or missed executions.

**Acceptance Scenarios**:

1. **Given** scheduler initialized, **When** poll_interval_minutes elapsed, **Then** market evaluation job triggers
2. **Given** reflection_time reached, **When** scheduler runs reflection job, **Then** daily_reflections record created
3. **Given** settlement check scheduled, **When** interval elapsed, **Then** Polymarket settlement status checked and outcomes recorded
4. **Given** multiple jobs running, **When** concurrent execution attempted, **Then** no race conditions or duplicate records

---

### User Story 5 - CLI Reports & Strategy Review (Priority: P2)

Generate human-readable reports on past trades, win rate, daily PnL, and strategy recommendations.

**Why this priority**: Enables human review of performance. Critical for manual strategy refinement in Phase 1.

**Independent Test**: Report generated from database, shows accurate trade history, performance metrics, reflection recommendations.

**Acceptance Scenarios**:

1. **Given** trades recorded in database, **When** report CLI runs, **Then** summary shows win rate, PnL, position count
2. **Given** reflection recommendations available, **When** CLI lists recommendations, **Then** human can review and approve
3. **Given** trade history complete, **When** export requested, **Then** CSV output includes all signals and outcomes
4. **Given** CLI without proper arguments, **When** run, **Then** help text shown, no errors

---

## Edge Cases

- What happens when Polymarket API is temporarily unavailable? → Retry with exponential backoff, log event, continue polling
- How does system handle malformed JSON from LLM? → Reject signal, log raw response, alert, continue
- What if SQLite database is locked? → aiosqlite handles async state, connection pool manages concurrency
- Can health check fail while app is healthy? → Health check is simple process check, minimal false positives
- What if config.yaml has invalid YAML syntax? → Parse error caught at startup, container exits with error log

## Requirements

### Functional Requirements

- **FR-001**: Application MUST start in Docker container with production parity to local development
- **FR-002**: Health check MUST probe process/endpoint and report healthy status to Docker
- **FR-003**: Configuration MUST be loaded from config.yaml and .env; secrets MUST come from environment
- **FR-004**: Market polling MUST fetch Polymarket data via REST adapter (no authentication required)
- **FR-005**: LLM signal generation MUST call OpenRouter API with model string from config
- **FR-006**: LLM response MUST be validated (probability in [0.0, 1.0], JSON parseable) before trade
- **FR-007**: All trade signals MUST be logged to database with full context (market data, news, reasoning, decision)
- **FR-008**: Paper trades MUST simulate balance, position sizing, and PnL calculation
- **FR-009**: Kill switch MUST enforce daily loss limit; trading MUST halt if breached
- **FR-010**: Scheduling jobs MUST run on configured intervals with no race conditions
- **FR-011**: Daily reflection MUST analyze past trades and generate recommendation
- **FR-012**: CLI MUST generate reports showing win rate, PnL, and strategy recommendations
- **FR-013**: News data MUST come from Tavily API (primary) with automatic fallback to RSS feeds when budget exhausted
- **FR-014**: All external calls MUST be async (aiohttp, aiosqlite); no synchronous blocking in production code
- **FR-015**: All structured data between layers MUST use Pydantic v2 models; no raw dicts across boundaries

### Key Entities

- **Market**: Polymarket market entry (id, title, category, settlement_date, last_seen, status)
- **TradeSignal**: Evaluated trading opportunity (market_id, probability, gap, decision, position_size, entry_price, execution_mode, outcome, pnl)
- **DailyReflection**: End-of-day analysis (trades_reviewed, settled_count, win_rate, daily_pnl, recommendation, parameter_suggestion)
- **StrategyChangelog**: Audit trail (parameter_name, old_value, new_value, reflection_id, changed_at)

