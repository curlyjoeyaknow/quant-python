"""Tests for error tracking."""

import json
from pathlib import Path
from uuid import uuid4

import pytest

from observability.errors import (
    ErrorContext,
    ErrorTracker,
    get_error_tracker,
)


class TestErrorTracker:
    """Test ErrorTracker."""

    def test_record_error(self):
        """Test recording an error."""
        tracker = ErrorTracker()
        error = ValueError("Test error")
        error_id = tracker.record_error(error)

        assert error_id is not None
        assert len(tracker.errors) == 1
        assert tracker.error_counts["ValueError"] == 1

        error_record = tracker.errors[0]
        assert error_record["error_id"] == error_id
        assert error_record["error_type"] == "ValueError"
        assert error_record["error_message"] == "Test error"
        assert "traceback" in error_record

    def test_record_error_with_context(self):
        """Test recording error with context."""
        tracker = ErrorTracker()
        error = ValueError("Test error")
        context = {"key": "value", "operation": "test"}
        run_id = uuid4()

        error_id = tracker.record_error(error, context=context, run_id=run_id)

        error_record = tracker.errors[0]
        assert error_record["context"] == context
        assert error_record["run_id"] == str(run_id)

    def test_get_error_summary(self):
        """Test getting error summary."""
        tracker = ErrorTracker()
        tracker.record_error(ValueError("Error 1"))
        tracker.record_error(ValueError("Error 2"))
        tracker.record_error(TypeError("Error 3"))

        summary = tracker.get_error_summary()

        assert summary["total_errors"] == 3
        assert summary["error_counts"]["ValueError"] == 2
        assert summary["error_counts"]["TypeError"] == 1
        assert len(summary["error_types"]) == 2
        assert "error_rates" in summary

    def test_get_errors_by_type(self):
        """Test getting errors by type."""
        tracker = ErrorTracker()
        tracker.record_error(ValueError("Error 1"))
        tracker.record_error(ValueError("Error 2"))
        tracker.record_error(TypeError("Error 3"))

        value_errors = tracker.get_errors_by_type("ValueError")
        assert len(value_errors) == 2

        type_errors = tracker.get_errors_by_type("TypeError")
        assert len(type_errors) == 1

    def test_get_errors_by_run(self):
        """Test getting errors by run ID."""
        tracker = ErrorTracker()
        run_id1 = uuid4()
        run_id2 = uuid4()

        tracker.record_error(ValueError("Error 1"), run_id=run_id1)
        tracker.record_error(ValueError("Error 2"), run_id=run_id1)
        tracker.record_error(ValueError("Error 3"), run_id=run_id2)

        run1_errors = tracker.get_errors_by_run(run_id1)
        assert len(run1_errors) == 2

        run2_errors = tracker.get_errors_by_run(run_id2)
        assert len(run2_errors) == 1

    def test_export_to_dict(self):
        """Test exporting errors to dictionary."""
        tracker = ErrorTracker()
        tracker.record_error(ValueError("Test error"))

        export = tracker.export_to_dict()
        assert "summary" in export
        assert "errors" in export
        assert len(export["errors"]) == 1

    def test_save_to_file(self, tmp_path):
        """Test saving errors to file."""
        tracker = ErrorTracker()
        tracker.record_error(ValueError("Test error"))

        output_file = tmp_path / "errors.json"
        tracker.save_to_file(output_file)

        assert output_file.exists()
        data = json.loads(output_file.read_text())
        assert "summary" in data
        assert "errors" in data

    def test_save_to_file_invalid_format(self, tmp_path):
        """Test saving to invalid file format."""
        tracker = ErrorTracker()
        output_file = tmp_path / "errors.txt"

        with pytest.raises(ValueError, match="only supports JSON"):
            tracker.save_to_file(output_file)

    def test_reset(self):
        """Test resetting error tracker."""
        tracker = ErrorTracker()
        tracker.record_error(ValueError("Error 1"))
        tracker.record_error(ValueError("Error 2"))

        tracker.reset()

        assert len(tracker.errors) == 0
        assert len(tracker.error_counts) == 0
        assert len(tracker.error_by_type) == 0


class TestErrorContext:
    """Test ErrorContext."""

    def test_successful_operation(self):
        """Test error context with successful operation."""
        tracker = ErrorTracker()
        with ErrorContext("test_op", tracker=tracker):
            pass  # No error

        assert len(tracker.errors) == 0

    def test_failed_operation(self):
        """Test error context with failed operation."""
        tracker = ErrorTracker()
        run_id = uuid4()
        context = {"key": "value"}

        with pytest.raises(ValueError):
            with ErrorContext("test_op", tracker=tracker, run_id=run_id, context=context):
                raise ValueError("Test error")

        assert len(tracker.errors) == 1
        error_record = tracker.errors[0]
        assert error_record["error_type"] == "ValueError"
        assert error_record["run_id"] == str(run_id)
        assert error_record["context"]["key"] == "value"
        assert error_record["context"]["operation"] == "test_op"


class TestGlobalTracker:
    """Test global error tracker."""

    def test_get_error_tracker(self):
        """Test getting global tracker."""
        tracker1 = get_error_tracker()
        tracker2 = get_error_tracker()

        assert tracker1 is tracker2

