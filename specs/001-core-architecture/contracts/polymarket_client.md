# Contract: PolymarketClient Interface

**Purpose**: Adapter for Polymarket REST API (read-only in Phase 1)
**Location**: `src/data/polymarket_client.py`
**API Endpoint**: `https://gamma-api.polymarket.com`
**Authentication**: None (public REST API)

## Interface Specification

```python
from abc import ABC, abstractmethod
from src.core.models import Market

class PolymarketClient(ABC):
    """Abstract Polymarket market data interface."""

    @abstractmethod
    async def get_markets(
        self,
        category: str = None,
        limit: int = 100
    ) -> list[Market]:
        """
        Fetch markets from Polymarket.

        Args:
            category: Optional category filter (crypto, politics, macro)
            limit: Max markets to return

        Returns:
            List of Market objects
            Empty list if API error (logged, not raised)

        Raises:
            APIError: If connection fails after retries
        """
        ...

    @abstractmethod
    async def get_market(self, market_id: str) -> Market | None:
        """
        Fetch a specific market by ID.

        Args:
            market_id: Polymarket market ID

        Returns:
            Market object or None if not found
        """
        ...

    @abstractmethod
    async def get_order_book(self, market_id: str) -> dict:
        """
        Fetch order book (bids/asks) for a market.

        Returns:
            {
                'market_id': str,
                'yes': {'bid': float, 'ask': float, 'last': float},
                'no': {'bid': float, 'ask': float, 'last': float},
                'volume_24h': float,
                'timestamp': str
            }
        """
        ...
```

## Implementation (Polymarket REST API)

**Base URL**: `https://gamma-api.polymarket.com`

### GET /markets

```python
async def get_markets(
    self,
    category: str = None,
    limit: int = 100
) -> list[Market]:
    """Fetch markets from Polymarket."""

    params = {
        "limit": limit,
        "closed": False  # Only open markets
    }

    if category:
        params["category"] = category

    try:
        async with self.session.get(
            f"{self.base_url}/markets",
            params=params,
            timeout=aiohttp.ClientTimeout(total=10)
        ) as resp:
            if resp.status == 200:
                data = await resp.json()

                return [
                    Market(
                        id=m["id"],
                        title=m["question"],
                        category=m.get("category", ""),
                        settlement_date=m.get("endDate", ""),
                        last_seen=datetime.now().isoformat(),
                        status="open",
                        volume_24h_usd=float(m.get("volume24h", 0)),
                        yes_price=float(m.get("yesPrice", 0.5)),
                        no_price=float(m.get("noPrice", 0.5))
                    )
                    for m in data
                ]
            elif resp.status == 429:
                # Rate limited
                logger.warning("Polymarket rate limit hit")
                return []
            else:
                logger.error(f"Polymarket API error {resp.status}")
                return []

    except asyncio.TimeoutError:
        logger.warning("Polymarket API timeout")
        return []
    except Exception as e:
        logger.error(f"Polymarket API error: {e}")
        return []
```

### GET /markets/{id}

```python
async def get_market(self, market_id: str) -> Market | None:
    """Fetch single market by ID."""

    try:
        async with self.session.get(
            f"{self.base_url}/markets/{market_id}",
            timeout=aiohttp.ClientTimeout(total=5)
        ) as resp:
            if resp.status == 200:
                m = await resp.json()
                return Market(
                    id=m["id"],
                    title=m["question"],
                    category=m.get("category", ""),
                    settlement_date=m.get("endDate", ""),
                    last_seen=datetime.now().isoformat(),
                    status="open",
                    volume_24h_usd=float(m.get("volume24h", 0)),
                    yes_price=float(m.get("yesPrice", 0.5)),
                    no_price=float(m.get("noPrice", 0.5))
                )
            elif resp.status == 404:
                return None
            else:
                logger.error(f"Polymarket get_market error {resp.status}")
                return None

    except Exception as e:
        logger.error(f"Polymarket get_market error: {e}")
        return None
```

