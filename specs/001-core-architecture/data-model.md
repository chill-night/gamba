# Data Model: Core Architecture

**Phase**: 1 (Design)
**Date**: 2026-03-25
**Input**: spec.md, research.md

## Overview

This document specifies all data structures (Pydantic v2 models) and SQLite schema for the Polymarket trading bot. All models include validation rules and can be serialized to JSON for storage & logging.

---

## Application Configuration

### Config Model

Located: `src/core/config.py`

```python
from pydantic import BaseModel, Field
from typing import Literal

class TradingConfig(BaseModel):
    paper_starting_balance: float = Field(
        default=1000.0,
        description="Starting balance for paper trading simulation"
    )
    gap_threshold: float = Field(
        default=0.10,
        ge=0.0, le=1.0,
        description="Gap between market price and LLM probability (e.g., 0.10 = 10%)"
    )
    max_position_pct: float = Field(
        default=0.05,
        ge=0.0, le=1.0,
        description="Max position size as % of balance (5%)"
    )
    max_position_abs: float = Field(
        default=50.0,
        ge=0.0,
        description="Absolute max position size in dollars"
    )
    max_open_positions: int = Field(
        default=5,
        ge=1,
        description="Maximum concurrent open positions"
    )
    max_markets_per_cycle: int = Field(
        default=10,
        ge=1,
        description="Max markets evaluated per poll cycle"
    )

class ModeConfig(BaseModel):
    execution: Literal["paper", "live"] = Field(
        default="paper",
        description="Execution mode: paper (simulated) or live (real orders)"
    )
    model: str = Field(
        default="openrouter/auto",
        description="LLM model string (config-driven, swappable)"
    )
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(
        default="INFO"
    )

class MarketFilterConfig(BaseModel):
    categories: list[str] = Field(
        default=["crypto", "politics", "macro"],
        description="Market categories to filter"
    )
    min_volume_usd: float = Field(
        default=10000.0,
        description="Minimum 24h volume in USD"
    )
    min_hours_remaining: int = Field(
        default=1,
        description="Minimum hours until market settlement"
    )
    max_days_remaining: int = Field(
        default=30,
        description="Maximum days until market settlement"
    )
    price_min: float = Field(
        default=0.10,
        ge=0.0, le=1.0,
        description="Minimum market price (probability)"
    )
    price_max: float = Field(
        default=0.90,
        ge=0.0, le=1.0,
        description="Maximum market price (probability)"
    )

class SchedulingConfig(BaseModel):
    poll_interval_minutes: int = Field(
        default=30,
        ge=1,
        description="Minutes between polling cycles"
    )
    reflection_time: str = Field(
        default="23:00",
        description="Time of day for daily reflection (HH:MM format)"
    )
    settlement_check_interval_minutes: int = Field(
        default=60,
        ge=1,
        description="Minutes between settlement checks"
    )

class RiskConfig(BaseModel):
    daily_loss_limit_pct: float = Field(
        default=0.15,
        ge=0.0, le=1.0,
        description="Daily loss limit as % of starting balance (15%)"
    )
    kill_switch_enabled: bool = Field(
        default=True,
        description="Enable kill switch enforcement"
    )

class APIConfig(BaseModel):
    tavily_monthly_limit: int = Field(
        default=1000,
        description="Tavily monthly search budget"
    )
    tavily_daily_budget: int = Field(
        default=30,
        description="Daily Tavily search budget (resets 24h)"
    )
    rss_fallback_enabled: bool = Field(
        default=True,
        description="Activate RSS feeds when Tavily budget exhausted"
    )
    rss_feeds: dict[str, list[str]] = Field(
        default={
            "crypto": [
                "https://coindesk.com/arc/outboundfeeds/rss/",
                "https://cointelegraph.com/rss"
            ],
            "politics": [
                "https://feeds.reuters.com/reuters/politicsNews",
                "https://rss.politico.com/politics-news.xml"
            ],
            "macro": [
                "https://feeds.reuters.com/reuters/businessNews",
                "https://feeds.reuters.com/reuters/businessNews"
            ]
        },
        description="RSS feed URLs by category"
    )
    model_requests_per_hour: int = Field(
        default=20,
        description="Rate limit: LLM requests per hour"
    )

class Config(BaseModel):
    mode: ModeConfig = Field(default_factory=ModeConfig)
    trading: TradingConfig = Field(default_factory=TradingConfig)
    market_filters: MarketFilterConfig = Field(default_factory=MarketFilterConfig)
    scheduling: SchedulingConfig = Field(default_factory=SchedulingConfig)
    risk: RiskConfig = Field(default_factory=RiskConfig)
    api: APIConfig = Field(default_factory=APIConfig)

    @classmethod
    def from_yaml_and_env(cls, yaml_path: str) -> "Config":
        """Load config from YAML + environment variable overrides."""
        import yaml
        import os

        with open(yaml_path) as f:
            data = yaml.safe_load(f)

        # Override from environment
        if os.getenv("EXECUTION_MODE"):
            data["mode"]["execution"] = os.getenv("EXECUTION_MODE")

        return cls(**data)
```

