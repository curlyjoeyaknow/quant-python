"""ExecutionPolicyPlugin implementations."""

from simulator.execution.base import ExecutionPolicyPluginRegistry
from simulator.execution.plugins.trailing_stop import TrailingStop
from simulator.execution.plugins.fixed_stop import FixedStop
from simulator.execution.plugins.ladder_exits import LadderExits
from simulator.execution.plugins.break_even_rule import BreakEvenRule
from simulator.execution.plugins.reentry_rule import ReEntryRule
from simulator.execution.plugins.position_sizing import PositionSizing
from simulator.execution.plugins.perfect_fill import PerfectFill
from simulator.execution.plugins.fixed_slippage import FixedSlippage
from simulator.execution.plugins.latency_model import LatencyModel

# Register all plugins
ExecutionPolicyPluginRegistry.register("TrailingStop", TrailingStop)
ExecutionPolicyPluginRegistry.register("FixedStop", FixedStop)
ExecutionPolicyPluginRegistry.register("LadderExits", LadderExits)
ExecutionPolicyPluginRegistry.register("BreakEvenRule", BreakEvenRule)
ExecutionPolicyPluginRegistry.register("ReEntryRule", ReEntryRule)
ExecutionPolicyPluginRegistry.register("PositionSizing", PositionSizing)
ExecutionPolicyPluginRegistry.register("PerfectFill", PerfectFill)
ExecutionPolicyPluginRegistry.register("FixedSlippage", FixedSlippage)
ExecutionPolicyPluginRegistry.register("LatencyModel", LatencyModel)

__all__ = [
    "TrailingStop",
    "FixedStop",
    "LadderExits",
    "BreakEvenRule",
    "ReEntryRule",
    "PositionSizing",
    "PerfectFill",
    "FixedSlippage",
    "LatencyModel",
]