### GET /markets/{id}/orderbook

```python
async def get_order_book(self, market_id: str) -> dict:
    """Fetch order book for market."""

    try:
        async with self.session.get(
            f"{self.base_url}/markets/{market_id}/orderbook",
            timeout=aiohttp.ClientTimeout(total=5)
        ) as resp:
            if resp.status == 200:
                data = await resp.json()

                return {
                    "market_id": market_id,
                    "yes": {
                        "bid": float(data.get("yesBid", 0)),
                        "ask": float(data.get("yesAsk", 0)),
                        "last": float(data.get("yesLast", 0))
                    },
                    "no": {
                        "bid": float(data.get("noBid", 0)),
                        "ask": float(data.get("noAsk", 0)),
                        "last": float(data.get("noLast", 0))
                    },
                    "volume_24h": float(data.get("volume24h", 0)),
                    "timestamp": datetime.now().isoformat()
                }
            else:
                logger.warning(f"Order book fetch failed: {resp.status}")
                return {}

    except Exception as e:
        logger.error(f"Order book error: {e}")
        return {}
```

## Error Handling Contract

| Error | Behavior |
|-------|----------|
| Network timeout | Log warning, return empty list/None, pipeline continues |
| 429 (rate limit) | Log warning, sleep 1s, retry once |
| 404 (not found) | Return None, not an error |
| 500-599 (server error) | Log error, sleep 5s, retry once |
| Invalid JSON | Log error, return empty, continue |

**All errors are logged but never raised**. The probability engine continues without market data (probability defaults to 0.5, neutral).

## Caching & Debouncing

Polymarket API is publicly available but can have rate limits during high traffic. Implement client-side debouncing:

```python
class PolymarketClient:
    def __init__(self, session: aiohttp.ClientSession, cache_ttl: int = 300):
        self.session = session
        self.cache = {}  # {market_id: (data, timestamp)}
        self.cache_ttl = cache_ttl  # 5 minutes

    async def get_market(self, market_id: str) -> Market | None:
        """Get market from cache if fresh, else fetch."""

        cached_at = self.cache.get(market_id, (None, 0))[1]
        if time.time() - cached_at < self.cache_ttl:
            return self.cache[market_id][0]

        # Fetch from API
        market = await self._fetch_market(market_id)
        self.cache[market_id] = (market, time.time())
        return market
```

**Cache TTL**: 5 minutes (balance freshness vs. API load)

## Testing Contract

```python
@pytest.mark.asyncio
async def test_polymarket_get_markets():
    """Polymarket returns list of Markets."""
    client = PolymarketClient(mock_session)
    markets = await client.get_markets(limit=10)
    assert isinstance(markets, list)
    assert all(isinstance(m, Market) for m in markets)

@pytest.mark.asyncio
async def test_polymarket_rate_limit():
    """429 response handled gracefully."""
    client = PolymarketClient(mock_session_429)
    markets = await client.get_markets()
    assert markets == []  # Empty, not error

@pytest.mark.asyncio
async def test_polymarket_not_found():
    """404 returns None."""
    client = PolymarketClient(mock_session)
    market = await client.get_market("nonexistent-id")
    assert market is None

@pytest.mark.asyncio
async def test_polymarket_timeout():
    """Timeout handled gracefully."""
    client = PolymarketClient(mock_session_timeout)
    markets = await client.get_markets()
    assert markets == []  # Empty, not error
```

## Phase 2: Live Trading Integration

In Phase 2 (live executor), additional methods will be needed:

```python
# Future methods (not implemented Phase 1)
async def place_order(self, market_id: str, outcome: str, size: float, price: float) -> str:
    """Place real order; returns order ID."""
    ...

async def get_positions(self) -> list[Position]:
    """Get user's open positions."""
    ...

async def cancel_order(self, order_id: str) -> bool:
    """Cancel an order."""
    ...
```

Phase 1 implementation includes only read methods (get_markets, get_market, get_order_book).