---

## Data Models (Pydantic v2)

### Market

Represents a Polymarket market.

```python
class Market(BaseModel):
    id: str = Field(..., description="Unique market ID from Polymarket")
    title: str = Field(..., description="Market title/question")
    category: str = Field(..., description="Category (crypto, politics, macro, etc.)")
    settlement_date: str = Field(..., description="Expected settlement date (ISO 8601)")
    last_seen: str = Field(..., description="Last update timestamp (ISO 8601)")
    status: Literal["open", "resolved", "cancelled"] = Field(
        default="open",
        description="Market status"
    )
    volume_24h_usd: float = Field(..., description="24h trading volume in USD")
    yes_price: float = Field(..., description="Current YES outcome price (0.0-1.0)")
    no_price: float = Field(..., description="Current NO outcome price (0.0-1.0)")
```

### ModelResponse

Represents LLM prediction response.

```python
class ModelResponse(BaseModel):
    probability: float = Field(
        ...,
        ge=0.0, le=1.0,
        description="Predicted probability (0.0-1.0)"
    )
    confidence: float = Field(
        ...,
        ge=0.0, le=1.0,
        description="Confidence in prediction"
    )
    reasoning: str = Field(..., description="Chain-of-thought reasoning")

    @validator("probability")
    def validate_probability(cls, v):
        if not (0.0 <= v <= 1.0):
            raise ValueError("Probability must be in [0.0, 1.0]")
        return v
```

### NewsSnippet

News data pulled from Tavily or RSS.

```python
class NewsSnippet(BaseModel):
    source: str = Field(..., description="Source (tavily or rss)")
    title: str = Field(..., description="Headline or feed title")
    url: str = Field(..., description="Link to article")
    relevance: float = Field(
        default=1.0,
        ge=0.0, le=1.0,
        description="Relevance score (0.0-1.0)"
    )
    snippet: str = Field(..., description="Excerpt or summary")
    published_at: str = Field(..., description="Publication date (ISO 8601)")
```

### TradeSignal

Represents a single market evaluation & trading decision.

```python
class TradeSignal(BaseModel):
    id: int = Field(default=None, description="Primary key (DB-assigned)")
    market_id: str = Field(..., description="Polymarket market ID")
    evaluated_at: str = Field(..., description="Evaluation timestamp (ISO 8601)")
    market_price: float = Field(..., description="Market price at evaluation")
    claude_probability: float = Field(..., description="LLM predicted probability")
    confidence: float = Field(..., description="LLM confidence in prediction")
    gap: float = Field(..., description="Gap between market_price and probability")
    decision: Literal["BUY_YES", "BUY_NO", "REJECTED"] = Field(
        ...,
        description="Trade decision"
    )
    rejection_reason: str | None = Field(
        default=None,
        description="Why trade was rejected (if applicable)"
    )
    reasoning: str = Field(..., description="LLM reasoning")
    news_snippets: list[NewsSnippet] = Field(
        default_factory=list,
        description="News context for evaluation"
    )
    position_size: float | None = Field(
        default=None,
        description="Dollar amount allocated to trade (if BUY)"
    )
    entry_price: float | None = Field(
        default=None,
        description="Entry price for trade (if BUY)"
    )
    execution_mode: Literal["paper", "live"] = Field(
        default="paper",
        description="Paper (simulated) or live (real)"
    )
    settled: bool = Field(
        default=False,
        description="Whether market settled"
    )
    outcome: Literal["WIN", "LOSS", "PARTIAL", "PENDING"] | None = Field(
        default=None,
        description="Trade outcome (if settled)"
    )
    pnl: float | None = Field(
        default=None,
        description="Profit/loss in dollars (if settled)"
    )
    claude_was_correct: bool | None = Field(
        default=None,
        description="Was LLM prediction correct? (if settled)"
    )
```

