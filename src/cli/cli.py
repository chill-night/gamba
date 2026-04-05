"""Command-line interface for gamba trade reporting and analytics."""
import argparse
import sys
from typing import List, Optional

from src.cli.reports import (
    calculate_metrics,
    export_csv,
    export_json,
    filter_trades_by_period,
    generate_summary_report,
)
from src.core.logger import get_logger
from src.data.trade_store import TradeStore
from src.core.config import get_config


logger = get_logger()


def generate_report(
    period: str = "all",
    export_format: str = "table",
    mode: str = "paper",
) -> str:
    """
    Generate a trade report.

    Args:
        period: Time period ('1d', '7d', '30d', 'all')
        export_format: Output format ('table', 'csv', 'json')
        mode: Execution mode ('paper', 'live')

    Returns:
        Formatted report string
    """
    # Initialize store and load trades
    store = TradeStore()
    trades = store.get_all_settled_trades()

    # Filter by period
    filtered_trades = filter_trades_by_period(trades, period)

    # Generate report
    if export_format == "csv":
        return export_csv(filtered_trades)
    elif export_format == "json":
        return export_json(filtered_trades)
    else:  # table format (default)
        return generate_summary_report(filtered_trades, period)


def main(argv: Optional[List[str]] = None) -> int:
    """
    Main CLI entry point.

    Args:
        argv: Command-line arguments (defaults to sys.argv[1:])

    Returns:
        Exit code (0 for success, 1 for error)
    """
    parser = argparse.ArgumentParser(
        prog="gamba-cli",
        description="Gamba: Trade reporting and performance analytics CLI",
    )

    parser.add_argument(
        "--period",
        type=str,
        choices=["1d", "7d", "30d", "all"],
        default="all",
        help="Time period for report (default: all)",
    )

    parser.add_argument(
        "--export",
        type=str,
        choices=["table", "csv", "json"],
        default="table",
        help="Export format (default: table)",
    )

    parser.add_argument(
        "--mode",
        type=str,
        choices=["paper", "live"],
        default="paper",
        help="Execution mode to report on (default: paper)",
    )

    # Parse arguments
    args = parser.parse_args(argv)

    try:
        # Generate report
        report = generate_report(
            period=args.period,
            export_format=args.export,
            mode=args.mode,
        )

        # Print output
        print(report)
        return 0

    except Exception as e:
        logger.error(f"CLI error: {e}")
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
