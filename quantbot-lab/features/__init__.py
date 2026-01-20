"""Feature/Path Builder Layer.

This package provides:
- FeaturePlugin system for computing technical indicators
- Time Fence API for preventing future data access
- Feature pipeline executor
- Example FeaturePlugins
"""

from features.base import FeaturePlugin, FeaturePluginRegistry
from features.time_fence import TimeFenceContext, TimeFenceError

__all__ = [
    "FeaturePlugin",
    "FeaturePluginRegistry",
    "TimeFenceContext",
    "TimeFenceError",
]
