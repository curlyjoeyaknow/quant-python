"""Tests for structured logging."""

import json
import logging
import sys
from pathlib import Path
from uuid import uuid4

import pytest

from observability.logging import (
    JSONFormatter,
    RunScopedLogger,
    StructuredLogger,
    setup_structured_logging,
)


class TestJSONFormatter:
    """Test JSONFormatter."""

    def test_format_basic(self):
        """Test basic log formatting."""
        formatter = JSONFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None,
        )

        result = formatter.format(record)
        data = json.loads(result)

        assert data["level"] == "INFO"
        assert data["logger"] == "test"
        assert data["message"] == "Test message"
        assert "timestamp" in data

    def test_format_with_exception(self):
        """Test formatting with exception."""
        formatter = JSONFormatter()
        try:
            raise ValueError("Test error")
        except ValueError:
            record = logging.LogRecord(
                name="test",
                level=logging.ERROR,
                pathname="test.py",
                lineno=1,
                msg="Error occurred",
                args=(),
                exc_info=sys.exc_info(),
            )

            result = formatter.format(record)
            data = json.loads(result)

            assert data["level"] == "ERROR"
            assert "exception" in data
            assert "ValueError" in data["exception"]


class TestStructuredLogger:
    """Test StructuredLogger."""

    def test_basic_logging(self, caplog):
        """Test basic logging."""
        with caplog.at_level(logging.INFO):
            logger = StructuredLogger("test")
            logger.info("Test message")

            assert len(caplog.records) == 1
            assert caplog.records[0].message == "Test message"

    def test_logging_with_context(self, caplog):
        """Test logging with context."""
        with caplog.at_level(logging.INFO):
            logger = StructuredLogger("test", context={"key": "value"})
            logger.info("Test message", extra_field="extra")

            assert len(caplog.records) == 1
            record = caplog.records[0]
            assert hasattr(record, "extra")
            assert record.extra.get("key") == "value"
            assert record.extra.get("extra_field") == "extra"


class TestRunScopedLogger:
    """Test RunScopedLogger."""

    def test_run_scoped_context(self, tmp_path):
        """Test run-scoped logging context."""
        log_file = tmp_path / "test.log"
        setup_structured_logging(level="INFO", format_type="json", log_file=log_file)

        run_id = uuid4()
        with RunScopedLogger("test", run_id=run_id, run_type="backtest") as logger:
            logger.info("Test message")

        # Check log file was created
        assert log_file.exists()

        # Parse JSON logs and find our message
        content = log_file.read_text()
        lines = [line.strip() for line in content.strip().split("\n") if line.strip()]
        
        test_line = None
        for line in lines:
            try:
                data = json.loads(line)
                if data.get("message") == "Test message":
                    test_line = data
                    break
            except json.JSONDecodeError:
                continue
        
        assert test_line is not None
        assert test_line["run_context"]["run_id"] == str(run_id)
        assert test_line["run_context"]["run_type"] == "backtest"

    def test_run_scoped_without_context(self, caplog):
        """Test run-scoped logger without context."""
        with caplog.at_level(logging.INFO):
            logger = RunScopedLogger("test")
            logger.info("Test message")

            assert len(caplog.records) == 1


class TestSetupStructuredLogging:
    """Test setup_structured_logging."""

    def test_setup_json_format(self, tmp_path):
        """Test setting up JSON format logging."""
        log_file = tmp_path / "test.log"
        setup_structured_logging(level="DEBUG", format_type="json", log_file=log_file)

        logger = logging.getLogger("test")
        logger.info("Test message")

        # Check log file was created
        assert log_file.exists()

        # Check content is JSON (may have multiple lines)
        content = log_file.read_text()
        lines = [line.strip() for line in content.strip().split("\n") if line.strip()]
        
        # Find the test message line
        test_line = None
        for line in lines:
            try:
                data = json.loads(line)
                if data.get("message") == "Test message":
                    test_line = data
                    break
            except json.JSONDecodeError:
                continue
        
        assert test_line is not None
        assert test_line["level"] == "INFO"
        assert test_line["message"] == "Test message"

    def test_setup_text_format(self, tmp_path):
        """Test setting up text format logging."""
        log_file = tmp_path / "test.log"
        setup_structured_logging(level="INFO", format_type="text", log_file=log_file)

        logger = logging.getLogger("test")
        logger.info("Test message")

        # Check log file was created
        assert log_file.exists()

        # Check content is text format
        content = log_file.read_text()
        assert "INFO" in content
        assert "Test message" in content

