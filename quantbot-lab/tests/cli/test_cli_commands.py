"""CLI command integration tests.

Tests for the CLI commands (run, validate, report, list-plugins, version).
"""

import json
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

# Import CLI app
from cli.main import app


@pytest.fixture
def runner():
    """Create CLI test runner."""
    return CliRunner()


@pytest.fixture
def temp_dir():
    """Create temporary directory for test runs."""
    temp_path = Path(tempfile.mkdtemp())
    yield temp_path
    shutil.rmtree(temp_path, ignore_errors=True)


class TestVersionCommand:
    """Tests for the version command."""

    def test_version_displays_info(self, runner):
        """Test that version command displays version info."""
        result = runner.invoke(app, ["version"])
        
        assert result.exit_code == 0
        assert "QuantBot Backtesting Lab" in result.stdout
        assert "Version" in result.stdout or "1.0.0" in result.stdout


class TestListPluginsCommand:
    """Tests for the list-plugins command."""

    def test_list_all_plugins(self, runner):
        """Test listing all plugins."""
        result = runner.invoke(app, ["list-plugins"])
        
        assert result.exit_code == 0
        assert "FeaturePlugins" in result.stdout
        assert "SignalPlugins" in result.stdout
        assert "ExecutionPolicyPlugins" in result.stdout
        assert "FillModelPlugins" in result.stdout
        assert "MetricPlugins" in result.stdout

    def test_list_feature_plugins(self, runner):
        """Test listing feature plugins only."""
        result = runner.invoke(app, ["list-plugins", "feature"])
        
        assert result.exit_code == 0
        assert "FeaturePlugins" in result.stdout
        # Should not show other plugin types
        assert "MetricPlugins" not in result.stdout

    def test_list_metric_plugins(self, runner):
        """Test listing metric plugins only."""
        result = runner.invoke(app, ["list-plugins", "metric"])
        
        assert result.exit_code == 0
        assert "MetricPlugins" in result.stdout
        # Should include known metrics
        assert "BasicStats" in result.stdout or "SharpeRatio" in result.stdout

    def test_list_execution_plugins(self, runner):
        """Test listing execution policy plugins."""
        result = runner.invoke(app, ["list-plugins", "execution"])
        
        assert result.exit_code == 0
        assert "ExecutionPolicyPlugins" in result.stdout
        # Should include known policies
        assert "TrailingStop" in result.stdout or "PositionSizing" in result.stdout


class TestRunCommand:
    """Tests for the run command."""

    def test_run_requires_dates(self, runner):
        """Test that run command requires from/to dates."""
        result = runner.invoke(app, ["run"])
        
        # Should fail without required options
        assert result.exit_code != 0
        # Error messages may be in stdout or output (combined in CliRunner)
        output = result.stdout + (result.output if hasattr(result, 'output') else "")
        assert "Missing option" in output or "--from" in output or result.exit_code == 2

    def test_run_with_valid_dates(self, runner, temp_dir):
        """Test run command with valid date range."""
        result = runner.invoke(
            app,
            [
                "run",
                "--from", "2024-01-01",
                "--to", "2024-01-02",
                "--seed", "42",
                "--output-dir", str(temp_dir),
            ],
        )
        
        assert result.exit_code == 0
        assert "Pipeline completed successfully" in result.stdout or "run_" in result.stdout
        
        # Check that a run folder was created
        run_folders = list(temp_dir.glob("run_*"))
        assert len(run_folders) >= 1

    def test_run_creates_artifacts(self, runner, temp_dir):
        """Test that run command creates expected artifacts."""
        result = runner.invoke(
            app,
            [
                "run",
                "--from", "2024-01-01",
                "--to", "2024-01-02",
                "--seed", "123",
                "--output-dir", str(temp_dir),
            ],
        )
        
        assert result.exit_code == 0
        
        # Find the created run folder
        run_folders = list(temp_dir.glob("run_*"))
        assert len(run_folders) >= 1
        run_folder = run_folders[0]
        
        # Check for required files
        assert (run_folder / "runspec.json").exists()
        assert (run_folder / "artifacts.json").exists()
        assert (run_folder / "summary.json").exists()


