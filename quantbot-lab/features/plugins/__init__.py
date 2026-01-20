"""Example FeaturePlugin implementations."""

from features.plugins.drawdown import DrawdownFromPeak
from features.plugins.ema import EMA
from features.plugins.macd import MACD
from features.plugins.rolling_volume import RollingVolume
from features.plugins.rsi import RSI
from features.plugins.sma import SMA
from features.plugins.volatility import Volatility
from features.plugins.vwap import VWAP

# Auto-register plugins
from features.base import FeaturePluginRegistry

FeaturePluginRegistry.register("SMA", SMA)
FeaturePluginRegistry.register("EMA", EMA)
FeaturePluginRegistry.register("RSI", RSI)
FeaturePluginRegistry.register("MACD", MACD)
FeaturePluginRegistry.register("VWAP", VWAP)
FeaturePluginRegistry.register("RollingVolume", RollingVolume)
FeaturePluginRegistry.register("DrawdownFromPeak", DrawdownFromPeak)
FeaturePluginRegistry.register("Volatility", Volatility)

__all__ = [
    "SMA",
    "EMA",
    "RSI",
    "MACD",
    "VWAP",
    "RollingVolume",
    "DrawdownFromPeak",
    "Volatility",
]

