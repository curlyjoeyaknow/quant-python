"""Error handling and aggregation for CLI workflows.

This module provides error handling utilities that aggregate errors
and allow workflows to continue despite individual failures.
"""

import logging
from contextlib import contextmanager
from typing import Any, Callable, Dict, List, Optional

from observability.errors import ErrorTracker

logger = logging.getLogger(__name__)


class ErrorAggregator:
    """Aggregates errors during workflow execution.

    Allows workflows to continue despite individual failures,
    collecting all errors for reporting at the end.
    """

    def __init__(self, fail_fast: bool = False):
        """Initialize error aggregator.

        Args:
            fail_fast: If True, raise immediately on first error
        """
        self.fail_fast = fail_fast
        self.errors: List[Dict[str, Any]] = []
        self.error_tracker = ErrorTracker()

    def record_error(
        self,
        error: Exception,
        context: Optional[Dict[str, Any]] = None,
        severity: str = "error",
    ) -> None:
        """Record an error.

        Args:
            error: Exception instance
            context: Optional context dictionary
            severity: Error severity (error, warning, critical)
        """
        error_id = self.error_tracker.record_error(
            error,
            context=context,
            severity=severity,
        )

        self.errors.append({
            "error_id": error_id,
            "error_type": type(error).__name__,
            "error_message": str(error),
            "context": context or {},
            "severity": severity,
        })

        if self.fail_fast:
            raise error

    @contextmanager
    def handle_errors(self, context: Optional[Dict[str, Any]] = None):
        """Context manager for error handling.

        Args:
            context: Optional context dictionary

        Yields:
            None

        Example:
            with aggregator.handle_errors({"operation": "load_data"}):
                load_data()  # Errors will be caught and recorded
        """
        try:
            yield
        except Exception as e:
            self.record_error(e, context=context)
            if self.fail_fast:
                raise

    def has_errors(self) -> bool:
        """Check if any errors were recorded.

        Returns:
            True if errors exist
        """
        return len(self.errors) > 0

    def get_error_summary(self) -> Dict[str, Any]:
        """Get error summary.

        Returns:
            Dictionary with error statistics
        """
        if not self.errors:
            return {"total_errors": 0, "errors": []}

        error_types = {}
        for error in self.errors:
            error_type = error["error_type"]
            error_types[error_type] = error_types.get(error_type, 0) + 1

        return {
            "total_errors": len(self.errors),
            "error_types": error_types,
            "errors": self.errors,
        }

    def raise_if_errors(self, message: str = "Workflow completed with errors") -> None:
        """Raise exception if errors were recorded.

        Args:
            message: Error message

        Raises:
            RuntimeError: If errors exist
        """
        if self.has_errors():
            summary = self.get_error_summary()
            error_msg = f"{message}: {summary['total_errors']} errors"
            logger.error(error_msg)
            raise RuntimeError(error_msg)


# Convenience function
@contextmanager
def handle_errors(
    aggregator: Optional[ErrorAggregator] = None,
    context: Optional[Dict[str, Any]] = None,
):
    """Context manager for error handling (convenience function).

    Args:
        aggregator: Optional error aggregator (creates new if None)
        context: Optional context dictionary

    Yields:
        ErrorAggregator instance

    Example:
        with handle_errors(context={"operation": "load_data"}) as agg:
            load_data()
            if agg.has_errors():
                print("Errors occurred")
    """
    agg = aggregator or ErrorAggregator()
    try:
        with agg.handle_errors(context=context):
            yield agg
    except Exception:
        if agg.fail_fast:
            raise

