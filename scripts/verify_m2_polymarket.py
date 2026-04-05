#!/usr/bin/env python3
"""
Verification script for M2 - PolymarketClient manual verification.

This script demonstrates the PolymarketClient fetching and filtering Polymarket
markets. It prints titles and prices for markets passing all filters.

Usage:
    python3 scripts/verify_m2_polymarket.py
"""

import sys
import asyncio
import json
from pathlib import Path
from datetime import datetime, timezone

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.models import Config
from src.data.polymarket_client import PolymarketClient


async def main():
    """Fetch and display filtered Polymarket markets."""
    print("=" * 80)
    print("M2 Verification: PolymarketClient Manual Test")
    print("=" * 80)
    print()

    # Create config
    config = Config(
        market_filters={
            "categories": ["crypto", "politics", "macro"],
            "min_volume_usd": 100.0,
            "price_min": 0.10,
            "price_max": 0.90,
            "min_hours_remaining": 1,
            "max_days_remaining": 90
        }
    )

    # Create client
    client = PolymarketClient(config=config, session=None)
    print(f"✓ PolymarketClient initialized")
    print(f"  Filters:")
    print(f"    - Categories: {config.market_filters.categories}")
    print(f"    - Min Volume: ${config.market_filters.min_volume_usd:,.0f}")
    print(f"    - Price range: {config.market_filters.price_min} - {config.market_filters.price_max}")
    print(f"    - Settlement: {config.market_filters.min_hours_remaining}h - {config.market_filters.max_days_remaining}d")
    print()

    # Load sample markets from fixture
    fixture_path = Path(__file__).parent.parent / "tests" / "fixtures" / "sample_polymarket_response.json"
    with open(fixture_path) as f:
        sample_markets = json.load(f)

    print(f"✓ Loaded {len(sample_markets)} sample markets from fixture")
    print()

    # Use fixed reference time matching the fixture (March 28, 2030, 10:00:00 UTC)
    reference_time = datetime(2030, 3, 28, 10, 0, 0, tzinfo=timezone.utc)

    # Filter markets
    filtered = await client.filter_markets(sample_markets, now=reference_time)
    print(f"✓ Filtering applied")
    print(f"  Result: {len(filtered)} / {len(sample_markets)} markets passed all filters")
    print()

    # Display filtered markets
    print("Filtered Markets (passes all filters):")
    print("-" * 80)
    for i, market in enumerate(filtered, 1):
        print(f"\n  [{i}] {market.title}")
        print(f"      ID: {market.id}")
        print(f"      Category: {market.category}")
        print(f"      Volume (24h): ${market.volume_24h_usd:,.0f}")
        print(f"      YES Price: {market.yes_price:.2f} | NO Price: {market.no_price:.2f}")
        print(f"      Settlement: {market.settlement_date}")
        print(f"      Status: {market.status}")

    print()
    print("-" * 80)
    print(f"✓ Verification complete: {len(filtered)} markets ready for trading")
    print("=" * 80)

    return 0 if len(filtered) >= 3 else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
