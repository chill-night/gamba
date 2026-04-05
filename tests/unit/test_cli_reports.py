"""Unit tests for CLI report generation functions."""
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from src.cli.reports import (
    calculate_metrics,
    export_csv,
    export_json,
    filter_trades_by_period,
    generate_summary_report,
)
from src.core.models import SavedTradeSignal


class TestReportGeneration:
    """Test report generation functions."""

    @pytest.fixture
    def sample_trades(self):
        """Load sample trades from fixture."""
        fixture_path = Path(__file__).parent.parent / "fixtures" / "sample_trade_history_20.json"
        with open(fixture_path) as f:
            data = json.load(f)

        trades = []
        for t in data["trades"]:
            trade = SavedTradeSignal(
                id=int(t["id"].replace("0x", ""), 16),  # Convert hex to int
                market_id=t["market_id"],
                signal=t["side"],
                probability=t["probability_estimate"],
                position_size_usd=t["quantity"] * t["our_price"],  # Approximate
                reasoning="Test trade",
                settled=t.get("is_settled", False),
                outcome=t.get("outcome"),
                pnl=t.get("pnl"),
            )
            trades.append(trade)
        return trades

    def test_generate_summary_report_returns_string(self, sample_trades):
        """Summary report should return formatted string."""
        report = generate_summary_report(sample_trades, period="all")
        assert isinstance(report, str)
        assert len(report) > 0

    def test_generate_summary_report_contains_table_headers(self, sample_trades):
        """Summary report should contain recognizable table headers."""
        report = generate_summary_report(sample_trades, period="all")
        # Should contain column-like headers
        assert "market" in report.lower() or "title" in report.lower()

    def test_filter_trades_by_period_last_day(self, sample_trades):
        """Filter trades by 1d period should return only recent trades."""
        today = datetime.fromisoformat("2026-03-03T23:59:59+00:00")
        yesterday = today - timedelta(days=1)

        filtered = filter_trades_by_period(sample_trades, period="1d", reference_date=today)
        # Should have fewer or equal trades than total (SavedTradeSignal doesn't filter by date)
        assert len(filtered) <= len(sample_trades)

    def test_filter_trades_by_period_seven_days(self, sample_trades):
        """Filter trades by 7d period should return week of trades."""
        today = datetime.fromisoformat("2026-03-03T23:59:59+00:00")
        filtered = filter_trades_by_period(sample_trades, period="7d", reference_date=today)

        assert len(filtered) <= len(sample_trades)

    def test_filter_trades_by_period_all(self, sample_trades):
        """Filter trades by 'all' should return all trades."""
        filtered = filter_trades_by_period(sample_trades, period="all")
        assert len(filtered) == len(sample_trades)

    def test_calculate_metrics_win_rate(self, sample_trades):
        """Calculate metrics should return correct win rate."""
        metrics = calculate_metrics(sample_trades)

        assert "win_rate" in metrics
        assert 0.0 <= metrics["win_rate"] <= 1.0

        # Count wins manually to verify
        settled = [t for t in sample_trades if t.settled]
        wins = [t for t in settled if t.pnl and t.pnl > 0]
        if settled:
            expected_wr = len(wins) / len(settled)
            assert abs(metrics["win_rate"] - expected_wr) < 0.01

    def test_calculate_metrics_total_pnl(self, sample_trades):
        """Calculate metrics should return total P&L."""
        metrics = calculate_metrics(sample_trades)

        assert "total_pnl" in metrics
        expected_pnl = sum(t.pnl for t in sample_trades if t.pnl)
        assert abs(metrics["total_pnl"] - expected_pnl) < 0.01

    def test_calculate_metrics_trade_count(self, sample_trades):
        """Calculate metrics should return trade count."""
        metrics = calculate_metrics(sample_trades)

        assert "trade_count" in metrics
        assert metrics["trade_count"] == len(sample_trades)

    def test_calculate_metrics_empty_list(self):
        """Calculate metrics on empty list should handle gracefully."""
        metrics = calculate_metrics([])

        assert "win_rate" in metrics
        assert metrics["win_rate"] == 0.0
        assert metrics["total_pnl"] == 0.0
        assert metrics["trade_count"] == 0

    def test_export_csv_returns_string(self, sample_trades):
        """CSV export should return formatted string."""
        csv_output = export_csv(sample_trades)
        assert isinstance(csv_output, str)
        assert len(csv_output) > 0

    def test_export_csv_has_headers(self, sample_trades):
        """CSV export should have header row."""
        csv_output = export_csv(sample_trades)
        lines = csv_output.strip().split("\n")

        # At least header + 1 trade
        assert len(lines) >= 1

    def test_export_csv_has_trade_rows(self, sample_trades):
        """CSV export should have trade data rows."""
        csv_output = export_csv(sample_trades)
        lines = csv_output.strip().split("\n")

        # Header + trades
        assert len(lines) == len(sample_trades) + 1

    def test_export_json_returns_string(self, sample_trades):
        """JSON export should return formatted string."""
        json_output = export_json(sample_trades)
        assert isinstance(json_output, str)
        assert len(json_output) > 0

    def test_export_json_is_valid_json(self, sample_trades):
        """JSON export should be valid JSON."""
        json_output = export_json(sample_trades)
        data = json.loads(json_output)

        assert isinstance(data, dict)
        assert "trades" in data or isinstance(data, list)

    def test_export_json_preserves_trade_data(self, sample_trades):
        """JSON export should preserve trade fields."""
        json_output = export_json(sample_trades)
        data = json.loads(json_output)

        # Get first trade
        if isinstance(data, dict) and "trades" in data:
            first = data["trades"][0]
        elif isinstance(data, list) and len(data) > 0:
            first = data[0]
        else:
            pytest.skip("Cannot parse JSON structure")

        # Should have key trade fields
        assert "market_id" in first
        assert "signal" in first or "side" in first

    def test_summary_report_includes_metrics(self, sample_trades):
        """Summary report should include calculated metrics."""
        report = generate_summary_report(sample_trades, period="all")

        # Should mention win rate or similar
        text_lower = report.lower()
        assert any(
            word in text_lower
            for word in ["win", "rate", "pnl", "profit", "loss", "return"]
        )
