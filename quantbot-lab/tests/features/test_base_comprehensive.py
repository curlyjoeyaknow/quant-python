"""Comprehensive tests for FeaturePlugin base class."""

import pytest
import pandas as pd

from features.base import FeaturePlugin, FeaturePluginRegistry
from features.plugins.sma import SMA
from features.time_fence import TimeFenceContext


class TestFeaturePluginComprehensive:
    """Comprehensive tests for FeaturePlugin base class."""

    def test_get_metadata(self):
        """Test getting plugin metadata."""
        plugin = SMA(name="TestSMA", version="1.0.0", params={"window": 20})
        metadata = plugin.get_metadata()

        assert metadata["name"] == "TestSMA"
        assert metadata["version"] == "1.0.0"
        assert metadata["type"] == "FeaturePlugin"
        assert metadata["params"] == {"window": 20}
        assert "output_columns" in metadata

    def test_repr(self):
        """Test string representation."""
        plugin = SMA(name="TestSMA", version="1.0.0", params={"window": 20})
        repr_str = repr(plugin)
        assert "SMA" in repr_str
        assert "TestSMA" in repr_str
        assert "1.0.0" in repr_str

    def test_registry_register(self):
        """Test registering a plugin."""
        class TestPlugin(FeaturePlugin):
            def compute(self, context):
                return pd.DataFrame({"test": [1]}, index=[context.current_index])

            def get_output_columns(self):
                return ["test"]

        FeaturePluginRegistry.register("TestPlugin", TestPlugin)
        assert FeaturePluginRegistry.get("TestPlugin") == TestPlugin

        # Clean up
        del FeaturePluginRegistry._registry["TestPlugin"]

    def test_registry_register_invalid_type(self):
        """Test registering invalid plugin type."""
        with pytest.raises(TypeError, match="must inherit from FeaturePlugin"):
            FeaturePluginRegistry.register("Invalid", str)

    def test_registry_get_nonexistent(self):
        """Test getting non-existent plugin."""
        assert FeaturePluginRegistry.get("NonExistent") is None

    def test_registry_list_plugins(self):
        """Test listing registered plugins."""
        plugins = FeaturePluginRegistry.list_plugins()
        assert isinstance(plugins, list)
        assert "SMA" in plugins
        assert "EMA" in plugins

    def test_registry_create_nonexistent(self):
        """Test creating non-existent plugin."""
        with pytest.raises(ValueError, match="not found"):
            FeaturePluginRegistry.create("NonExistent", "1.0.0", {})

