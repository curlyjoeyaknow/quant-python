"""Base classes and interfaces for FeaturePlugin system.

This module defines the abstract base class and interface contracts
for FeaturePlugins that compute technical indicators and features.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import pandas as pd


class FeaturePlugin(ABC):
    """Abstract base class for feature computation plugins.

    FeaturePlugins are pure functions that compute new feature columns
    from candles and existing features. They must:
    - Be pure (no I/O, no globals, no side effects)
    - Not mutate existing columns
    - Only access data up to current timestamp (via Time Fence API)
    - Return new columns only
    """

    def __init__(self, name: str, version: str, params: Optional[Dict[str, Any]] = None):
        """Initialize FeaturePlugin.

        Args:
            name: Plugin name (must be unique)
            version: Plugin version (semver)
            params: Plugin parameters (validated against schema)
        """
        self.name = name
        self.version = version
        self.params = params or {}
        # Note: _validate_params() should be called by subclass after setting attributes
        # We don't call it here because subclasses need to set their attributes first

    @abstractmethod
    def compute(self, context: "TimeFenceContext") -> pd.DataFrame:
        """Compute feature columns for current timestamp.

        Args:
            context: TimeFenceContext providing access to current row and history

        Returns:
            DataFrame with new feature columns (same index as context.current_row)
            Must not mutate existing columns.

        Raises:
            ValueError: If computation fails or violates constraints
        """
        pass

    @abstractmethod
    def get_output_columns(self) -> List[str]:
        """Get list of column names this plugin will produce.

        Returns:
            List of column names that will be added to the candles DataFrame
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
            "type": "FeaturePlugin",
            "params": self.params,
            "output_columns": self.get_output_columns(),
        }

    def __repr__(self) -> str:
        """String representation of plugin."""
        return f"{self.__class__.__name__}(name={self.name}, version={self.version})"


class FeaturePluginRegistry:
    """Registry for FeaturePlugin classes."""

    _registry: Dict[str, type] = {}

    @classmethod
    def register(cls, name: str, plugin_class: type) -> None:
        """Register a FeaturePlugin class.

        Args:
            name: Plugin name
            plugin_class: FeaturePlugin subclass

        Raises:
            TypeError: If plugin_class doesn't inherit from FeaturePlugin
        """
        if not issubclass(plugin_class, FeaturePlugin):
            raise TypeError(f"Plugin {name} must inherit from FeaturePlugin")
        cls._registry[name] = plugin_class

    @classmethod
    def get(cls, name: str) -> Optional[type]:
        """Get a FeaturePlugin class by name.

        Args:
            name: Plugin name

        Returns:
            FeaturePlugin class or None if not found
        """
        return cls._registry.get(name)

    @classmethod
    def create(cls, name: str, version: str, params: Optional[Dict[str, Any]] = None) -> FeaturePlugin:
        """Create a FeaturePlugin instance.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters

        Returns:
            FeaturePlugin instance

        Raises:
            ValueError: If plugin not found
        """
        plugin_class = cls.get(name)
        if plugin_class is None:
            raise ValueError(f"FeaturePlugin '{name}' not found. Available: {cls.list_plugins()}")
        return plugin_class(name=name, version=version, params=params or {})

    @classmethod
    def list_plugins(cls) -> List[str]:
        """List all registered plugin names.

        Returns:
            List of plugin names
        """
        return list(cls._registry.keys())

