"""Observability module for structured logging and metrics collection.

This module provides:
- Structured logging with JSON format
- Run-scoped logging context
- Metrics collection and aggregation
- Performance monitoring
- Error tracking
"""

from observability.errors import ErrorContext, ErrorTracker, get_error_tracker
from observability.logging import (
    JSONFormatter,
    RunScopedLogger,
    StructuredLogger,
    setup_structured_logging,
)
from observability.metrics import (
    MetricsCollector,
    MetricsContext,
    get_metrics_collector,
)

__all__ = [
    # Logging
    "StructuredLogger",
    "RunScopedLogger",
    "JSONFormatter",
    "setup_structured_logging",
    # Metrics
    "MetricsCollector",
    "MetricsContext",
    "get_metrics_collector",
    # Errors
    "ErrorTracker",
    "ErrorContext",
    "get_error_tracker",
]

