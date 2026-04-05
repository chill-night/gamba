# Polymarket Paper Trading Bot Constitution

<!-- SyncImpactReport v1.1.0→v1.2.0
**Amendment**: Test-Driven Development Enforcement

**Bump Rationale**: MINOR version (1.1.0 → 1.2.0)
- Reason: New NON-NEGOTIABLE principle added (Principle VII: TDD)
- Significance: Affects all implementation workflows, test structure, and code review gates
- Backward Compatibility: Existing code must be retrofitted; TDD mandatory going forward

**Modified Sections**:
1. Core Principles:
   - Added: "VII. Test-Driven Development (NON-NEGOTIABLE)"
     - Red-Green-Refactor cycle
     - No implementation without failing test first (NO EXCEPTIONS)
     - Test fixtures created before implementation code
     - Code review verification: failing test must predate implementation

2. Testing & Verification:
   - Added: "Red-Green-Refactor Workflow (Mandatory)"
     - Milestone-scoped TDD process: fixtures → test (RED) → code (GREEN) → refactor
     - Verification gates enforce TDD before milestone completion
   - Updated: "Unit Testing"
     - Added requirement: Test commits must precede implementation commits
     - Clarified test-first enforcement

**Non-Negotiable Constraints**: Increased from 9 → 11
- NEW: VII.TDD (Red-Green-Refactor, test-first, no exceptions)
- NEW: Testing & Verification (test commit ordering)

**Governance Changes**:
- Code review gates now enforce test-first verification
- Constitution compliance checklist includes: "Failing test predates implementation"

**Dependent Templates Updated** (✅):
- ✅ tasks.md: Milestone M0-M8 structure already encodes TDD (T001 has test fixtures, all tasks have test-first structure)
- ✅ spec-template.md: No changes required (spec layer precedes implementation)
- ✅ plan-template.md: No changes required (planning layer precedes implementation)

**Templates Requiring Review** (📋):
- 🔶 .github/workflows/ci.yml (if exists): May need explicit test commit verification
- 🔶 PR template: Should reference TDD principle in review checklist
- 🔶 Code review guidelines: Update to verify "test commit before implementation commit"

**Deferred Items**: None

**Enforcement Timeline**: Immediate - applies to all commits after this amendment
**Commit Message Suggestion**: `docs: amend constitution to v1.2.0 (enforce Test-Driven Development as Principle VII)`
-->

## Core Principles

### I. Strict Layered Architecture
The codebase MUST enforce a non-negotiable 4-layer architecture:
- **Data Layer**: Database, migrations, schema persistence.
- **Intelligence Layer**: LLM integration, market analysis, signal generation.
- **Decision + Execution Layer**: Trade logic, risk checks, executor abstraction.
- **Memory Layer**: Logging, audit trails, reflective feedback.

Cross-layer coupling is forbidden. Each layer has one responsibility. Changes to an external provider (LLM, market data) must not ripple upstream beyond the adapter boundary.

### II. Executor Pattern (NON-NEGOTIABLE)
The decision engine MUST receive an executor via dependency injection. Both `PaperExecutor` and `LiveExecutor` implement `BaseExecutor` interface. The words "if paper" and "if live" MUST NEVER appear inside the decision engine. Failure to follow this pattern is a code review blocker.

### III. External Adapters
All calls to external services MUST be behind adapter classes:
- `ModelClient` for LLM integration
- `NewsClient` for news/data feeds
- `PolymarketClient` for market data
- Any other third-party service

Swapping a provider means changing one config value and one adapter file—nothing else.

### IV. Async-First Design
All I/O operations (database queries, API calls, network requests) MUST be async from Day 1. No synchronous blocking calls in production code. Use `asyncio` throughout. Violating this constraint requires explicit justification and approval.

### V. Type Safety & Structured Data
- Type hints on every function signature without exception.
- All structured data passed between layers MUST use Pydantic v2 models. No raw dicts crossing module boundaries.
- Invalid or missing type hints are a code review blocker.

### VI. Code Simplicity
- Max 40 lines per function. Longer functions must be split.
- Zero magic numbers in code. Every tunable value lives in `config.yaml`.
- Functions must have a single, clear purpose. Complex logic is distributed across smaller, testable units.

### VII. Test-Driven Development (NON-NEGOTIABLE)
All implementation MUST follow the Red-Green-Refactor workflow without exception:
- **Red**: Write a failing test first. The test MUST fail before any implementation code is written.
- **Green**: Write minimum code to make the test pass. No extra features, no premature optimization.
- **Refactor**: Improve the code without breaking the test. Maintain green state.

Enforcement rules (NO EXCEPTIONS):
- No implementation file may be created without a corresponding failing test already in place and passing after implementation.
- Test fixtures and mock data MUST be created before implementation code in each milestone.
- Every public function, class, and adapter MUST have a corresponding test written before implementation.
- Code review MUST verify that a failing test existed before the implementation code was written.

This discipline ensures code is testable by design, coupled loosely, and bugs are caught early.

## Testing & Verification

### Red-Green-Refactor Workflow (Mandatory)
Each milestone MUST follow this TDD process:
1. **Before Writing Implementation**: Create test fixtures and mock data for the milestone
2. **Per Task**: Write failing test(s) → run (RED) → implement minimum code → run (GREEN) → refactor → verify tests still pass
3. **Verification Gate**: All tests pass before proceeding to next milestone

