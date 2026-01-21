"""Structured logging for observability."""

import json
import logging
import sys
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional
from uuid import UUID

logger = logging.getLogger(__name__)

# Context variable for run-scoped logging
_run_context: ContextVar[Optional[Dict[str, Any]]] = ContextVar("run_context", default=None)


class JSONFormatter(logging.Formatter):
    """JSON formatter for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON.

        Args:
            record: Log record

        Returns:
            JSON string
        """
        log_data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # Add run context if present
        run_ctx = _run_context.get()
        if run_ctx:
            log_data["run_context"] = run_ctx

        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        # Add extra fields from record
        if hasattr(record, "extra"):
            log_data["extra"] = record.extra

        return json.dumps(log_data)


class StructuredLogger:
    """Structured logger with context support."""

    def __init__(self, name: str, context: Optional[Dict[str, Any]] = None):
        """Initialize StructuredLogger.

        Args:
            name: Logger name
            context: Optional context dictionary (added to all log messages)
        """
        self.logger = logging.getLogger(name)
        self.context = context or {}

    def _log_with_context(self, level: int, message: str, **kwargs):
        """Log message with context.

        Args:
            level: Log level
            message: Log message
            **kwargs: Additional fields
        """
        # Merge context with kwargs
        extra = {**self.context, **kwargs}
        
        # Create LogRecord with extra fields
        record = self.logger.makeRecord(
            self.logger.name,
            level,
            "(unknown file)",
            0,
            message,
            (),
            None,
        )
        record.extra = extra
        
        self.logger.handle(record)

    def debug(self, message: str, **kwargs):
        """Log debug message."""
        self._log_with_context(logging.DEBUG, message, **kwargs)

    def info(self, message: str, **kwargs):
        """Log info message."""
        self._log_with_context(logging.INFO, message, **kwargs)

    def warning(self, message: str, **kwargs):
        """Log warning message."""
        self._log_with_context(logging.WARNING, message, **kwargs)

    def error(self, message: str, **kwargs):
        """Log error message."""
        self._log_with_context(logging.ERROR, message, **kwargs)

    def critical(self, message: str, **kwargs):
        """Log critical message."""
        self._log_with_context(logging.CRITICAL, message, **kwargs)


class RunScopedLogger:
    """Logger with run-scoped context management."""

    def __init__(self, name: str, run_id: Optional[UUID] = None, run_type: Optional[str] = None):
        """Initialize RunScopedLogger.

        Args:
            name: Logger name
            run_id: Optional run ID for context
            run_type: Optional run type (e.g., 'backtest', 'optimization')
        """
        self.logger = logging.getLogger(name)
        self.run_id = run_id
        self.run_type = run_type
        self._context_token = None

    def __enter__(self):
        """Enter run context."""
        if self.run_id:
            context = {"run_id": str(self.run_id)}
            if self.run_type:
                context["run_type"] = self.run_type
            self._context_token = _run_context.set(context)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit run context."""
        if self._context_token:
            _run_context.reset(self._context_token)
        return False

    def debug(self, message: str, **kwargs):
        """Log debug message."""
        self.logger.debug(message, extra=kwargs)

    def info(self, message: str, **kwargs):
        """Log info message."""
        self.logger.info(message, extra=kwargs)

    def warning(self, message: str, **kwargs):
        """Log warning message."""
        self.logger.warning(message, extra=kwargs)

    def error(self, message: str, **kwargs):
        """Log error message."""
        self.logger.error(message, extra=kwargs)

    def critical(self, message: str, **kwargs):
        """Log critical message."""
        self.logger.critical(message, extra=kwargs)


def setup_structured_logging(
    level: str = "INFO",
    format_type: str = "json",
    log_file: Optional[Path] = None,
) -> None:
    """Set up structured logging.

    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        format_type: Format type ("json" or "text")
        log_file: Optional log file path
    """
    # Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper()))

    # Remove existing handlers
    root_logger.handlers.clear()

    # Create formatter
    if format_type == "json":
        formatter = JSONFormatter()
    else:
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # File handler if specified
    if log_file:
        log_file = Path(log_file)
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

    logger.info(f"Structured logging configured: level={level}, format={format_type}")

