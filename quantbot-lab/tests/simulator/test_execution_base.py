"""Tests for ExecutionPolicyPlugin base classes."""

import pytest
import pandas as pd
from datetime import datetime, timezone

from simulator.execution.base import (
    ExecutionPolicyPlugin,
    ExecutionPolicyPluginRegistry,
    TradeEvent,
    TradeEventType,
)


class TestTradeEvent:
    """Tests for TradeEvent."""

    def test_trade_event_to_dict(self):
        """Test converting TradeEvent to dictionary."""
        event = TradeEvent(
            event_type=TradeEventType.FILL,
            timestamp=pd.Timestamp("2024-01-01", tz=timezone.utc),
            price=50.0,
            quantity=100.0,
            params={"test": "value"},
        )
        
        result = event.to_dict()
        assert result["event_type"] == "FILL"
        assert result["price"] == 50.0
        assert result["quantity"] == 100.0
        assert result["test"] == "value"


class TestExecutionPolicyPlugin:
    """Tests for ExecutionPolicyPlugin base class."""

    def test_execution_policy_plugin_is_abstract(self):
        """Test that ExecutionPolicyPlugin cannot be instantiated directly."""
        with pytest.raises(TypeError):
            ExecutionPolicyPlugin(name="test", version="1.0.0")

    def test_execution_policy_plugin_get_metadata(self):
        """Test getting plugin metadata."""
        class TestPlugin(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                return []

        plugin = TestPlugin(name="TestPlugin", version="1.0.0", priority=50, params={"window": 20})
        metadata = plugin.get_metadata()
        
        assert metadata["name"] == "TestPlugin"
        assert metadata["version"] == "1.0.0"
        assert metadata["priority"] == 50
        assert metadata["type"] == "ExecutionPolicyPlugin"
        assert metadata["params"] == {"window": 20}

    def test_execution_policy_plugin_repr(self):
        """Test string representation."""
        class TestPlugin(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                return []

        plugin = TestPlugin(name="TestPlugin", version="1.0.0", priority=50)
        repr_str = repr(plugin)
        assert "TestPlugin" in repr_str
        assert "1.0.0" in repr_str
        assert "50" in repr_str

    def test_execution_policy_plugin_priority_comparison(self):
        """Test priority-based comparison."""
        class TestPlugin(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                return []

        plugin1 = TestPlugin(name="Plugin1", version="1.0.0", priority=50)
        plugin2 = TestPlugin(name="Plugin2", version="1.0.0", priority=100)
        
        assert plugin1 < plugin2
        assert plugin2 > plugin1


class TestExecutionPolicyPluginRegistry:
    """Tests for ExecutionPolicyPluginRegistry."""

    def test_register_plugin(self):
        """Test registering a plugin."""
        class TestPlugin(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                return []

        ExecutionPolicyPluginRegistry.register("TestPlugin", TestPlugin)
        assert ExecutionPolicyPluginRegistry.get("TestPlugin") == TestPlugin
        
        # Clean up
        del ExecutionPolicyPluginRegistry._registry["TestPlugin"]

    def test_register_invalid_type(self):
        """Test registering invalid plugin type."""
        with pytest.raises(TypeError, match="must inherit from ExecutionPolicyPlugin"):
            ExecutionPolicyPluginRegistry.register("Invalid", str)

    def test_get_nonexistent(self):
        """Test getting non-existent plugin."""
        assert ExecutionPolicyPluginRegistry.get("NonExistent") is None

    def test_create_plugin(self):
        """Test creating plugin instance."""
        class TestPlugin(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                return []

        ExecutionPolicyPluginRegistry.register("TestPlugin", TestPlugin)
        
        try:
            plugin = ExecutionPolicyPluginRegistry.create(
                "TestPlugin", "1.0.0", priority=50, params={"param": "value"}
            )
            assert isinstance(plugin, TestPlugin)
            assert plugin.name == "TestPlugin"
            assert plugin.version == "1.0.0"
            assert plugin.priority == 50
        finally:
            del ExecutionPolicyPluginRegistry._registry["TestPlugin"]

    def test_create_nonexistent(self):
        """Test creating non-existent plugin."""
        with pytest.raises(ValueError, match="not found"):
            ExecutionPolicyPluginRegistry.create("NonExistent", "1.0.0")

    def test_list_plugins(self):
        """Test listing registered plugins."""
        plugins = ExecutionPolicyPluginRegistry.list_plugins()
        assert isinstance(plugins, list)

