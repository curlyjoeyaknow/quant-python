"""Example FeaturePlugin implementations."""

from features.plugins.sma import SMA
from features.plugins.ema import EMA
from features.plugins.rsi import RSI

# Auto-register plugins
from features.base import FeaturePluginRegistry

FeaturePluginRegistry.register("SMA", SMA)
FeaturePluginRegistry.register("EMA", EMA)
FeaturePluginRegistry.register("RSI", RSI)

__all__ = ["SMA", "EMA", "RSI"]

