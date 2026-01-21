"""Tests for CLI workflow utilities."""

import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from cli.workflows.context import WorkflowContext
from cli.workflows.error_handling import ErrorAggregator, handle_errors
from cli.workflows.progress import WorkflowProgress
from cli.workflows.validation import InputValidator, ValidationError


class TestInputValidator:
    """Test InputValidator."""

    def test_validate_date_range_valid(self):
        """Test validating valid date range."""
        start, end = InputValidator.validate_date_range("2024-01-01", "2024-01-31")

        assert start.year == 2024
        assert start.month == 1
        assert start.day == 1
        assert end.day == 31

    def test_validate_date_range_invalid_format(self):
        """Test validating invalid date format."""
        with pytest.raises(ValidationError, match="Invalid date format"):
            InputValidator.validate_date_range("2024/01/01", "2024/01/31")

    def test_validate_date_range_start_after_end(self):
        """Test validating start date after end date."""
        with pytest.raises(ValidationError, match="must be before"):
            InputValidator.validate_date_range("2024-01-31", "2024-01-01")

    def test_validate_param_space_valid(self):
        """Test validating valid parameter space."""
        param_space = InputValidator.validate_param_space(
            '{"tp_mult": [1.5, 5.0], "sl_mult": [0.1, 0.5]}'
        )

        assert "tp_mult" in param_space
        assert "sl_mult" in param_space
        assert param_space["tp_mult"] == (1.5, 5.0)
        assert param_space["sl_mult"] == (0.1, 0.5)

    def test_validate_param_space_invalid_json(self):
        """Test validating invalid JSON."""
        with pytest.raises(ValidationError, match="Invalid JSON"):
            InputValidator.validate_param_space("{invalid json}")

    def test_validate_param_space_invalid_format(self):
        """Test validating invalid parameter format."""
        with pytest.raises(ValidationError, match="must be \\[min, max\\] list"):
            InputValidator.validate_param_space('{"tp_mult": [1.5]}')

    def test_validate_param_space_min_greater_than_max(self):
        """Test validating min > max."""
        with pytest.raises(ValidationError, match="min.*must be < max"):
            InputValidator.validate_param_space('{"tp_mult": [5.0, 1.5]}')

    def test_validate_file_exists(self, tmp_path):
        """Test validating file exists."""
        test_file = tmp_path / "test.txt"
        test_file.write_text("test")

        path = InputValidator.validate_file_exists(str(test_file))
        assert path == test_file

    def test_validate_file_not_exists(self):
        """Test validating non-existent file."""
        with pytest.raises(ValidationError, match="not found"):
            InputValidator.validate_file_exists("/nonexistent/file.txt")

    def test_validate_positive_int(self):
        """Test validating positive integer."""
        assert InputValidator.validate_positive_int(10, "test") == 10

        with pytest.raises(ValidationError, match="must be positive"):
            InputValidator.validate_positive_int(0, "test")

    def test_validate_range(self):
        """Test validating value in range."""
        assert InputValidator.validate_range(5.0, 0.0, 10.0, "test") == 5.0

        with pytest.raises(ValidationError, match="must be in range"):
            InputValidator.validate_range(15.0, 0.0, 10.0, "test")


class TestErrorAggregator:
    """Test ErrorAggregator."""

    def test_record_error(self):
        """Test recording errors."""
        aggregator = ErrorAggregator()

        error = ValueError("Test error")
        aggregator.record_error(error, context={"key": "value"})

        assert aggregator.has_errors()
        assert len(aggregator.errors) == 1

    def test_handle_errors_context(self):
        """Test error handling context manager."""
        aggregator = ErrorAggregator()

        with aggregator.handle_errors(context={"operation": "test"}):
            raise ValueError("Test error")

        assert aggregator.has_errors()
        assert len(aggregator.errors) == 1

    def test_fail_fast(self):
        """Test fail-fast mode."""
        aggregator = ErrorAggregator(fail_fast=True)

        with pytest.raises(ValueError):
            with aggregator.handle_errors():
                raise ValueError("Test error")

    def test_get_error_summary(self):
        """Test getting error summary."""
        aggregator = ErrorAggregator()

        aggregator.record_error(ValueError("Error 1"))
        aggregator.record_error(ValueError("Error 2"))
        aggregator.record_error(TypeError("Error 3"))

        summary = aggregator.get_error_summary()

        assert summary["total_errors"] == 3
        assert summary["error_types"]["ValueError"] == 2
        assert summary["error_types"]["TypeError"] == 1

    def test_raise_if_errors(self):
        """Test raising if errors exist."""
        aggregator = ErrorAggregator()
        aggregator.record_error(ValueError("Test error"))

        with pytest.raises(RuntimeError, match="Workflow completed with errors"):
            aggregator.raise_if_errors()


class TestWorkflowContext:
    """Test WorkflowContext."""

    def test_context_initialization(self, tmp_path):
        """Test context initialization."""
        context = WorkflowContext(output_dir=tmp_path)

        assert context.output_dir == tmp_path
        assert context.output_dir.exists()

    def test_context_manager(self, tmp_path):
        """Test context manager."""
        with WorkflowContext(output_dir=tmp_path) as context:
            assert context.output_dir.exists()

        # Context should close all connections


class TestWorkflowProgress:
    """Test WorkflowProgress."""

    def test_progress_phases(self):
        """Test adding and updating phases."""
        progress = WorkflowProgress()

        task_id = progress.add_phase("Phase 1", total=10)
        assert "Phase 1" in progress.tasks

        progress.update_phase("Phase 1", advance=5)
        progress.complete_phase("Phase 1")

    def test_progress_context_manager(self):
        """Test progress context manager."""
        with WorkflowProgress() as progress:
            progress.add_phase("Test", total=5)
            progress.update_phase("Test", advance=1)

