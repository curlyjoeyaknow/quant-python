"""Base classes for MetricPlugin system.

This module defines the abstract base class and interface contracts
for MetricPlugins that compute performance metrics.

Also provides utilities for path metrics aggregation from Truth Layer.
"""

import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import pandas as pd

logger = logging.getLogger(__name__)


class MetricPlugin(ABC):
    """Abstract base class for metric computation plugins.

    MetricPlugins compute performance metrics from trades and events.
    They must:
    - Be pure functions (no I/O, no globals, no side effects)
    - Be deterministic (same inputs → same outputs)
    - Return a dictionary of metric name → value pairs
    """

    def __init__(self, name: str, version: str, params: Optional[Dict[str, Any]] = None):
        """Initialize MetricPlugin.

        Args:
            name: Plugin name (must be unique)
            version: Plugin version (semver)
            params: Plugin parameters (validated against schema)
        """
        self.name = name
        self.version = version
        self.params = params or {}
        self._validate_params()

    @abstractmethod
    def compute(
        self,
        trades_df: pd.DataFrame,
        events_df: Optional[pd.DataFrame] = None,
        initial_capital: float = 10000.0,
    ) -> Dict[str, Any]:
        """Compute metrics from trades and events.

        Args:
            trades_df: DataFrame with trades
            events_df: Optional DataFrame with events
            initial_capital: Initial capital for calculations

        Returns:
            Dictionary of metric name → value pairs

        Raises:
            ValueError: If computation fails or violates constraints
        """
        pass

    def _validate_params(self) -> None:
        """Validate plugin parameters against schema.

        Raises:
            ValueError: If parameters are invalid
        """
        # Base implementation - subclasses can override
        pass

    def get_metadata(self) -> Dict[str, Any]:
        """Get plugin metadata.

        Returns:
            Dictionary with plugin metadata
        """
        return {
            "name": self.name,
            "version": self.version,
            "type": "MetricPlugin",
            "params": self.params,
        }

    def __repr__(self) -> str:
        """String representation of plugin."""
        return f"{self.__class__.__name__}(name={self.name}, version={self.version})"


class MetricPluginRegistry:
    """Registry for MetricPlugin classes."""

    _registry: Dict[str, type] = {}

    @classmethod
    def register(cls, name: str, plugin_class: type) -> None:
        """Register a MetricPlugin class.

        Args:
            name: Plugin name
            plugin_class: MetricPlugin subclass

        Raises:
            TypeError: If plugin_class doesn't inherit from MetricPlugin
        """
        if not issubclass(plugin_class, MetricPlugin):
            raise TypeError(f"Plugin {name} must inherit from MetricPlugin")
        cls._registry[name] = plugin_class
        logger.debug(f"Registered MetricPlugin: {name}")

    @classmethod
    def get(cls, name: str) -> Optional[type]:
        """Get a MetricPlugin class by name.

        Args:
            name: Plugin name

        Returns:
            MetricPlugin class or None if not found
        """
        return cls._registry.get(name)

    @classmethod
    def create(
        cls, name: str, version: str, params: Optional[Dict[str, Any]] = None
    ) -> MetricPlugin:
        """Create a MetricPlugin instance.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters

        Returns:
            MetricPlugin instance

        Raises:
            ValueError: If plugin not found
        """
        plugin_class = cls.get(name)
        if plugin_class is None:
            raise ValueError(f"MetricPlugin '{name}' not found. Available: {cls.list_plugins()}")
        return plugin_class(name=name, version=version, params=params or {})

    @classmethod
    def list_plugins(cls) -> List[str]:
        """List all registered plugin names.

        Returns:
            List of plugin names
        """
        return list(cls._registry.keys())


# Path Metrics Schema and Aggregation Utilities

