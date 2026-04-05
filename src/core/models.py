"""
Pydantic v2 models for gamba trading bot.

All cross-layer data structures are defined here using Pydantic v2 for runtime validation,
type safety, and serialization.
"""

from pydantic import BaseModel, Field, ConfigDict
from typing import Literal, Optional
from datetime import datetime


# ===== Configuration Models =====

class ModeConfig(BaseModel):
    """Execution and logging configuration."""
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


class TradingConfig(BaseModel):
    """Trading parameters and position sizing."""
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


class MarketFilterConfig(BaseModel):
    """Market filtering criteria."""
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
    """Scheduling parameters for polling and reflection."""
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
    """Risk management parameters."""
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
    """External API configuration."""
    model_config = ConfigDict(protected_namespaces=())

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
    """Main application configuration."""
    mode: ModeConfig = Field(default_factory=ModeConfig)
    trading: TradingConfig = Field(default_factory=TradingConfig)
    market_filters: MarketFilterConfig = Field(default_factory=MarketFilterConfig)
    scheduling: SchedulingConfig = Field(default_factory=SchedulingConfig)
    risk: RiskConfig = Field(default_factory=RiskConfig)
    api: APIConfig = Field(default_factory=APIConfig)


# ===== Data Models =====

class Market(BaseModel):
    """Represents a Polymarket market."""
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


class ModelResponse(BaseModel):
    """Represents LLM prediction response."""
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


class NewsSnippet(BaseModel):
    """News data pulled from Tavily or RSS."""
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


class TradeSignal(BaseModel):
    """Represents a single market evaluation & trading decision."""
    market_id: str = Field(..., description="Polymarket ID")
    signal: Literal["BUY_YES", "BUY_NO", "PASS"] = Field(
        ..., description="Trade signal decision"
    )
    probability: float = Field(..., description="Model probability")
    position_size_usd: float = Field(..., description="Position size in USD")
    reasoning: str = Field(..., description="Decision reasoning")


class SavedTradeSignal(BaseModel):
    """Represents a trade signal as stored in database (includes settlement info)."""
    id: int = Field(..., description="Database ID")
    market_id: str = Field(..., description="Polymarket ID")
    signal: str = Field(..., description="Trade signal decision")
    probability: float = Field(..., description="Model probability")
    position_size_usd: float = Field(..., description="Position size in USD")
    reasoning: str = Field(..., description="Decision reasoning")
    settled: bool = Field(default=False, description="Whether market settled")
    outcome: Optional[str] = Field(default=None, description="Settlement outcome (WIN/LOSS/PARTIAL)")
    pnl: Optional[float] = Field(default=None, description="Profit/loss if settled")


class ExecutionResult(BaseModel):
    """Result of trade execution."""
    market_id: str = Field(..., description="Polymarket ID")
    signal: str = Field(..., description="Original signal")
    status: Literal["success", "failed", "skipped"] = Field(...)
    order_id: Optional[str] = None
    pnl: Optional[float] = None
    message: str = Field(default="", description="Execution notes")


class DailyReflection(BaseModel):
    """Daily reflection on trading performance."""
    date: str = Field(..., description="Date (YYYY-MM-DD)")
    trades_count: int = Field(default=0, description="Number of trades evaluated")
    wins: int = Field(default=0, description="Number of winning trades")
    losses: int = Field(default=0, description="Number of losing trades")
    pnl: float = Field(default=0.0, description="Daily profit/loss in dollars")
    win_rate: float = Field(
        default=0.0,
        ge=0.0, le=1.0,
        description="Win rate as decimal (0.0 to 1.0)"
    )
    recommendation: str = Field(..., description="Strategy adjustment recommendation")
    reasoning: str = Field(..., description="LLM reasoning for recommendation")
    confidence: Literal["low", "medium", "high"] = Field(
        default="medium",
        description="Confidence level in recommendation"
    )
    raw_response: str = Field(..., description="Raw LLM response (for audit)")
    parameter_suggestion: Optional[dict] = Field(
        default=None,
        description="Suggested config changes (e.g., gap_threshold, position_size)"
    )


class Position(BaseModel):
    """Represents an open trading position."""
    market_id: str = Field(..., description="Polymarket market ID")
    outcome: Literal["YES", "NO"] = Field(..., description="Position direction")
    quantity: float = Field(..., description="Quantity owned")
    entry_price: float = Field(..., description="Entry price")
    current_price: float = Field(..., description="Current market price")
    unrealized_pnl: float = Field(..., description="Unrealized profit/loss")


class ExecutorBalance(BaseModel):
    """Current balance & position state (returned by executors)."""
    available_balance: float = Field(..., description="Available to trade")
    total_balance: float = Field(..., description="Available + positions value")
    open_position_count: int = Field(default=0, description="Number of open positions")
    daily_pnl: float = Field(..., description="Today's realized PnL")
    daily_loss_pct: float = Field(
        ...,
        ge=0.0, le=1.0,
        description="Today's loss as % of starting balance"
    )


class ProbabilityEstimate(BaseModel):
    """Simple probability estimate (used in decision engine)."""
    probability: float = Field(
        ...,
        ge=0.0, le=1.0,
        description="Probability estimate (0.0-1.0)"
    )


class StrategyChange(BaseModel):
    """Records strategy parameter changes based on reflection."""
    date: str = Field(..., description="Change date (ISO 8601)")
    parameter: str = Field(..., description="Parameter name (e.g., gap_threshold)")
    old_value: float = Field(...)
    new_value: float = Field(...)
    reason: str = Field(..., description="Rationale for change")
