"""Tests for metrics collection."""

import json
import time
from pathlib import Path
from uuid import uuid4

import pandas as pd
import pytest

from observability.metrics import (
    MetricsCollector,
    MetricsContext,
    get_metrics_collector,
)


class TestMetricsCollector:
    """Test MetricsCollector."""

    def test_record_metric(self):
        """Test recording a metric."""
        collector = MetricsCollector()
        collector.record_metric("test_metric", 1.5)

        stats = collector.get_metric_stats("test_metric")
        assert stats["count"] == 1
        assert stats["min"] == 1.5
        assert stats["max"] == 1.5
        assert stats["mean"] == 1.5

    def test_increment_counter(self):
        """Test incrementing a counter."""
        collector = MetricsCollector()
        collector.increment_counter("test_counter")
        collector.increment_counter("test_counter", 2)

        assert collector.counters["test_counter"] == 3

    def test_timer(self):
        """Test timer functionality."""
        collector = MetricsCollector()
        collector.start_timer("test_timer")
        time.sleep(0.1)
        duration = collector.stop_timer("test_timer")

        assert duration > 0
        assert duration < 1.0  # Should be around 0.1 seconds

        # Check metric was recorded
        stats = collector.get_metric_stats("test_timer_duration")
        assert stats["count"] == 1

    def test_get_metric_stats_empty(self):
        """Test getting stats for non-existent metric."""
        collector = MetricsCollector()
        stats = collector.get_metric_stats("nonexistent")
        assert stats == {}

    def test_get_all_metrics(self):
        """Test getting all metrics."""
        collector = MetricsCollector()
        collector.record_metric("metric1", 1.0)
        collector.record_metric("metric1", 2.0)
        collector.increment_counter("counter1")

        all_metrics = collector.get_all_metrics()
        assert "metrics" in all_metrics
        assert "counters" in all_metrics
        assert "timestamp" in all_metrics
        assert all_metrics["counters"]["counter1"] == 1

    def test_export_to_dataframe(self):
        """Test exporting metrics to DataFrame."""
        collector = MetricsCollector()
        collector.record_metric("metric1", 1.0)
        collector.record_metric("metric1", 2.0)
        collector.increment_counter("counter1")

        df = collector.export_to_dataframe()
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 2  # One metric, one counter

    def test_save_to_file_json(self, tmp_path):
        """Test saving metrics to JSON file."""
        collector = MetricsCollector()
        collector.record_metric("test_metric", 1.5)
        collector.increment_counter("test_counter")

        output_file = tmp_path / "metrics.json"
        collector.save_to_file(output_file)

        assert output_file.exists()
        data = json.loads(output_file.read_text())
        assert "metrics" in data
        assert "counters" in data

    def test_save_to_file_parquet(self, tmp_path):
        """Test saving metrics to Parquet file."""
        collector = MetricsCollector()
        collector.record_metric("test_metric", 1.5)
        collector.increment_counter("test_counter")

        output_file = tmp_path / "metrics.parquet"
        collector.save_to_file(output_file)

        assert output_file.exists()
        df = pd.read_parquet(output_file)
        assert len(df) == 2

    def test_reset(self):
        """Test resetting metrics."""
        collector = MetricsCollector()
        collector.record_metric("test_metric", 1.0)
        collector.increment_counter("test_counter")
        collector.start_timer("test_timer")

        collector.reset()

        assert len(collector.metrics) == 0
        assert len(collector.counters) == 0
        assert len(collector.timers) == 0


class TestMetricsContext:
    """Test MetricsContext."""

    def test_successful_operation(self):
        """Test timing a successful operation."""
        collector = MetricsCollector()
        with MetricsContext("test_op", collector=collector):
            time.sleep(0.05)

        stats = collector.get_metric_stats("test_op_duration")
        assert stats["count"] == 1
        assert collector.counters["test_op_success"] == 1
        assert collector.counters.get("test_op_errors", 0) == 0

    def test_failed_operation(self):
        """Test timing a failed operation."""
        collector = MetricsCollector()
        with pytest.raises(ValueError):
            with MetricsContext("test_op", collector=collector):
                raise ValueError("Test error")

        assert collector.counters["test_op_errors"] == 1
        assert collector.counters.get("test_op_success", 0) == 0


class TestGlobalCollector:
    """Test global metrics collector."""

    def test_get_metrics_collector(self):
        """Test getting global collector."""
        collector1 = get_metrics_collector()
        collector2 = get_metrics_collector()

        assert collector1 is collector2

