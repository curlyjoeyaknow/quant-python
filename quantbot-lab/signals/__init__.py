"""Signal generation layer.

This module provides the SignalPlugin system for generating
discrete trading signals from features.
"""

from signals.base import Signal, SignalPlugin, SignalPluginRegistry, SignalType
from signals.executor import SignalPipelineExecutor

# Import plugins to trigger auto-registration
import signals.plugins  # noqa: F401

__all__ = [
    "Signal",
    "SignalType",
    "SignalPlugin",
    "SignalPluginRegistry",
    "SignalPipelineExecutor",
]