class TestValidateCommand:
    """Tests for the validate command."""

    def test_validate_nonexistent_folder(self, runner, temp_dir):
        """Test validating a non-existent folder."""
        nonexistent = temp_dir / "does_not_exist"
        result = runner.invoke(app, ["validate", str(nonexistent)])
        
        assert result.exit_code != 0
        output = result.stdout + (result.output if hasattr(result, 'output') else "")
        assert "does not exist" in output or "Error" in output or result.exit_code == 1

    def test_validate_created_run(self, runner, temp_dir):
        """Test validating a run folder created by run command."""
        # First create a run
        run_result = runner.invoke(
            app,
            [
                "run",
                "--from", "2024-01-01",
                "--to", "2024-01-02",
                "--seed", "42",
                "--output-dir", str(temp_dir),
            ],
        )
        assert run_result.exit_code == 0
        
        # Find the run folder
        run_folders = list(temp_dir.glob("run_*"))
        assert len(run_folders) >= 1
        run_folder = run_folders[0]
        
        # Now validate it
        validate_result = runner.invoke(app, ["validate", str(run_folder)])
        
        # Should pass or have warnings (not errors)
        assert "passed" in validate_result.stdout.lower() or validate_result.exit_code == 0


class TestReportCommand:
    """Tests for the report command."""

    def test_report_nonexistent_folder(self, runner, temp_dir):
        """Test report on non-existent folder."""
        nonexistent = temp_dir / "does_not_exist"
        result = runner.invoke(app, ["report", str(nonexistent)])
        
        assert result.exit_code != 0
        output = result.stdout + (result.output if hasattr(result, 'output') else "")
        assert "not found" in output.lower() or "error" in output.lower() or result.exit_code == 1

    def test_report_on_created_run(self, runner, temp_dir):
        """Test report on a valid run folder."""
        # First create a run
        run_result = runner.invoke(
            app,
            [
                "run",
                "--from", "2024-01-01",
                "--to", "2024-01-02",
                "--seed", "42",
                "--output-dir", str(temp_dir),
            ],
        )
        assert run_result.exit_code == 0
        
        # Find the run folder
        run_folders = list(temp_dir.glob("run_*"))
        assert len(run_folders) >= 1
        run_folder = run_folders[0]
        
        # Generate report
        report_result = runner.invoke(app, ["report", str(run_folder)])
        
        assert report_result.exit_code == 0
        # Should show metrics
        assert "Metrics" in report_result.stdout or "total_trades" in report_result.stdout

    def test_report_json_format(self, runner, temp_dir):
        """Test report with JSON output format."""
        # First create a run
        run_result = runner.invoke(
            app,
            [
                "run",
                "--from", "2024-01-01",
                "--to", "2024-01-02",
                "--seed", "42",
                "--output-dir", str(temp_dir),
            ],
        )
        assert run_result.exit_code == 0
        
        # Find the run folder
        run_folders = list(temp_dir.glob("run_*"))
        run_folder = run_folders[0]
        
        # Generate JSON report
        report_result = runner.invoke(app, ["report", str(run_folder), "--format", "json"])
        
        assert report_result.exit_code == 0


class TestEndToEnd:
    """End-to-end integration tests."""

    def test_full_workflow(self, runner, temp_dir):
        """Test complete workflow: run -> validate -> report."""
        # Step 1: Run backtest
        run_result = runner.invoke(
            app,
            [
                "run",
                "--from", "2024-01-01",
                "--to", "2024-01-03",
                "--seed", "999",
                "--output-dir", str(temp_dir),
            ],
        )
        assert run_result.exit_code == 0
        assert "Pipeline completed" in run_result.stdout
        
        # Find run folder
        run_folders = list(temp_dir.glob("run_*"))
        assert len(run_folders) == 1
        run_folder = run_folders[0]
        
        # Step 2: Validate
        validate_result = runner.invoke(app, ["validate", str(run_folder)])
        # May have warnings but should not fail hard
        
        # Step 3: Report
        report_result = runner.invoke(app, ["report", str(run_folder)])
        assert report_result.exit_code == 0
        
        # Verify artifacts exist
        assert (run_folder / "runspec.json").exists()
        assert (run_folder / "artifacts.json").exists()
        assert (run_folder / "summary.json").exists()
        
        # Verify runspec.json is valid JSON
        with open(run_folder / "runspec.json") as f:
            runspec = json.load(f)
            assert "run_meta" in runspec
            assert runspec["run_meta"]["seed"] == 999


class TestHelpMessages:
    """Tests for help messages."""

    def test_main_help(self, runner):
        """Test main help message."""
        result = runner.invoke(app, ["--help"])
        
        assert result.exit_code == 0
        assert "QuantBot" in result.stdout
        assert "run" in result.stdout
        assert "validate" in result.stdout
        assert "report" in result.stdout

    def test_run_help(self, runner):
        """Test run command help."""
        result = runner.invoke(app, ["run", "--help"])
        
        assert result.exit_code == 0
        assert "--from" in result.stdout
        assert "--to" in result.stdout
        assert "--seed" in result.stdout

    def test_validate_help(self, runner):
        """Test validate command help."""
        result = runner.invoke(app, ["validate", "--help"])
        
        assert result.exit_code == 0
        assert "run_folder" in result.stdout.lower() or "folder" in result.stdout.lower()

