"""Base classes and interfaces for SignalPlugin system.

This module defines the abstract base class and interface contracts
for SignalPlugins that generate discrete trading signals from features.
"""

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Dict, List, Optional

import pandas as pd


class SignalType(Enum):
    """Enumeration of signal types."""

    ENTER = "ENTER"  # Enter a position
    EXIT = "EXIT"  # Exit a position
    SET_STOP = "SET_STOP"  # Set stop loss
    TRAIL_UPDATE = "TRAIL_UPDATE"  # Update trailing stop
    REENTER_ARM = "REENTER_ARM"  # Arm re-entry condition
    TAKE_PROFIT = "TAKE_PROFIT"  # Take profit signal
    SCALE_IN = "SCALE_IN"  # Scale into position
    SCALE_OUT = "SCALE_OUT"  # Scale out of position


class Signal:
    """Represents a discrete trading signal.

    Signals are "intents" that express what should happen,
    but don't execute trades directly. Execution is handled
    by ExecutionPolicyPlugins in the simulator layer.
    """

    def __init__(
        self,
        signal_type: SignalType,
        timestamp: pd.Timestamp,
        params: Optional[Dict[str, Any]] = None,
    ):
        """Initialize Signal.

        Args:
            signal_type: Type of signal
            timestamp: Timestamp when signal was generated
            params: Optional signal parameters (price, quantity, etc.)
        """
        self.signal_type = signal_type
        self.timestamp = timestamp
        self.params = params or {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert signal to dictionary.

        Returns:
            Dictionary representation of signal
        """
        return {
            "signal_type": self.signal_type.value,
            "timestamp": self.timestamp,
            **self.params,
        }

    def __repr__(self) -> str:
        """String representation of signal."""
        return f"Signal(type={self.signal_type.value}, timestamp={self.timestamp}, params={self.params})"


class SignalPlugin(ABC):
    """Abstract base class for signal generation plugins.

    SignalPlugins are pure functions that generate discrete trading signals
    from features and candles. They must:
    - Be pure (no I/O, no globals, no side effects)
    - Only access data up to current timestamp (via Time Fence API)
    - Return discrete signal events (not continuous values)
    - Be derivable from information available at that time
    """

    def __init__(self, name: str, version: str, params: Optional[Dict[str, Any]] = None):
        """Initialize SignalPlugin.

        Args:
            name: Plugin name (must be unique)
            version: Plugin version (semver)
            params: Plugin parameters (validated against schema)
        """
        self.name = name
        self.version = version
        self.params = params or {}

    @abstractmethod
    def generate(self, context: "TimeFenceContext") -> List[Signal]:
        """Generate signals for current timestamp.

        Args:
            context: TimeFenceContext providing access to current row and history

        Returns:
            List of Signal objects (can be empty if no signals generated)

        Raises:
            ValueError: If signal generation fails or violates constraints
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
            "type": "SignalPlugin",
            "params": self.params,
        }

    def __repr__(self) -> str:
        """String representation of plugin."""
        return f"{self.__class__.__name__}(name={self.name}, version={self.version})"


class SignalPluginRegistry:
    """Registry for SignalPlugin classes."""

    _registry: Dict[str, type] = {}

    @classmethod
    def register(cls, name: str, plugin_class: type) -> None:
        """Register a SignalPlugin class.

        Args:
            name: Plugin name
            plugin_class: SignalPlugin subclass

        Raises:
            TypeError: If plugin_class doesn't inherit from SignalPlugin
        """
        if not issubclass(plugin_class, SignalPlugin):
            raise TypeError(f"Plugin {name} must inherit from SignalPlugin")
        cls._registry[name] = plugin_class

    @classmethod
    def get(cls, name: str) -> Optional[type]:
        """Get a SignalPlugin class by name.

        Args:
            name: Plugin name

        Returns:
            SignalPlugin class or None if not found
        """
        return cls._registry.get(name)

    @classmethod
    def create(cls, name: str, version: str, params: Optional[Dict[str, Any]] = None) -> SignalPlugin:
        """Create a SignalPlugin instance.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters

        Returns:
            SignalPlugin instance

        Raises:
            ValueError: If plugin not found
        """
        plugin_class = cls.get(name)
        if plugin_class is None:
            raise ValueError(f"SignalPlugin '{name}' not found. Available: {cls.list_plugins()}")
        return plugin_class(name=name, version=version, params=params or {})

    @classmethod
    def list_plugins(cls) -> List[str]:
        """List all registered plugin names.

        Returns:
            List of plugin names
        """
        return list(cls._registry.keys())

