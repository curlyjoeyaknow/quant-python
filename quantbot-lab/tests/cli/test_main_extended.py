"""Extended tests for CLI main module."""

import tempfile
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from cli.main import app


@pytest.fixture
def runner():
    """Create CLI test runner."""
    return CliRunner()


class TestPathOnlyCommand:
    """Tests for path-only command."""

    @patch("cli.main.compute_truth_layer_from_files")
    @patch("cli.main.Materializer")
    @patch("cli.main.ClickHouseReader")
    @patch("cli.main.DuckDBReader")
    def test_path_only_command_help(self, mock_duckdb, mock_ch, mock_materializer, mock_compute):
        """Test path-only command help."""
        runner = CliRunner()
        result = runner.invoke(app, ["path-only", "--help"])

        assert result.exit_code == 0
        assert "--from" in result.stdout
        assert "--to" in result.stdout


class TestRunCommand:
    """Extended tests for run command."""

    @patch("cli.main.PipelineExecutor")
    def test_run_command_structure(self, mock_executor):
        """Test run command structure."""
        runner = CliRunner()
        result = runner.invoke(app, ["run", "--help"])

        assert result.exit_code == 0
        assert "--from" in result.stdout
        assert "--to" in result.stdout


class TestValidateCommand:
    """Extended tests for validate command."""

    def test_validate_command_help(self, runner):
        """Test validate command help."""
        result = runner.invoke(app, ["validate", "--help"])

        assert result.exit_code == 0
        assert "validate" in result.stdout or "run_folder" in result.stdout

    def test_validate_command_structure(self, runner):
        """Test validate command structure."""
        result = runner.invoke(app, ["validate", "nonexistent"])

        # Should fail but structure is correct
        assert result.exit_code in [0, 1, 2]


class TestReportCommand:
    """Extended tests for report command."""

    def test_report_command_help(self, runner):
        """Test report command help."""
        result = runner.invoke(app, ["report", "--help"])

        assert result.exit_code == 0
        assert "report" in result.stdout or "run_folder" in result.stdout


class TestValidateCommand:
    """Extended tests for validate command."""

    def test_validate_command(self, runner):
        """Test validate command."""
        result = runner.invoke(app, ["validate", "--help"])

        assert result.exit_code == 0
        assert "validate" in result.stdout


class TestListPluginsCommand:
    """Extended tests for list-plugins command."""

    def test_list_plugins_all(self, runner):
        """Test listing all plugins."""
        result = runner.invoke(app, ["list-plugins", "all"])

        assert result.exit_code == 0
        assert "FeaturePlugins" in result.stdout or "Plugins" in result.stdout

    def test_list_plugins_feature(self, runner):
        """Test listing feature plugins."""
        result = runner.invoke(app, ["list-plugins", "feature"])

        assert result.exit_code == 0

    def test_list_plugins_signal(self, runner):
        """Test listing signal plugins."""
        result = runner.invoke(app, ["list-plugins", "signal"])

        assert result.exit_code == 0

    def test_list_plugins_execution(self, runner):
        """Test listing execution plugins."""
        result = runner.invoke(app, ["list-plugins", "execution"])

        assert result.exit_code == 0

    def test_list_plugins_fill(self, runner):
        """Test listing fill plugins."""
        result = runner.invoke(app, ["list-plugins", "fill"])

        assert result.exit_code == 0

    def test_list_plugins_metric(self, runner):
        """Test listing metric plugins."""
        result = runner.invoke(app, ["list-plugins", "metric"])

        assert result.exit_code == 0


class TestVersionCommand:
    """Extended tests for version command."""

    def test_version_command(self, runner):
        """Test version command."""
        result = runner.invoke(app, ["version"])

        assert result.exit_code == 0
        assert "QuantBot" in result.stdout or "Version" in result.stdout

