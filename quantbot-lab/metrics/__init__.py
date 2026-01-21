"""Metrics and reports layer.

This module provides metric computation, trade derivation, and summary generation.
"""

from metrics.base import MetricPlugin, MetricPluginRegistry
from metrics.trades import TradeDeriver

# Import plugins to trigger registration
import metrics.plugins

__all__ = [
    "MetricPlugin",
    "MetricPluginRegistry",
    "TradeDeriver",
]
