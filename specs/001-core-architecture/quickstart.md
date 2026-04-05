# Quickstart: Core Architecture Setup & Run

**Phase**: 1 (Design)
**Date**: 2026-03-25
**Duration**: ~30 minutes to setup & first run

## Prerequisites

- Docker & Docker Compose installed (tested with Docker 20.10+, Compose 2.0+)
- Python 3.10+ (for local development, optional)
- Git
- API keys (get during setup):
  - OpenRouter (free tier available)
  - Tavily (free tier: 1k searches/month)
  - Polymarket (public API, no key needed)
  - Polygon RPC (optional for Phase 2, use public endpoint)

## 1. Clone & Setup Directory

```bash
cd /path/to/polymarket-bot
cp .env.example .env
cp config.example.yaml config.yaml
```

## 2. Configure Environment & Secrets

Edit `.env` with your API keys:

```bash
# .env
OPENROUTER_API_KEY=sk-or-XXXXXXXXXXXXX
TAVILY_API_KEY=tvly-XXXXXXXXXXXXX
DB_PATH=/app/data/polymarket.db
POLYMARKET_API_KEY=        # (not needed Phase 1)
WALLET_PRIVATE_KEY=        # (not needed Phase 1)
POLYGON_RPC_URL=           # (not needed Phase 1)
```

### Getting API Keys

**OpenRouter** (Open your LLM model preference)
1. Go to https://openrouter.ai
2. Sign up / log in
3. Create API key in dashboard
4. Free tier available (no credit card required)

**Tavily** (News search)
1. Go to https://tavily.com
2. Sign up
3. Create API key (free tier: 1000 searches/month)

**Polymarket** (Market data)
- Public REST API, no authentication needed

## 3. Configure Application Settings

Edit `config.yaml` for trading parameters:

```yaml
mode:
    execution: "paper"      # MUST be "paper" Phase 1
    model: "openrouter/auto"
    log_level: "INFO"

trading:
    paper_starting_balance: 1000.0
    gap_threshold: 0.10        # 10% gap required to trade
    max_position_pct: 0.05     # Max 5% of balance per trade
    max_position_abs: 50.0      # Max $50 per trade
    max_open_positions: 5
    max_markets_per_cycle: 10   # Evaluate top 10 markets each cycle

market_filters:
    categories: ["crypto", "politics", "macro"]
    min_volume_usd: 10000
    min_hours_remaining: 1
    max_days_remaining: 30
    price_min: 0.10
    price_max: 0.90

scheduling:
    poll_interval_minutes: 30       # Run evaluation every 30 min
    reflection_time: "23:00"        # Daily reflection at 11 PM
    settlement_check_interval_minutes: 60

risk:
    daily_loss_limit_pct: 0.15     # Halt if lose 15% in a day
    kill_switch_enabled: true

api:
    tavily_monthly_limit: 1000
    tavily_daily_budget: 30
    rss_fallback_enabled: true
    rss_feeds:
        crypto:
            - "https://coindesk.com/arc/outboundfeeds/rss/"
            - "https://cointelegraph.com/rss"
        politics:
            - "https://feeds.reuters.com/reuters/politicsNews"
            - "https://rss.politico.com/politics-news.xml"
        macro:
            - "https://feeds.reuters.com/reuters/businessNews"
    model_requests_per_hour: 20
```

## 4. Build & Start Container

```bash
# Build image and start container (background)
make build

# Verify container is running
docker-compose ps

# Check logs
make logs
```

**Expected output** (logs):
```
2026-03-25 12:34:56,789 INFO    Reading config from /app/config.yaml
2026-03-25 12:34:56,790 INFO    Initializing database...
2026-03-25 12:34:56,791 INFO    Running migrations...
2026-03-25 12:34:56,792 INFO    Migration 001_initial applied
2026-03-25 12:34:56,793 INFO    Migration 002_indexes_and_cache applied
2026-03-25 12:34:56,794 INFO    Starting scheduler...
2026-03-25 12:34:56,795 INFO    Scheduler started; next poll in 30 minutes
```

Health check should pass:
```bash
docker-compose exec gamba sh -c 'pgrep -f "python.*main.py" && echo "Healthy"'
```

## 5. Run First Evaluation Cycle

By default, polling happens every 30 minutes. To test immediately:

**Option A**: Modify config.yaml temporarily:
```yaml
scheduling:
    poll_interval_minutes: 1  # Run every 1 minute
```

Then restart:
```bash
make clean
make build
```

**Option B**: Trigger manually via CLI:
```bash
# Later Phase 1: Add CLI command
# make cli -- --command=poll-once
```

Wait for first cycle to complete. Watch logs:

```bash
make logs | grep -E "evaluated|decided|rejected"
```

**Expected output**:
```
2026-03-25 12:35:01,456 INFO    poll_cycle_started
2026-03-25 12:35:02,123 INFO    Fetched 47 markets from Polymarket
2026-03-25 12:35:02,124 INFO    Filtering markets by category...
2026-03-25 12:35:02,125 INFO    Selected 10 markets for evaluation
2026-03-25 12:35:03,500 INFO    market_id=XXX evaluated; probability=0.65, market_price=0.58, gap=0.07
2026-03-25 12:35:03,501 INFO    decision=REJECTED; gap_too_small
2026-03-25 12:35:05,234 INFO    market_id=YYY evaluated; probability=0.72, market_price=0.45, gap=0.27
2026-03-25 12:35:05,235 INFO    decision=BUY_YES; position_size=$45.00
2026-03-25 12:35:05,236 INFO    trade_signal recorded; trade_signals.id=1
2026-03-25 12:35:10,789 INFO    poll_cycle_completed; evaluated=10, traded=1, rejected=9
```