### DailyReflection

End-of-day analysis and strategy recommendation.

```python
class DailyReflection(BaseModel):
    id: int = Field(default=None, description="Primary key (DB-assigned)")
    reflection_date: str = Field(..., description="Reflection date (YYYY-MM-DD)")
    trades_reviewed: int = Field(..., description="Number of trades analyzed")
    settled_count: int = Field(..., description="Number of settled trades")
    win_rate: float = Field(
        ...,
        ge=0.0, le=1.0,
        description="Win rate (settled wins / settled trades)"
    )
    daily_pnl: float = Field(..., description="Daily profit/loss in dollars")
    recommendation: str = Field(
        ...,
        description="Human-readable recommendation for next day"
    )
    parameter_suggestion: dict[str, str | float] | None = Field(
        default=None,
        description="Suggested config changes (e.g., gap_threshold, position_size)"
    )
    reasoning: str = Field(..., description="LLM reasoning for recommendation")
    confidence: float = Field(
        ...,
        ge=0.0, le=1.0,
        description="Confidence in recommendation"
    )
    raw_response: str = Field(
        ...,
        description="Raw LLM response (for audit)"
    )
```

### StrategyChangelog

Audit trail of strategy parameter changes.

```python
class StrategyChange(BaseModel):
    id: int = Field(default=None, description="Primary key (DB-assigned)")
    changed_at: str = Field(..., description="Change timestamp (ISO 8601)")
    parameter_name: str = Field(..., description="Config parameter changed")
    old_value: str | float | bool = Field(..., description="Previous value")
    new_value: str | float | bool = Field(..., description="New value")
    reflection_id: int | None = Field(
        default=None,
        description="Reflection that motivated change (if any)"
    )
    human_reviewer: str = Field(
        ...,
        description="Who approved the change (username or email)"
    )
    reason: str = Field(
        ...,
        description="Why this change was made"
    )
```

### ExecutorBalance

Current balance & position state (returned by executors).

```python
class Position(BaseModel):
    market_id: str = Field(..., description="Polymarket market ID")
    outcome: Literal["YES", "NO"] = Field(..., description="Position direction")
    quantity: float = Field(..., description="Quantity owned")
    entry_price: float = Field(..., description="Entry price")
    current_price: float = Field(..., description="Current market price")
    unrealized_pnl: float = Field(..., description="Unrealized profit/loss")

class ExecutorBalance(BaseModel):
    available_balance: float = Field(..., description="Available to trade")
    total_balance: float = Field(..., description="Available + positions value")
    open_positions: list[Position] = Field(..., description="Open positions")
    daily_pnl: float = Field(..., description="Today's realized PnL")
    daily_loss_pct: float = Field(
        ...,
        ge=0.0, le=1.0,
        description="Today's loss as % of starting balance"
    )
```

---

## SQLite Schema

### Table: markets

Cached market data from Polymarket.

```sql
CREATE TABLE IF NOT EXISTS markets (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    settlement_date TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    volume_24h_usd REAL,
    yes_price REAL,
    no_price REAL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
```

### Table: trade_signals

All market evaluations (trades & rejections).

```sql
CREATE TABLE IF NOT EXISTS trade_signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    market_id TEXT NOT NULL,
    evaluated_at TEXT NOT NULL,
    market_price REAL NOT NULL,
    claude_probability REAL NOT NULL,
    confidence REAL NOT NULL,
    gap REAL NOT NULL,
    decision TEXT NOT NULL,
    rejection_reason TEXT,
    reasoning TEXT NOT NULL,
    news_snippets TEXT,  -- JSON
    position_size REAL,
    entry_price REAL,
    execution_mode TEXT NOT NULL DEFAULT 'paper',
    settled BOOLEAN NOT NULL DEFAULT 0,
    outcome TEXT,
    pnl REAL,
    claude_was_correct BOOLEAN,
    created_at TEXT NOT NULL,
    FOREIGN KEY (market_id) REFERENCES markets(id)
);
```

