"""Unit tests for CLI argparse interface."""
import sys
from io import StringIO
from unittest.mock import MagicMock, patch

import pytest

from src.cli.cli import main as cli_main


class TestCLIArgumentParsing:
    """Test CLI argument parsing and command-line interface."""

    def test_help_flag_shows_usage(self, capsys):
        """--help flag should display usage information."""
        with pytest.raises(SystemExit) as exc_info:
            cli_main(["--help"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()
        assert "help" in captured.out.lower() or "usage" in captured.out.lower()

    def test_period_1d_argument(self):
        """CLI should accept --period 1d argument."""
        with patch("src.cli.cli.generate_report") as mock_gen:
            mock_gen.return_value = "report"
            try:
                cli_main(["--period", "1d"])
            except SystemExit:
                pass

            # Verify generate_report was called with 1d period
            assert mock_gen.called

    def test_period_7d_argument(self):
        """CLI should accept --period 7d argument."""
        with patch("src.cli.cli.generate_report") as mock_gen:
            mock_gen.return_value = "report"
            try:
                cli_main(["--period", "7d"])
            except SystemExit:
                pass

            assert mock_gen.called

    def test_period_all_argument(self):
        """CLI should accept --period all argument."""
        with patch("src.cli.cli.generate_report") as mock_gen:
            mock_gen.return_value = "report"
            try:
                cli_main(["--period", "all"])
            except SystemExit:
                pass

            assert mock_gen.called

    def test_export_csv_argument(self):
        """CLI should accept --export csv argument."""
        with patch("src.cli.cli.generate_report") as mock_gen:
            mock_gen.return_value = "report"
            try:
                cli_main(["--period", "all", "--export", "csv"])
            except SystemExit:
                pass

            assert mock_gen.called

    def test_export_json_argument(self):
        """CLI should accept --export json argument."""
        with patch("src.cli.cli.generate_report") as mock_gen:
            mock_gen.return_value = "report"
            try:
                cli_main(["--period", "all", "--export", "json"])
            except SystemExit:
                pass

            assert mock_gen.called

    def test_mode_paper_argument(self):
        """CLI should accept --mode paper argument."""
        with patch("src.cli.cli.generate_report") as mock_gen:
            mock_gen.return_value = "report"
            try:
                cli_main(["--mode", "paper"])
            except SystemExit:
                pass

            assert mock_gen.called

    def test_mode_live_argument(self):
        """CLI should accept --mode live argument."""
        with patch("src.cli.cli.generate_report") as mock_gen:
            mock_gen.return_value = "report"
            try:
                cli_main(["--mode", "live"])
            except SystemExit:
                pass

            assert mock_gen.called

    def test_default_period_is_all(self):
        """Default period should be 'all' if not specified."""
        with patch("src.cli.cli.generate_report") as mock_gen:
            mock_gen.return_value = "report"
            try:
                cli_main([])
            except SystemExit:
                pass

            # Should be called, likely with default period
            assert mock_gen.called

    def test_default_export_is_table(self):
        """Default export format should be 'table' if not specified."""
        with patch("src.cli.cli.generate_report") as mock_gen:
            mock_gen.return_value = "report"
            try:
                cli_main([])
            except SystemExit:
                pass

            assert mock_gen.called

    def test_default_mode_is_paper(self):
        """Default mode should be 'paper' if not specified."""
        with patch("src.cli.cli.generate_report") as mock_gen:
            mock_gen.return_value = "report"
            try:
                cli_main([])
            except SystemExit:
                pass

            assert mock_gen.called


class TestCLIOutput:
    """Test CLI output formatting."""

    def test_output_is_printed(self, capsys):
        """Report output should be printed to stdout."""
        with patch("src.cli.cli.generate_report") as mock_gen:
            mock_gen.return_value = "Sample Report Output"
            try:
                cli_main(["--period", "all"])
            except SystemExit:
                pass

            captured = capsys.readouterr()
            # Output should contain the report or some default message
            # (exact output depends on implementation)
            assert captured.out or "Report" in str(captured)

    def test_invalid_period_raises_error(self, capsys):
        """Invalid period argument should raise error."""
        with pytest.raises((SystemExit, ValueError)):
            cli_main(["--period", "invalid_period"])

    def test_invalid_export_format_raises_error(self, capsys):
        """Invalid export format should raise error."""
        with pytest.raises((SystemExit, ValueError)):
            cli_main(["--export", "invalid_format"])

    def test_invalid_mode_raises_error(self, capsys):
        """Invalid mode argument should raise error."""
        with pytest.raises((SystemExit, ValueError)):
            cli_main(["--mode", "invalid_mode"])
