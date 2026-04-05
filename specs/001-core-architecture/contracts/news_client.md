# Contract: NewsClient Interface

**Purpose**: Abstract news data layer (Tavily primary + RSS fallback)
**Location**: `src/data/news_client.py`
**Implementations**: Tavily SDK, feedparser RSS

## Interface Specification

```python
from abc import ABC, abstractmethod
from src.core.models import NewsSnippet

class NewsClient(ABC):
    """Abstract news source interface."""

    @abstractmethod
    async def search(
        self,
        query: str,
        category: str
    ) -> list[NewsSnippet]:
        """
        Search for news relevant to market.

        Args:
            query: Market title/search terms
            category: Market category (crypto, politics, macro)

        Returns:
            List of NewsSnippets (up to 5, sorted by relevance)
            Empty list if no results (not an error)

        Raises:
            APIError: If API fails (logging but pipeline continues)
        """
        ...
```

## Tavily Implementation (Primary)

**API**: Tavily Python SDK
**Free tier**: 1,000 searches/month (sufficient for Phase 1)
**Auth**: TAVILY_API_KEY env var

### Usage

```python
from tavily import TavilyClient

class TavilyNewsClient(NewsClient):
    def __init__(self, api_key: str, daily_budget: int = 30):
        self.client = TavilyClient(api_key=api_key)
        self.daily_budget = daily_budget
        self.daily_count = 0
        self.budget_reset_time = datetime.now()

    async def search(self, query: str, category: str) -> list[NewsSnippet]:
        # Check daily budget
        if datetime.now() - self.budget_reset_time > timedelta(hours=24):
            self.daily_count = 0
            self.budget_reset_time = datetime.now()

        if self.daily_count >= self.daily_budget:
            # Budget exhausted; return empty (orchestrator activates RSS fallback)
            return []

        try:
            results = self.client.search(
                query,
                max_results=5,
                include_answer=False,
                search_depth="basic"
            )

            self.daily_count += 1

            return [
                NewsSnippet(
                    source="tavily",
                    title=r["title"],
                    url=r["url"],
                    snippet=r["snippet"],
                    relevance=r.get("score", 0.5),
                    published_at=datetime.now().isoformat()
                )
                for r in results["results"]
            ]
        except Exception as e:
            # Log but don't raise; fallback will handle
            logger.warning(f"Tavily search failed: {e}")
            return []
```

## RSS Fallback Implementation

**Library**: feedparser
**Cost**: Free (no API key)
**Activation**: Automatic when Tavily budget exhausted or API errors

### Usage

```python
import feedparser
from datetime import datetime, timedelta

class RSSNewsClient(NewsClient):
    def __init__(self, feeds: dict[str, list[str]]):
        self.feeds = feeds  # {category: [feed_urls]}

    async def search(self, query: str, category: str) -> list[NewsSnippet]:
        """Search relevant RSS feeds for category."""

        feeds_to_check = self.feeds.get(category, [])
        results = []

        for feed_url in feeds_to_check:
            try:
                parsed = feedparser.parse(feed_url)

                # Filter entries:  recent & matching query terms
                recent = [
                    e for e in parsed.entries
                    if parse_iso8601(e.published) > datetime.now() - timedelta(days=7)
                    and (query.lower() in e.title.lower() or
                         query.lower() in e.get("summary", "").lower())
                ]

                for entry in recent[:3]:  # up to 3 per feed
                    results.append(NewsSnippet(
                        source="rss",
                        title=entry.title,
                        url=entry.link,
                        snippet=entry.get("summary", "")[:200],
                        relevance=0.5,  # RSS has no score; neutral
                        published_at=entry.published
                    ))

            except Exception as e:
                logger.warning(f"RSS feed {feed_url} failed: {e}")
                continue

        return results[:5]  # return up to 5 total
```

## NewsClient Orchestrator

The orchestrator (in `news_client.py`) wraps both implementations:

```python
class NewsClientOrchestrator(NewsClient):
    """Tries Tavily first; falls back to RSS if budget exhausted or error."""

    def __init__(
        self,
        tavily_api_key: str,
        rss_feeds: dict[str, list[str]],
        tavily_daily_budget: int = 30,
        rss_fallback_enabled: bool = True
    ):
        self.tavily = TavilyNewsClient(tavily_api_key, tavily_daily_budget)
        self.rss = RSSNewsClient(rss_feeds)
        self.rss_fallback_enabled = rss_fallback_enabled

    async def search(self, query: str, category: str) -> list[NewsSnippet]:
        """Try Tavily; fallback to RSS if needed."""

        # Try Tavily first
        results = await self.tavily.search(query, category)

        if results:
            return results

        # Tavily budget exhausted or no results
        if self.rss_fallback_enabled:
            logger.info("Tavily budget exhausted; using RSS fallback")
            results = await self.rss.search(query, category)

        return results
```

## Error Handling Contract

| Scenario | Behavior |
|----------|----------|
| Tavily API unavailable | Log warning, return [] |
| Tavily budget exhausted | Return [], orchestrator triggers RSS |
| RSS feed timeout | Log warning, skip feed, continue |
| No news found (empty results) | Return [], signal generation continues with empty news context |
| Invalid feed URL | Log warning, skip |
| Network error | Backoff + retry once, then fallback |

## Testing Contract

```python
@pytest.mark.asyncio
async def test_tavily_search():
    """Tavily returns NewsSnippets."""
    client = MockTavilyNewsClient(results=[...])
    results = await client.search("Bitcoin", "crypto")
    assert len(results) <= 5
    assert all(isinstance(r, NewsSnippet) for r in results)

@pytest.mark.asyncio
async def test_rss_fallback():
    """RSS activates when Tavily budget exhausted."""
    orchestrator = NewsClientOrchestrator(...)
    orchestrator.tavily.daily_count = 30  # budget spent
    results = await orchestrator.search(...)
    # Verify RSS feed was called

@pytest.mark.asyncio
async def test_news_empty_results():
    """Empty news doesn't crash signal generation."""
    client = MockNewsClient(results=[])
    results = await client.search(...)
    assert results == []
    # Verify probability engine handles gracefully
```

## Configuration

```yaml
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
```

## Phase 1 vs Phase 2

**Phase 1**: Tavily free tier (1k/month)
**Phase 2**: Upgrade Tavily to paid tier (higher limits) OR switch to NewsAPI.org (broader coverage)

Code change required: Replace Tavily client; orchestrator remains unchanged.