PATH_METRICS_SCHEMA = {
    "alert_id": "string",
    "mint": "string",
    "caller_name": "string",
    "entry_time": "datetime64[ns]",
    "entry_price": "float64",
    "ath": "float64",
    "atl": "float64",
    "ath_time": "datetime64[ns]",
    "atl_time": "datetime64[ns]",
    "max_multiple": "float64",
    "min_multiple": "float64",
    "hit_2x": "bool",
    "hit_3x": "bool",
    "hit_4x": "bool",
    "hit_5x": "bool",
    "hit_10x": "bool",
    "time_to_2x": "float64",  # seconds
    "time_to_3x": "float64",
    "time_to_4x": "float64",
    "time_to_5x": "float64",
    "time_to_10x": "float64",
    "max_drawdown": "float64",
    "max_drawdown_time": "datetime64[ns]",
    "transitions": "string",
    "num_transitions": "int64",
}


def aggregate_path_metrics(
    path_metrics_df: pd.DataFrame,
    group_by: Optional[str] = None,
) -> Dict[str, Any]:
    """Aggregate path metrics from Truth Layer.
    
    Computes aggregate statistics from path metrics DataFrame,
    optionally grouped by caller_name or mint.
    
    Args:
        path_metrics_df: DataFrame with path metrics (from Truth Layer)
        group_by: Optional column to group by ("caller_name", "mint", or None)
    
    Returns:
        Dictionary with aggregated metrics:
        - total_alerts: Total number of alerts
        - hit_2x_count: Number of alerts that hit 2x
        - hit_2x_pct: Percentage that hit 2x
        - hit_3x_count, hit_3x_pct: Same for 3x
        - hit_4x_count, hit_4x_pct: Same for 4x
        - hit_5x_count, hit_5x_pct: Same for 5x
        - hit_10x_count, hit_10x_pct: Same for 10x
        - median_time_to_2x: Median time to 2x (seconds)
        - median_time_to_3x: Median time to 3x (seconds)
        - mean_max_multiple: Mean maximum multiple reached
        - median_max_multiple: Median maximum multiple reached
        - mean_max_drawdown: Mean maximum drawdown
        - median_max_drawdown: Median maximum drawdown
        - mean_num_transitions: Mean number of transitions
        - If group_by is specified, returns nested dict with per-group metrics
    """
    if path_metrics_df.empty:
        return {
            "total_alerts": 0,
            "hit_2x_count": 0,
            "hit_2x_pct": 0.0,
            "hit_3x_count": 0,
            "hit_3x_pct": 0.0,
            "hit_4x_count": 0,
            "hit_4x_pct": 0.0,
            "hit_5x_count": 0,
            "hit_5x_pct": 0.0,
            "hit_10x_count": 0,
            "hit_10x_pct": 0.0,
        }
    
    if group_by:
        # Group by specified column
        groups = path_metrics_df.groupby(group_by)
        result = {}
        
        for group_name, group_df in groups:
            result[group_name] = aggregate_path_metrics(group_df, group_by=None)
        
        return result
    
    # Aggregate all metrics
    total = len(path_metrics_df)
    
    # Multiple hits
    hit_2x_count = path_metrics_df["hit_2x"].sum() if "hit_2x" in path_metrics_df.columns else 0
    hit_3x_count = path_metrics_df["hit_3x"].sum() if "hit_3x" in path_metrics_df.columns else 0
    hit_4x_count = path_metrics_df["hit_4x"].sum() if "hit_4x" in path_metrics_df.columns else 0
    hit_5x_count = path_metrics_df["hit_5x"].sum() if "hit_5x" in path_metrics_df.columns else 0
    hit_10x_count = path_metrics_df["hit_10x"].sum() if "hit_10x" in path_metrics_df.columns else 0
    
    # Time to multiples (only for alerts that hit)
    time_to_2x = path_metrics_df[path_metrics_df["hit_2x"]]["time_to_2x"] if "time_to_2x" in path_metrics_df.columns else pd.Series(dtype=float)
    time_to_3x = path_metrics_df[path_metrics_df["hit_3x"]]["time_to_3x"] if "time_to_3x" in path_metrics_df.columns else pd.Series(dtype=float)
    
    # Max multiple and drawdown
    max_multiple = path_metrics_df["max_multiple"] if "max_multiple" in path_metrics_df.columns else pd.Series(dtype=float)
    max_drawdown = path_metrics_df["max_drawdown"] if "max_drawdown" in path_metrics_df.columns else pd.Series(dtype=float)
    num_transitions = path_metrics_df["num_transitions"] if "num_transitions" in path_metrics_df.columns else pd.Series(dtype=int)
    
    result = {
        "total_alerts": total,
        "hit_2x_count": int(hit_2x_count),
        "hit_2x_pct": float(hit_2x_count / total * 100) if total > 0 else 0.0,
        "hit_3x_count": int(hit_3x_count),
        "hit_3x_pct": float(hit_3x_count / total * 100) if total > 0 else 0.0,
        "hit_4x_count": int(hit_4x_count),
        "hit_4x_pct": float(hit_4x_count / total * 100) if total > 0 else 0.0,
        "hit_5x_count": int(hit_5x_count),
        "hit_5x_pct": float(hit_5x_count / total * 100) if total > 0 else 0.0,
        "hit_10x_count": int(hit_10x_count),
        "hit_10x_pct": float(hit_10x_count / total * 100) if total > 0 else 0.0,
    }
    
    # Add time-to-multiple statistics if available
    if not time_to_2x.empty:
        result["median_time_to_2x"] = float(time_to_2x.median())
        result["mean_time_to_2x"] = float(time_to_2x.mean())
        result["min_time_to_2x"] = float(time_to_2x.min())
        result["max_time_to_2x"] = float(time_to_2x.max())
    
    if not time_to_3x.empty:
        result["median_time_to_3x"] = float(time_to_3x.median())
        result["mean_time_to_3x"] = float(time_to_3x.mean())
        result["min_time_to_3x"] = float(time_to_3x.min())
        result["max_time_to_3x"] = float(time_to_3x.max())
    
    # Add multiple and drawdown statistics
    if not max_multiple.empty:
        result["mean_max_multiple"] = float(max_multiple.mean())
        result["median_max_multiple"] = float(max_multiple.median())
        result["min_max_multiple"] = float(max_multiple.min())
        result["max_max_multiple"] = float(max_multiple.max())
    
    if not max_drawdown.empty:
        result["mean_max_drawdown"] = float(max_drawdown.mean())
        result["median_max_drawdown"] = float(max_drawdown.median())
        result["min_max_drawdown"] = float(max_drawdown.min())
        result["max_max_drawdown"] = float(max_drawdown.max())
    
    # Add transition statistics
    if not num_transitions.empty:
        result["mean_num_transitions"] = float(num_transitions.mean())
        result["median_num_transitions"] = float(num_transitions.median())
        result["max_num_transitions"] = int(num_transitions.max())
    
    return result


def validate_path_metrics_schema(path_metrics_df: pd.DataFrame) -> bool:
    """Validate that DataFrame matches path metrics schema.
    
    Args:
        path_metrics_df: DataFrame to validate
    
    Returns:
        True if schema is valid
    
    Raises:
        ValueError: If schema is invalid
    """
    required_columns = set(PATH_METRICS_SCHEMA.keys())
    actual_columns = set(path_metrics_df.columns)
    
    missing_columns = required_columns - actual_columns
    if missing_columns:
        raise ValueError(
            f"Path metrics DataFrame missing required columns: {missing_columns}"
        )
    
    # Check data types (basic validation)
    for col, expected_dtype in PATH_METRICS_SCHEMA.items():
        if col in path_metrics_df.columns:
            actual_dtype = str(path_metrics_df[col].dtype)
            # Allow some flexibility in dtype checking
            if expected_dtype == "float64" and not actual_dtype.startswith("float"):
                logger.warning(
                    f"Column {col} expected float64, got {actual_dtype}"
                )
            elif expected_dtype == "bool" and actual_dtype != "bool":
                logger.warning(
                    f"Column {col} expected bool, got {actual_dtype}"
                )
    
    return True
