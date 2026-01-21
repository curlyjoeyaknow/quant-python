"""Tests for signal base classes."""

import pandas as pd
import pytest

from features.time_fence import TimeFenceContext
from signals.base import Signal, SignalPlugin, SignalPluginRegistry, SignalType


class DummySignalPlugin(SignalPlugin):
    """Dummy signal plugin for testing."""

    def generate(self, context: TimeFenceContext):
        """Generate dummy signal."""
        return [
            Signal(
                signal_type=SignalType.ENTER,
                timestamp=context.current_row.name,
                params={"test": "value"},
            )
        ]


class TestSignal:
    """Tests for Signal class."""

    def test_signal_creation(self):
        """Test signal creation."""
        timestamp = pd.Timestamp("2024-01-01")
        signal = Signal(
            signal_type=SignalType.ENTER,
            timestamp=timestamp,
            params={"price": 100.0},
        )

        assert signal.signal_type == SignalType.ENTER
        assert signal.timestamp == timestamp
        assert signal.params == {"price": 100.0}

    def test_signal_to_dict(self):
        """Test signal to dictionary conversion."""
        timestamp = pd.Timestamp("2024-01-01")
        signal = Signal(
            signal_type=SignalType.EXIT,
            timestamp=timestamp,
            params={"price": 110.0, "reason": "take_profit"},
        )

        signal_dict = signal.to_dict()
        assert signal_dict["signal_type"] == "EXIT"
        assert signal_dict["timestamp"] == timestamp
        assert signal_dict["price"] == 110.0
        assert signal_dict["reason"] == "take_profit"

    def test_signal_repr(self):
        """Test signal string representation."""
        timestamp = pd.Timestamp("2024-01-01")
        signal = Signal(
            signal_type=SignalType.ENTER,
            timestamp=timestamp,
            params={},
        )

        repr_str = repr(signal)
        assert "Signal" in repr_str
        assert "ENTER" in repr_str


class TestSignalPlugin:
    """Tests for SignalPlugin base class."""

    def test_plugin_creation(self):
        """Test plugin creation."""
        plugin = DummySignalPlugin(name="Dummy", version="1.0.0", params={"test": "param"})

        assert plugin.name == "Dummy"
        assert plugin.version == "1.0.0"
        assert plugin.params == {"test": "param"}

    def test_plugin_metadata(self):
        """Test plugin metadata."""
        plugin = DummySignalPlugin(name="Dummy", version="1.0.0")
        metadata = plugin.get_metadata()

        assert metadata["name"] == "Dummy"
        assert metadata["version"] == "1.0.0"
        assert metadata["type"] == "SignalPlugin"

    def test_plugin_repr(self):
        """Test plugin string representation."""
        plugin = DummySignalPlugin(name="Dummy", version="1.0.0")
        repr_str = repr(plugin)

        assert "DummySignalPlugin" in repr_str
        assert "Dummy" in repr_str


class TestSignalPluginRegistry:
    """Tests for SignalPluginRegistry."""

    def test_register_plugin(self):
        """Test plugin registration."""
        SignalPluginRegistry.register("TestDummy", DummySignalPlugin)
        assert "TestDummy" in SignalPluginRegistry.list_plugins()

    def test_get_plugin(self):
        """Test getting plugin class."""
        SignalPluginRegistry.register("TestDummy2", DummySignalPlugin)
        plugin_class = SignalPluginRegistry.get("TestDummy2")
        assert plugin_class == DummySignalPlugin

    def test_create_plugin(self):
        """Test creating plugin instance."""
        SignalPluginRegistry.register("TestDummy3", DummySignalPlugin)
        plugin = SignalPluginRegistry.create("TestDummy3", "1.0.0", {"test": "param"})

        assert isinstance(plugin, DummySignalPlugin)
        assert plugin.name == "TestDummy3"
        assert plugin.version == "1.0.0"

    def test_create_nonexistent_plugin(self):
        """Test creating nonexistent plugin raises error."""
        with pytest.raises(ValueError, match="not found"):
            SignalPluginRegistry.create("NonExistent", "1.0.0")

    def test_register_invalid_plugin(self):
        """Test registering invalid plugin raises error."""
        with pytest.raises(TypeError, match="must inherit from SignalPlugin"):
            SignalPluginRegistry.register("Invalid", str)

