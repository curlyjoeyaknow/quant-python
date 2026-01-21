"""FillModelPlugin implementations."""

from simulator.fills.base import FillModelPluginRegistry
from simulator.fills.plugins.close_price_fill import ClosePriceFill
from simulator.fills.plugins.fixed_slippage_fill import FixedSlippageFill
from simulator.fills.plugins.volume_slippage_fill import VolumeSlippageFill
from simulator.fills.plugins.latency_fill import LatencyFill
from simulator.fills.plugins.twap_slippage_fill import TWAPSlippageFill

FillModelPluginRegistry.register("ClosePriceFill", ClosePriceFill)
FillModelPluginRegistry.register("FixedSlippageFill", FixedSlippageFill)
FillModelPluginRegistry.register("VolumeSlippageFill", VolumeSlippageFill)
FillModelPluginRegistry.register("LatencyFill", LatencyFill)
FillModelPluginRegistry.register("TWAPSlippageFill", TWAPSlippageFill)

__all__ = [
    "ClosePriceFill",
    "FixedSlippageFill",
    "VolumeSlippageFill",
    "LatencyFill",
    "TWAPSlippageFill",
]