### Table: daily_reflections

Daily performance analysis & recommendations.

```sql
CREATE TABLE IF NOT EXISTS daily_reflections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reflection_date TEXT NOT NULL UNIQUE,
    trades_reviewed INTEGER NOT NULL,
    settled_count INTEGER NOT NULL,
    win_rate REAL NOT NULL,
    daily_pnl REAL NOT NULL,
    recommendation TEXT NOT NULL,
    parameter_suggestion TEXT,  -- JSON
    reasoning TEXT NOT NULL,
    confidence REAL NOT NULL,
    raw_response TEXT NOT NULL,
    created_at TEXT NOT NULL
);
```

### Table: strategy_changelog

Audit of all parameter changes.

```sql
CREATE TABLE IF NOT EXISTS strategy_changelog (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    changed_at TEXT NOT NULL,
    parameter_name TEXT NOT NULL,
    old_value TEXT NOT NULL,
    new_value TEXT NOT NULL,
    reflection_id INTEGER,
    human_reviewer TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (reflection_id) REFERENCES daily_reflections(id)
);
```

### Table: schema_version

Track applied migrations.

```sql
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);
```

---

## Validation Rules

### TradeSignal Constraints
- `gap` MUST be in [0.0, 1.0]
- `decision` = "REJECTED" if gap < gap_threshold OR probability invalid
- `rejection_reason` MUST be populated if decision = "REJECTED"
- `position_size` MUST be in [0.01, max_position_abs]
- If `settled` = true, then `outcome` and `pnl` MUST be populated

### DailyReflection Constraints
- `reflection_date` MUST be unique (one per calendar day)
- `win_rate` = settled_wins / settled_count (0.0 if no settled trades)
- `daily_pnl` = sum of pnls for trades settled that day
- `confidence` MUST be in [0.0, 1.0]

### Config Constraints
- `gap_threshold` MUST be in [0.0, 1.0]
- `max_position_pct` MUST be in [0.0, 1.0]
- `daily_loss_limit_pct` MUST be in [0.0, 1.0]
- `execution` MUST be "paper" unless EXECUTION_MODE env var = "live"

---

## Migration Files

### 001_initial.sql

```sql
-- Initial schema creation
CREATE TABLE IF NOT EXISTS markets (
    -- [as above]
);
CREATE TABLE IF NOT EXISTS trade_signals (
    -- [as above]
);
CREATE TABLE IF NOT EXISTS daily_reflections (
    -- [as above]
);
CREATE TABLE IF NOT EXISTS strategy_changelog (
    -- [as above]
);
CREATE TABLE IF NOT EXISTS schema_version (
    -- [as above]
);

INSERT INTO schema_version (version, applied_at) VALUES (1, datetime('now'));
```

### 002_indexes_and_cache.sql

```sql
-- Performance indexes
CREATE INDEX IF NOT EXISTS idx_trade_signals_market_id ON trade_signals(market_id);
CREATE INDEX IF NOT EXISTS idx_trade_signals_evaluated_at ON trade_signals(evaluated_at);
CREATE INDEX IF NOT EXISTS idx_trade_signals_decision ON trade_signals(decision);
CREATE INDEX IF NOT EXISTS idx_trade_signals_executed_at ON trade_signals(execution_mode, evaluated_at);
CREATE INDEX IF NOT EXISTS idx_daily_reflections_date ON daily_reflections(reflection_date);
CREATE INDEX IF NOT EXISTS idx_strategy_changelog_reflection ON strategy_changelog(reflection_id);

INSERT INTO schema_version (version, applied_at) VALUES (2, datetime('now'));
```

---

## Summary

This data model enforces:
- **Type Safety**: All Pydantic v2 models with validation rules
- **Auditability**: Every decision logged (trade_signals), every reflection stored, every config change tracked
- **Persistence**: SQLite single source of truth; no in-memory state without DB backing
- **Testability**: Models are simple data classes; easily mocked in tests
- **Phase 2 Readiness**: Paper & live trades use identical schema; execution_mode is metadata only

