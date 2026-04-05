"""
Failing tests for NewsClient (RED phase).

These tests define the expected behavior of the NewsClient class.
They will FAIL until news_client.py is implemented.
"""

import pytest
import json
from pathlib import Path
from unittest.mock import AsyncMock, patch, MagicMock
from src.data.news_client import NewsClient


class TestNewsClientBudgetAndFallback:
    """Test news client budget tracking and fallback logic."""

    @pytest.fixture
    def tavily_response(self):
        """Load sample Tavily API response."""
        fixture_path = Path(__file__).parent.parent / "fixtures" / "sample_tavily_response.json"
        with open(fixture_path) as f:
            return json.load(f)

    @pytest.fixture
    def rss_response(self):
        """Load sample RSS feed response."""
        fixture_path = Path(__file__).parent.parent / "fixtures" / "sample_rss_feeds.json"
        with open(fixture_path) as f:
            return json.load(f)

    @pytest.mark.asyncio
    async def test_tavily_called_when_budget_available(self, tavily_response):
        """
        Test: Tavily is called when daily budget is available.

        Scenario:
        - Daily Tavily budget is 30 (from config)
        - Client has used 5 searches so far
        - Budget remaining: 25
        - Request new search

        Expected: Tavily called, results returned (not fallback to RSS)
        """
        client = NewsClient(daily_budget=30, used_today=5)

        # Mock Tavily API response
        with patch.object(client, '_search_tavily', new_callable=AsyncMock) as mock_tavily:
            # Format response as list of dicts with source field
            mock_tavily.return_value = [
                {"source": "tavily", "title": result["title"], "url": result["url"]}
                for result in tavily_response["results"][:3]
            ]

            result = await client.search("bitcoin forecast", use_tavily=True, fallback_to_rss=False)

        assert result is not None
        assert len(result) > 0
        assert result[0].get("source") == "tavily"
        # Budget should be incremented
        assert client.used_today == 6

    @pytest.mark.asyncio
    async def test_rss_fallback_on_budget_exhausted(self, rss_response):
        """
        Test: Falls back to RSS when Tavily budget exhausted.

        Scenario:
        - Daily Tavily budget is 30
        - Client has used all 30 searches today
        - Request new search

        Expected: RSS feeds searched instead, results returned from RSS
        """
        client = NewsClient(daily_budget=30, used_today=30)

        # Mock RSS client search
        with patch.object(client.rss_client, 'search', new_callable=AsyncMock) as mock_rss:
            # Format RSS response
            mock_rss.return_value = [
                MagicMock(
                    source=item["source"],
                    title=item["title"],
                    url=item["link"]
                )
                for item in rss_response[:3]
            ]

            result = await client.search("bitcoin", fallback_to_rss=True)

        assert result is not None
        assert len(result) > 0
        # Results should be from RSS feeds
        assert all(r.get("source") in ["CoinDesk", "The Block", "CoinTelegraph"] for r in result)

    @pytest.mark.asyncio
    async def test_cache_returns_if_fresh(self):
        """
        Test: Cache returns results if query was searched recently.

        Scenario:
        - Search for "bitcoin price forecast"
        - Wait (no time actually passes in test)
        - Search for same query again within cache TTL (e.g., 30 min)

        Expected:
        - First search: calls API
        - Second identical search: returns cached results (no API call)
        - Budget not incremented for second search
        """
        client = NewsClient(daily_budget=30)

        # Mock Tavily for first search
        with patch.object(client, '_search_tavily', new_callable=AsyncMock) as mock_tavily:
            mock_tavily.return_value = [
                {"source": "tavily", "title": "Test Bitcoin Article", "url": "https://example.com"}
            ]

            # First search
            result1 = await client.search("bitcoin price forecast")
            initial_budget = client.remaining_budget()
            initial_used = client.used_today

        # Second search (should be cached, no API call)
        result2 = await client.search("bitcoin price forecast")
        new_budget = client.remaining_budget()
        new_used = client.used_today

        # Should use same budget (cache hit, no API call)
        assert initial_budget == new_budget
        assert initial_used == new_used

        # Results should be identical
        assert result1 == result2