## 6. Verify Database

Check that trade_signals table is populated:

```bash
# Open shell in container
make shell

# Inside container
sqlite3 /app/data/polymarket.db

# SQL queries
> SELECT COUNT(*) FROM trade_signals;
1

> SELECT * FROM trade_signals WHERE decision = 'BUY_YES';
1|XXX|2026-03-25T12:35:05|0.45|0.72|0.62|0.27|BUY_YES|...|${35,45.00|0.45|paper|0|NULL|NULL|NULL

> SELECT COUNT(*) FROM daily_reflections;
0   # (reflection happens at 23:00)
```

## 7. Check Logs Directory

Logs are written to container's `/app/logs` and mounted to host's `./logs`:

```bash
tail -f ./logs/bot.log | jq .  # If logs are JSON-formatted

# Or plain text
tail -f ./logs/bot.log
```

Sample log entry (JSON structured):
```json
{
  "timestamp": "2026-03-25T12:35:05Z",
  "level": "INFO",
  "event": "trade_signal_created",
  "market_id": "XXX",
  "decision": "BUY_YES",
  "probability": 0.72,
  "market_price": 0.45,
  "gap": 0.27,
  "position_size": 45.00,
  "execution_mode": "paper"
}
```

## 8. Run Tests

```bash
make test

# Output
collected 47 items

tests/test_config.py::test_config_loads_yaml PASSED
tests/test_polymarket_client.py::test_get_markets PASSED
tests/test_market_client.py::test_predict_probability PASSED
tests/test_paper_executor.py::test_execute_trade PASSED
tests/test_decision_engine.py::test_kill_switch_triggers PASSED
...

===== 47 passed in 3.25s =====
```

All tests must pass before proceeding.

## 9. Monitor for 24 Hours

Let the bot run for at least 24 hours to collect:
- Multiple polling cycles
- Daily reflection (at 23:00)
- Settlement outcomes (if any markets settled)

Use the CLI to check progress:

```bash
# Phase 1 later: Add CLI commands
# make cli -- --command=summary
# make cli -- --command=export-trades
```

Manual check:
```bash
make shell
sqlite3 /app/data/polymarket.db
> SELECT COUNT(*) FROM trade_signals WHERE evaluated_at > datetime('now', '-24 hours');
48

> SELECT win_rate FROM daily_reflections WHERE reflection_date = date('now');
NULL  # (today's reflection hasn't run yet; set reflection_time earlier if testing)
```

## 10. Prepare for 30-Day Burn-In

Constitution requires minimum 30 days + 200 logged trades before Phase 2 (live).

**Tracking**:
- [ ] Day 1-7: Initial signal quality validation
- [ ] Day 8-14: Reflection recommendations reviewed
- [ ] Day 15-20: Strategy adjustments applied (if needed)
- [ ] Day 21-30: Final performance verification, 200+ trades logged

**Success Criteria**:
- ✅ 200+ trade signals logged
- ✅ Process uptime >95%
- ✅ No crashes (monitored via health check)
- ✅ Kill switch tested (at least once)
- ✅ Daily reflections generated (30+ daily records)
- ✅ Win rate >40% (suggested guideline)

At Day 30, review results before approving Phase 2 transition.

## Common Issues

### Issue: Container won't start
```
ERROR: Can't find .env or error in YAML
```
**Fix**: Verify .env and config.yaml exist and are syntactically correct
```bash
python -m yaml config.yaml
```

### Issue: Polymarket API timeout
```
WARNING Polymarket API timeout
```
**Fix**: Transient; bot retries automatically. Check logs for persistent failures.

### Issue: OOM (Out of Memory)
```
Container killed
```
**Fix**: Reduce max_markets_per_cycle or increase Docker memory limit
```bash
# In docker-compose.yml
services:
    gamba:
        mem_limit: 512m
```

### Issue: Kill switch triggered immediately
```
KILL_SWITCH_TRIGGERED; daily_loss: 0.20
```
**Fix**: Day 1 if starting balance is low. Increase paper_starting_balance in config.yaml:
```yaml
trading:
    paper_starting_balance: 5000.0
```

## Makefile Reference

```bash
make run          # Run local Python (requires venv)
make build        # Build image + start container
make logs         # Tail container logs
make test         # Run unittest suite
make shell        # Open shell inside container
make clean        # Stop + remove container + volumes
make help         # Show all targets
```

## Next Steps (Phase Tasks)

After successful quickstart:

1. **Tasks Phase** (sprints)
   - Implement remaining modules (data layer, intelligence, memory)
   - Add CLI for reports
   - Add integration tests

2. **30-Day Burn-In**
   - Run continuously
   - Monitor daily reflections
   - Track win rate & PnL

3. **Phase 2 Approval**
   - Review 30-day performance
   - Upgrade config to openrouter/claude-3-opus (paid model)
   - Implement LiveExecutor (Polymarket CLOB API)
   - Switch execution mode: "paper" → "live"

---

**Status**: Ready for Phase 1.0 development. All prerequisites validated.

