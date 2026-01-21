"""FillModelPlugin implementations."""

from simulator.fills.base import FillModelPluginRegistry
from simulator.fills.plugins.close_price_fill import ClosePriceFill
from simulator.fills.plugins.fixed_slippage_fill import FixedSlippageFill
from simulator.fills.plugins.volume_slippage_fill import VolumeSlippageFill
from simulator.fills.plugins.latency_fill import LatencyFill

FillModelPluginRegistry.register("ClosePriceFill", ClosePriceFill)
FillModelPluginRegistry.register("FixedSlippageFill", FixedSlippageFill)
FillModelPluginRegistry.register("VolumeSlippageFill", VolumeSlippageFill)
FillModelPluginRegistry.register("LatencyFill", LatencyFill)

__all__ = ["ClosePriceFill", "FixedSlippageFill", "VolumeSlippageFill", "LatencyFill"]

