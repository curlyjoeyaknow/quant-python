"""Tests for FillModelPlugin base classes."""

import pytest
import pandas as pd
from datetime import datetime, timezone

from simulator.fills.base import (
    FillModelPlugin,
    FillModelPluginRegistry,
    FillEvent,
    OrderIntent,
)


class TestOrderIntent:
    """Tests for OrderIntent."""

    def test_order_intent_to_dict(self):
        """Test converting OrderIntent to dictionary."""
        intent = OrderIntent(
            side="BUY",
            quantity=100.0,
            timestamp=pd.Timestamp("2024-01-01", tz=timezone.utc),
            order_type="LIMIT",
            limit_price=50.0,
            params={"test": "value"},
        )
        
        result = intent.to_dict()
        assert result["side"] == "BUY"
        assert result["quantity"] == 100.0
        assert result["order_type"] == "LIMIT"
        assert result["limit_price"] == 50.0
        assert result["test"] == "value"


class TestFillEvent:
    """Tests for FillEvent."""

    def test_fill_event_to_dict(self):
        """Test converting FillEvent to dictionary."""
        intent = OrderIntent(
            side="BUY",
            quantity=100.0,
            timestamp=pd.Timestamp("2024-01-01", tz=timezone.utc),
        )
        
        fill = FillEvent(
            side="BUY",
            quantity=100.0,
            fill_price=50.0,
            timestamp=pd.Timestamp("2024-01-01", tz=timezone.utc),
            order_intent=intent,
            params={"slippage": 0.1},
        )
        
        result = fill.to_dict()
        assert result["side"] == "BUY"
        assert result["quantity"] == 100.0
        assert result["fill_price"] == 50.0
        assert result["order_type"] == "MARKET"
        assert result["slippage"] == 0.1


class TestFillModelPlugin:
    """Tests for FillModelPlugin base class."""

    def test_fill_model_plugin_is_abstract(self):
        """Test that FillModelPlugin cannot be instantiated directly."""
        with pytest.raises(TypeError):
            FillModelPlugin(name="test", version="1.0.0")

    def test_fill_model_plugin_get_metadata(self):
        """Test getting plugin metadata."""
        class TestPlugin(FillModelPlugin):
            def fill(self, order_intent, candle):
                return FillEvent(
                    side=order_intent.side,
                    quantity=order_intent.quantity,
                    fill_price=50.0,
                    timestamp=order_intent.timestamp,
                    order_intent=order_intent,
                )

        plugin = TestPlugin(name="TestPlugin", version="1.0.0", params={"window": 20})
        metadata = plugin.get_metadata()
        
        assert metadata["name"] == "TestPlugin"
        assert metadata["version"] == "1.0.0"
        assert metadata["type"] == "FillModelPlugin"
        assert metadata["params"] == {"window": 20}

    def test_fill_model_plugin_repr(self):
        """Test string representation."""
        class TestPlugin(FillModelPlugin):
            def fill(self, order_intent, candle):
                return FillEvent(
                    side=order_intent.side,
                    quantity=order_intent.quantity,
                    fill_price=50.0,
                    timestamp=order_intent.timestamp,
                    order_intent=order_intent,
                )

        plugin = TestPlugin(name="TestPlugin", version="1.0.0")
        repr_str = repr(plugin)
        assert "TestPlugin" in repr_str
        assert "TestPlugin" in repr_str
        assert "1.0.0" in repr_str


class TestFillModelPluginRegistry:
    """Tests for FillModelPluginRegistry."""

    def test_register_plugin(self):
        """Test registering a plugin."""
        class TestPlugin(FillModelPlugin):
            def fill(self, order_intent, candle):
                return FillEvent(
                    side=order_intent.side,
                    quantity=order_intent.quantity,
                    fill_price=50.0,
                    timestamp=order_intent.timestamp,
                    order_intent=order_intent,
                )

        FillModelPluginRegistry.register("TestPlugin", TestPlugin)
        assert FillModelPluginRegistry.get("TestPlugin") == TestPlugin
        
        # Clean up
        del FillModelPluginRegistry._registry["TestPlugin"]

    def test_register_invalid_type(self):
        """Test registering invalid plugin type."""
        with pytest.raises(TypeError, match="must inherit from FillModelPlugin"):
            FillModelPluginRegistry.register("Invalid", str)

    def test_get_nonexistent(self):
        """Test getting non-existent plugin."""
        assert FillModelPluginRegistry.get("NonExistent") is None

    def test_create_plugin(self):
        """Test creating plugin instance."""
        class TestPlugin(FillModelPlugin):
            def fill(self, order_intent, candle):
                return FillEvent(
                    side=order_intent.side,
                    quantity=order_intent.quantity,
                    fill_price=50.0,
                    timestamp=order_intent.timestamp,
                    order_intent=order_intent,
                )

        FillModelPluginRegistry.register("TestPlugin", TestPlugin)
        
        try:
            plugin = FillModelPluginRegistry.create("TestPlugin", "1.0.0", {"param": "value"})
            assert isinstance(plugin, TestPlugin)
            assert plugin.name == "TestPlugin"
            assert plugin.version == "1.0.0"
        finally:
            del FillModelPluginRegistry._registry["TestPlugin"]

    def test_create_nonexistent(self):
        """Test creating non-existent plugin."""
        with pytest.raises(ValueError, match="not found"):
            FillModelPluginRegistry.create("NonExistent", "1.0.0")

    def test_list_plugins(self):
        """Test listing registered plugins."""
        plugins = FillModelPluginRegistry.list_plugins()
        assert isinstance(plugins, list)

