"""CLI report generation functions for trade analysis."""
import csv
import json
from datetime import datetime, timedelta
from io import StringIO
from typing import Dict, List, Optional, Union

from src.core.models import SavedTradeSignal, TradeSignal


def filter_trades_by_period(
    trades: List[Union[SavedTradeSignal, TradeSignal]],
    period: str,
    reference_date: Optional[datetime] = None,
) -> List[Union[SavedTradeSignal, TradeSignal]]:
    """
    Filter trades by time period.

    Args:
        trades: List of trades to filter
        period: Period string ('1d', '7d', 'all')
        reference_date: Reference date for calculating period (defaults to now)

    Returns:
        Filtered list of trades
    """
    if period == "all":
        return trades

    if reference_date is None:
        reference_date = datetime.utcnow()

    # Parse period string
    if period == "1d":
        delta = timedelta(days=1)
    elif period == "7d":
        delta = timedelta(days=7)
    elif period == "30d":
        delta = timedelta(days=30)
    else:
        # Default to all if invalid period
        return trades

    cutoff = reference_date - delta

    filtered = []
    for trade in trades:
        # Convert datetime if needed (SavedTradeSignal doesn't have entry_timestamp)
        # For SavedTradeSignal, we cannot filter by date since it doesn't store timestamp
        # So we just return all trades when using SavedTradeSignal
        if isinstance(trade, SavedTradeSignal):
            # SavedTradeSignal doesn't have entry_timestamp, so include all
            filtered.append(trade)
        else:
            # TradeSignal has entry_timestamp
            if isinstance(trade.entry_timestamp, str):
                trade_time = datetime.fromisoformat(trade.entry_timestamp.replace("Z", "+00:00"))
            else:
                trade_time = trade.entry_timestamp

            if trade_time >= cutoff:
                filtered.append(trade)

    return filtered


def calculate_metrics(trades: List[Union[SavedTradeSignal, TradeSignal]]) -> Dict[str, float]:
    """
    Calculate performance metrics from trades.

    Args:
        trades: List of settled trades

    Returns:
        Dict with: win_rate, total_pnl, trade_count, avg_pnl
    """
    if not trades:
        return {
            "trade_count": 0,
            "win_rate": 0.0,
            "total_pnl": 0.0,
            "avg_pnl": 0.0,
            "winning_trades": 0,
            "losing_trades": 0,
        }

    settled_trades = [t for t in trades if (
        t.settled if isinstance(t, SavedTradeSignal) else t.is_settled
    )]

    win_count = 0
    loss_count = 0
    total_pnl = 0.0

    for trade in settled_trades:
        pnl = trade.pnl if isinstance(trade, SavedTradeSignal) else getattr(trade, 'pnl', None)
        if pnl is not None:
            total_pnl += pnl
            if pnl > 0:
                win_count += 1
            elif pnl < 0:
                loss_count += 1

    win_rate = win_count / len(settled_trades) if settled_trades else 0.0
    avg_pnl = total_pnl / len(settled_trades) if settled_trades else 0.0

    return {
        "trade_count": len(settled_trades),
        "win_rate": win_rate,
        "total_pnl": total_pnl,
        "avg_pnl": avg_pnl,
        "winning_trades": win_count,
        "losing_trades": loss_count,
    }


def generate_summary_report(
    trades: List[Union[SavedTradeSignal, TradeSignal]],
    period: str = "all",
    reference_date: Optional[datetime] = None,
) -> str:
    """
    Generate a human-readable summary report of trades.

    Args:
        trades: List of trades to report on
        period: Time period filter ('1d', '7d', 'all')
        reference_date: Reference date for period calculation

    Returns:
        Formatted report as string
    """
    filtered_trades = filter_trades_by_period(trades, period, reference_date)
    metrics = calculate_metrics(filtered_trades)

    lines = []
    lines.append("=" * 80)
    lines.append("TRADE SUMMARY REPORT")
    lines.append("=" * 80)
    lines.append(f"Period: {period}")
    lines.append(f"Trades analyzed: {metrics['trade_count']}")
    lines.append("")

    # Performance metrics
    lines.append("PERFORMANCE METRICS")
    lines.append("-" * 40)
    lines.append(f"  Win Rate:        {metrics['win_rate']:.1%}")
    lines.append(f"  Winning Trades:  {metrics['winning_trades']}")
    lines.append(f"  Losing Trades:   {metrics['losing_trades']}")
    lines.append(f"  Total P&L:       ${metrics['total_pnl']:,.2f}")
    lines.append(f"  Avg P&L/Trade:   ${metrics['avg_pnl']:,.2f}")
    lines.append("")

    # Trade table
    if filtered_trades:
        lines.append("TRADE DETAILS")
        lines.append("-" * 80)
        lines.append(
            f"{'Market ID':<20} {'Signal':<10} {'P&L':>10} {'Status':>10}"
        )
        lines.append("-" * 80)

        for trade in filtered_trades:
            market_id = trade.market_id
            signal = trade.signal[:5] if hasattr(trade, 'signal') else getattr(trade, 'side', 'UNKNOWN')
            pnl = trade.pnl if hasattr(trade, 'pnl') and trade.pnl is not None else 0.0
            pnl_str = f"${pnl:,.2f}"
            status = "Settled" if (
                trade.settled if isinstance(trade, SavedTradeSignal) else getattr(trade, 'is_settled', False)
            ) else "Pending"
            lines.append(
                f"{market_id:<20} {signal:<10} {pnl_str:>10} {status:>10}"
            )

    lines.append("=" * 80)
    return "\n".join(lines)


def export_csv(trades: List[Union[SavedTradeSignal, TradeSignal]]) -> str:
    """
    Export trades to CSV format.

    Args:
        trades: List of trades to export

    Returns:
        CSV-formatted string
    """
    output = StringIO()

    if not trades:
        return ""

    fieldnames = [
        "id",
        "market_id",
        "signal",
        "probability",
        "position_size_usd",
        "outcome",
        "pnl",
        "settled",
    ]

    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()

    for trade in trades:
        row = {
            "id": getattr(trade, 'id', ''),
            "market_id": trade.market_id,
            "signal": trade.signal,
            "probability": trade.probability if isinstance(trade, SavedTradeSignal) else getattr(trade, 'probability_estimate', ''),
            "position_size_usd": trade.position_size_usd,
            "outcome": getattr(trade, 'outcome', ''),
            "pnl": getattr(trade, 'pnl', ''),
            "settled": trade.settled if isinstance(trade, SavedTradeSignal) else getattr(trade, 'is_settled', ''),
        }
        writer.writerow(row)

    return output.getvalue()


def export_json(trades: List[Union[SavedTradeSignal, TradeSignal]]) -> str:
    """
    Export trades to JSON format.

    Args:
        trades: List of trades to export

    Returns:
        JSON-formatted string
    """
    trade_dicts = []
    for trade in trades:
        trade_dicts.append(trade.model_dump(mode="json"))

    return json.dumps({"trades": trade_dicts}, indent=2)
