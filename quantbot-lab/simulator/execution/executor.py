"""Execution policy executor.

This module executes ExecutionPolicyPlugins in priority order and collects trade events.
"""

import logging
from typing import Any, Dict, List

import pandas as pd

from simulator.execution.base import ExecutionPolicyPlugin, TradeEvent
from simulator.state import PositionState
from signals.base import Signal

logger = logging.getLogger(__name__)


class ExecutionPolicyExecutor:
    """Executes ExecutionPolicyPlugins in priority order.

    The executor:
    - Sorts plugins by priority (lower = higher priority)
    - Executes each plugin in order
    - Collects trade events from all plugins
    - Provides deterministic execution
    """

    def __init__(self, plugins: List[ExecutionPolicyPlugin]):
        """Initialize executor with plugins.

        Args:
            plugins: List of ExecutionPolicyPlugin instances
        """
        self.plugins = sorted(plugins)  # Sort by priority
        logger.info(
            f"Initialized ExecutionPolicyExecutor with {len(self.plugins)} plugins: "
            f"{[p.name for p in self.plugins]}"
        )

    def execute(
        self,
        state: PositionState,
        candle: pd.Series,
        signals: List[Signal],
    ) -> List[TradeEvent]:
        """Execute all plugins and collect trade events.

        Args:
            state: Current position state
            candle: Current candle (OHLC)
            signals: Active signals from signal layer

        Returns:
            List of TradeEvent objects from all plugins
        """
        all_events = []
        
        for plugin in self.plugins:
            try:
                events = plugin.execute(state, candle, signals)
                
                # Handle None or empty list
                if events is None:
                    logger.warning(f"Plugin {plugin.name} returned None, treating as empty list")
                    events = []
                
                if events:
                    logger.debug(
                        f"Plugin {plugin.name} generated {len(events)} event(s): "
                        f"{[e.event_type.value for e in events]}"
                    )
                    all_events.extend(events)
                    
            except Exception as e:
                logger.error(
                    f"Error executing plugin {plugin.name}: {e}",
                    exc_info=True,
                )
                # Continue with other plugins
        
        return all_events

    def get_metadata(self) -> Dict[str, Any]:
        """Get executor metadata.

        Returns:
            Dictionary with executor metadata
        """
        return {
            "plugins": [p.get_metadata() for p in self.plugins],
            "plugin_count": len(self.plugins),
            "execution_order": [p.name for p in self.plugins],
        }

    def __repr__(self) -> str:
        """String representation of executor."""
        plugin_names = [p.name for p in self.plugins]
        return f"ExecutionPolicyExecutor(plugins={plugin_names})"
