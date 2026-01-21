"""Metrics collection for observability."""

import json
import logging
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID

import pandas as pd

logger = logging.getLogger(__name__)


class MetricsCollector:
    """Collects and aggregates metrics for observability.
    
    Tracks:
    - Execution times
    - Operation counts
    - Error rates
    - Resource usage
    """

    def __init__(self):
        """Initialize MetricsCollector."""
        self.metrics: Dict[str, List[float]] = defaultdict(list)
        self.counters: Dict[str, int] = defaultdict(int)
        self.timers: Dict[str, float] = {}

    def record_metric(self, name: str, value: float):
        """Record a metric value.

        Args:
            name: Metric name
            value: Metric value
        """
        self.metrics[name].append(value)

    def increment_counter(self, name: str, amount: int = 1):
        """Increment a counter.

        Args:
            name: Counter name
            amount: Amount to increment
        """
        self.counters[name] += amount

    def start_timer(self, name: str):
        """Start a timer.

        Args:
            name: Timer name
        """
        self.timers[name] = time.time()

    def stop_timer(self, name: str) -> float:
        """Stop a timer and record duration.

        Args:
            name: Timer name

        Returns:
            Duration in seconds
        """
        if name not in self.timers:
            logger.warning(f"Timer '{name}' was not started")
            return 0.0

        duration = time.time() - self.timers[name]
        self.record_metric(f"{name}_duration", duration)
        del self.timers[name]
        return duration

    def get_metric_stats(self, name: str) -> Dict[str, float]:
        """Get statistics for a metric.

        Args:
            name: Metric name

        Returns:
            Dictionary with min, max, mean, median, count
        """
        if name not in self.metrics or not self.metrics[name]:
            return {}

        values = self.metrics[name]
        return {
            "count": len(values),
            "min": min(values),
            "max": max(values),
            "mean": sum(values) / len(values),
            "median": sorted(values)[len(values) // 2],
        }

    def get_all_metrics(self) -> Dict[str, Any]:
        """Get all collected metrics.

        Returns:
            Dictionary with all metrics and counters
        """
        return {
            "metrics": {name: self.get_metric_stats(name) for name in self.metrics},
            "counters": dict(self.counters),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def export_to_dataframe(self) -> pd.DataFrame:
        """Export metrics to DataFrame.

        Returns:
            DataFrame with metrics
        """
        rows = []

        # Add metric statistics
        for name, values in self.metrics.items():
            stats = self.get_metric_stats(name)
            rows.append({
                "metric_name": name,
                "metric_type": "gauge",
                "count": stats.get("count", 0),
                "min": stats.get("min"),
                "max": stats.get("max"),
                "mean": stats.get("mean"),
                "median": stats.get("median"),
            })

        # Add counters
        for name, value in self.counters.items():
            rows.append({
                "metric_name": name,
                "metric_type": "counter",
                "count": value,
                "min": None,
                "max": None,
                "mean": None,
                "median": None,
            })

        return pd.DataFrame(rows)

    def save_to_file(self, output_file: Path):
        """Save metrics to file.

        Args:
            output_file: Output file path (JSON or Parquet)
        """
        output_file = Path(output_file)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        if output_file.suffix == ".json":
            # Save as JSON
            metrics_dict = self.get_all_metrics()
            with open(output_file, "w") as f:
                json.dump(metrics_dict, f, indent=2)
        elif output_file.suffix == ".parquet":
            # Save as Parquet
            df = self.export_to_dataframe()
            df.to_parquet(output_file)
        else:
            raise ValueError(f"Unsupported file format: {output_file.suffix}")

        logger.info(f"Metrics saved to {output_file}")

    def reset(self):
        """Reset all metrics and counters."""
        self.metrics.clear()
        self.counters.clear()
        self.timers.clear()


# Global metrics collector instance
_global_collector: Optional[MetricsCollector] = None


def get_metrics_collector() -> MetricsCollector:
    """Get global metrics collector instance.

    Returns:
        MetricsCollector instance
    """
    global _global_collector
    if _global_collector is None:
        _global_collector = MetricsCollector()
    return _global_collector


class MetricsContext:
    """Context manager for timing operations."""

    def __init__(self, operation_name: str, collector: Optional[MetricsCollector] = None):
        """Initialize MetricsContext.

        Args:
            operation_name: Name of operation to time
            collector: Optional metrics collector (uses global if None)
        """
        self.operation_name = operation_name
        self.collector = collector or get_metrics_collector()

    def __enter__(self):
        """Start timer."""
        self.collector.start_timer(self.operation_name)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Stop timer and record result."""
        duration = self.collector.stop_timer(self.operation_name)
        
        if exc_type is not None:
            # Error occurred
            self.collector.increment_counter(f"{self.operation_name}_errors")
        else:
            # Success
            self.collector.increment_counter(f"{self.operation_name}_success")

        return False  # Don't suppress exceptions