### Unit Testing (NON-NEGOTIABLE)
- Every layer must have independent unit tests. No test may call a real API.
- All external dependencies MUST be mocked.
- `PaperExecutor` and `LiveExecutor` must pass the same interface contract test. This ensures that switching modes does not introduce behavioral differences.
- Reflection engine MUST be testable with a pre-built trade history fixture.
- Test commits MUST precede implementation commits. A commit that adds both a failing test AND implementation code violates this principle.

### Coverage Gates
Tests MUST cover:
- All decision paths in the executor
- All LLM response validation paths
- All kill-switch conditions
- Error handling for malformed LLM responses

## Data Architecture & Persistence

### Single Source of Truth
SQLite is the single source of truth. No in-memory state may exist without corresponding persistent storage. Full system state must be recoverable from the database alone after a crash and restart.

### Comprehensive Logging
Every market evaluation MUST be logged—trade or no-trade—with full context:
- Market input (price, volume, market data)
- Signal (probability from LLM, reasoning)
- Decision (accept/reject, reason)
- Outcome (if trade: execution price, fill; if rejected: why)
- Reflection feedback (if applied)

Rejected signals are as valuable as executed ones.

### Schema Governance
- Schema changes happen via numbered SQL migration files (e.g., `001_init.sql`, `002_add_kill_switch_column.sql`). Never alter a table manually.
- Paper trades and live trades use identical schema. `execution_mode` is a metadata column, not a branching condition.
- Migration rollback must be reversible.

## Safety & Risk Management

### Paper Mode Default
Paper mode is the default execution environment. Switching to live mode MUST require:
1. An explicit environment variable override (e.g., `EXECUTION_MODE=live`)
2. A confirmation prompt at startup that requires explicit user input (not auto-yes)
3. Logged evidence of the confirmation

### Kill Switch (MANDATORY)
Before every trade execution, the system MUST check if daily cumulative loss has breached the configured limit. If yes:
1. Halt all trading immediately
2. Log `KILL_SWITCH_TRIGGERED` event
3. Send alert to monitoring
4. Do not resume trading until manual restart

### LLM Response Validation (NON-NEGOTIABLE)
Never trust LLM output blindly. Before using any LLM prediction:
- Validate that probability is within [0.0, 1.0]
- Parse and validate JSON structure
- Check for required fields
- If validation fails: reject the trade, log the raw response, and alert

A bad LLM response must never crash the system.

### Secrets Management
- All API keys, private keys, and credentials MUST be injected via environment variables
- No secrets in code, config files, or version control
- `.env` is gitignored from commit zero
- Secrets rotation must be documented in environment setup

## Upgrade Path & Reflection

### Phase 1: Paper Trading Burn-In (MANDATORY)
Paper trading must run for a minimum of 30 days and 200 logged trades before any live deployment is considered. This burn-in establishes confidence in:
- Signal quality
- Executor reliability
- Risk management effectiveness

### Reflection Loop
The reflection engine produces a daily recommendation based on historical performance. A human MUST:
1. Review the daily recommendation
2. Manually apply approved changes via config update
3. Log the decision and reasoning

No auto-tuning in Phase 1. All strategy changes are explicit and intentional.

### Strategy Changelog
Every strategy parameter change MUST be logged to a `strategy_changelog` table containing:
- Timestamp of change
- Parameter name and old → new value
- Reflection ID that motivated the change (if any)
- Human reviewer/approver

This creates an auditable record of strategy evolution.

## Deployment & Environment

### Docker Containerization (MANDATORY)
The application MUST be containerized with Docker from Day 1. Local development and production deployment use identical environments. This eliminates "works on my machine" problems:
- Source code lives in `src/` directory (copied into container)
- SQLite database file is mounted as a Docker volume for persistence across container restarts and rebuilds
- Logs are written to `/app/logs` inside the container, mounted to `./logs` on the host for inspection
- All secrets and environment variables injected via Docker environment—never baked into the image
- The Dockerfile must match production exactly; no divergence between local and deployed environments

### Makefile as Single Entry Point (MANDATORY)
The Makefile is the single, canonical entry point for all developer actions. Essential targets MUST include:
- `make run` — Build and start the application locally
- `make test` — Run all tests (unit + integration)
- `make build` — Build the Docker image
- `make clean` — Clean up containers, volumes, and build artifacts
- `make logs` — Tail application logs from `./logs` directory

No developer should need to memorize or execute direct Docker commands. All interactions go through the Makefile.

### Health Check (MANDATORY)
The container MUST implement a health check that reports unhealthy if the main process dies. This enables Docker to automatically restart failed instances. The health check MUST:
- Probe the main application process or a designated health endpoint
- Fail fast if the process is unresponsive
- Allow for graceful startup (don't fail during initialization)

## Governance

This constitution supersedes all other development practices. All code review gates MUST verify compliance with these principles. Amendments to this constitution require:

1. **Justification**: Document the business or technical reason for the change
2. **Impact Analysis**: Identify which existing code is affected
3. **Transition Plan**: Specify how non-compliant code will be brought into compliance
4. **Version Bump**: Follow semantic versioning (MAJOR for principle removals/redefinitions, MINOR for additions, PATCH for clarifications)

All PRs and code reviews must explicitly verify compliance with constitution constraints flagged as NON-NEGOTIABLE (Executor Pattern, LLM Response Validation, Unit Testing, Paper Mode Default, Kill Switch, Phase 1 Burn-In, Docker Containerization, Makefile as Entry Point, Health Check).

**Version**: 1.2.0 | **Ratified**: 2026-03-25 | **Last Amended**: 2026-03-26
