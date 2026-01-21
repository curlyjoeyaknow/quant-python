"""Example SignalPlugin implementations."""

from signals.plugins.breakout_above_high import BreakoutAboveHigh
from signals.plugins.cross_above_vwap import CrossAboveVWAP
from signals.plugins.rsi_oversold import RSIOversold

# Auto-register plugins
from signals.base import SignalPluginRegistry

SignalPluginRegistry.register("CrossAboveVWAP", CrossAboveVWAP)
SignalPluginRegistry.register("RSIOversold", RSIOversold)
SignalPluginRegistry.register("BreakoutAboveHigh", BreakoutAboveHigh)

__all__ = [
    "CrossAboveVWAP",
    "RSIOversold",
    "BreakoutAboveHigh",
]

