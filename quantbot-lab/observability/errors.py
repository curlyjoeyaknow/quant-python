"""Error tracking for observability."""

import logging
import traceback
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

logger = logging.getLogger(__name__)


class ErrorTracker:
    """Tracks and aggregates errors for observability.
    
    Features:
    - Error aggregation by type
    - Error rate tracking
    - Error context preservation
    - Error reporting
    """

    def __init__(self):
        """Initialize ErrorTracker."""
        self.errors: List[Dict[str, Any]] = []
        self.error_counts: Dict[str, int] = defaultdict(int)
        self.error_by_type: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

    def record_error(
        self,
        error: Exception,
        context: Optional[Dict[str, Any]] = None,
        run_id: Optional[UUID] = None,
        severity: str = "error",
    ) -> str:
        """Record an error.

        Args:
            error: Exception instance
            context: Optional context dictionary
            run_id: Optional run ID
            severity: Error severity (error, warning, critical)

        Returns:
            Error ID
        """
        error_id = str(uuid4())
        error_type = type(error).__name__
        error_message = str(error)
        error_traceback = traceback.format_exc()

        error_record = {
            "error_id": error_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error_type": error_type,
            "error_message": error_message,
            "severity": severity,
            "traceback": error_traceback,
            "context": context or {},
            "run_id": str(run_id) if run_id else None,
        }

        self.errors.append(error_record)
        self.error_counts[error_type] += 1
        self.error_by_type[error_type].append(error_record)

        # Also log the error
        log_message = f"Error recorded: {error_type} - {error_message}"
        if run_id:
            log_message += f" (run_id: {run_id})"
        
        if severity == "critical":
            logger.critical(log_message, extra={"error_id": error_id, "context": context})
        elif severity == "warning":
            logger.warning(log_message, extra={"error_id": error_id, "context": context})
        else:
            logger.error(log_message, extra={"error_id": error_id, "context": context})

        return error_id

    def get_error_summary(self) -> Dict[str, Any]:
        """Get error summary statistics.

        Returns:
            Dictionary with error counts and statistics
        """
        total_errors = len(self.errors)
        if total_errors == 0:
            return {
                "total_errors": 0,
                "error_counts": {},
                "error_types": [],
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        # Calculate error rates by type
        error_rates = {
            error_type: count / total_errors
            for error_type, count in self.error_counts.items()
        }

        # Get most recent errors
        recent_errors = self.errors[-10:] if len(self.errors) > 10 else self.errors

        return {
            "total_errors": total_errors,
            "error_counts": dict(self.error_counts),
            "error_rates": error_rates,
            "error_types": list(self.error_counts.keys()),
            "recent_errors": recent_errors,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def get_errors_by_type(self, error_type: str) -> List[Dict[str, Any]]:
        """Get all errors of a specific type.

        Args:
            error_type: Error type name

        Returns:
            List of error records
        """
        return self.error_by_type.get(error_type, [])

    def get_errors_by_run(self, run_id: UUID) -> List[Dict[str, Any]]:
        """Get all errors for a specific run.

        Args:
            run_id: Run ID

        Returns:
            List of error records
        """
        return [
            error for error in self.errors
            if error.get("run_id") == str(run_id)
        ]

    def export_to_dict(self) -> Dict[str, Any]:
        """Export all errors to dictionary.

        Returns:
            Dictionary with all errors and summary
        """
        return {
            "summary": self.get_error_summary(),
            "errors": self.errors,
        }

    def save_to_file(self, output_file: Path):
        """Save errors to file.

        Args:
            output_file: Output file path (JSON)
        """
        import json

        output_file = Path(output_file)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        if output_file.suffix != ".json":
            raise ValueError("Error tracking only supports JSON format")

        error_data = self.export_to_dict()
        with open(output_file, "w") as f:
            json.dump(error_data, f, indent=2)

        logger.info(f"Errors saved to {output_file}")

    def reset(self):
        """Reset all error tracking."""
        self.errors.clear()
        self.error_counts.clear()
        self.error_by_type.clear()


# Global error tracker instance
_global_tracker: Optional[ErrorTracker] = None


def get_error_tracker() -> ErrorTracker:
    """Get global error tracker instance.

    Returns:
        ErrorTracker instance
    """
    global _global_tracker
    if _global_tracker is None:
        _global_tracker = ErrorTracker()
    return _global_tracker


class ErrorContext:
    """Context manager for error tracking."""

    def __init__(
        self,
        operation_name: str,
        tracker: Optional[ErrorTracker] = None,
        run_id: Optional[UUID] = None,
        context: Optional[Dict[str, Any]] = None,
    ):
        """Initialize ErrorContext.

        Args:
            operation_name: Name of operation
            tracker: Optional error tracker (uses global if None)
            run_id: Optional run ID
            context: Optional context dictionary
        """
        self.operation_name = operation_name
        self.tracker = tracker or get_error_tracker()
        self.run_id = run_id
        self.context = context or {}
        self.context["operation"] = operation_name

    def __enter__(self):
        """Enter error context."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit error context and record errors."""
        if exc_type is not None:
            self.tracker.record_error(
                exc_val,
                context=self.context,
                run_id=self.run_id,
                severity="error",
            )
        return False  # Don't suppress exceptions

