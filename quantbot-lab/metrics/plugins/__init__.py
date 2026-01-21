"""MetricPlugin implementations."""

from metrics.base import MetricPluginRegistry
from metrics.plugins.basic_stats import BasicStats
from metrics.plugins.calmar_ratio import CalmarRatio
from metrics.plugins.max_drawdown import MaxDrawdown
from metrics.plugins.sharpe_ratio import SharpeRatio
from metrics.plugins.sortino_ratio import SortinoRatio
from metrics.plugins.var_cvar import VaRCVaR
from metrics.plugins.returns import ReturnMetrics
from metrics.plugins.advanced_ratios import AdvancedRatios
from metrics.plugins.drawdown_extended import DrawdownExtended
from metrics.plugins.volatility import VolatilityMetrics

# Auto-register plugins (note: some plugins self-register on import)
MetricPluginRegistry.register("BasicStats", BasicStats)
MetricPluginRegistry.register("SharpeRatio", SharpeRatio)
MetricPluginRegistry.register("SortinoRatio", SortinoRatio)
MetricPluginRegistry.register("MaxDrawdown", MaxDrawdown)
MetricPluginRegistry.register("CalmarRatio", CalmarRatio)
# New plugins already self-register on import, but explicit registration
# ensures they're in the registry even if import order differs
if "VaRCVaR" not in MetricPluginRegistry.list_plugins():
    MetricPluginRegistry.register("VaRCVaR", VaRCVaR)
if "ReturnMetrics" not in MetricPluginRegistry.list_plugins():
    MetricPluginRegistry.register("ReturnMetrics", ReturnMetrics)
if "AdvancedRatios" not in MetricPluginRegistry.list_plugins():
    MetricPluginRegistry.register("AdvancedRatios", AdvancedRatios)
if "DrawdownExtended" not in MetricPluginRegistry.list_plugins():
    MetricPluginRegistry.register("DrawdownExtended", DrawdownExtended)
if "VolatilityMetrics" not in MetricPluginRegistry.list_plugins():
    MetricPluginRegistry.register("VolatilityMetrics", VolatilityMetrics)

__all__ = [
    "BasicStats",
    "SharpeRatio",
    "SortinoRatio",
    "MaxDrawdown",
    "CalmarRatio",
    "VaRCVaR",
    "ReturnMetrics",
    "AdvancedRatios",
    "DrawdownExtended",
    "VolatilityMetrics",
]

