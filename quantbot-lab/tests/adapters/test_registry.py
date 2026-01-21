"""Tests for adapter registry."""

import pytest

from adapters.registry import AdapterRegistry


class TestAdapterRegistry:
    """Tests for AdapterRegistry."""

    def test_register_clickhouse_reader(self):
        """Test registering ClickHouseReader."""
        from adapters.clickhouse_reader import ClickHouseReader

        AdapterRegistry.register("clickhouse", ClickHouseReader)
        reader_class = AdapterRegistry.get("clickhouse")
        assert reader_class == ClickHouseReader

    def test_register_duckdb_reader(self):
        """Test registering DuckDBReader."""
        from adapters.duckdb_reader import DuckDBReader

        AdapterRegistry.register("duckdb", DuckDBReader)
        reader_class = AdapterRegistry.get("duckdb")
        assert reader_class == DuckDBReader

    def test_get_nonexistent(self):
        """Test getting non-existent adapter."""
        assert AdapterRegistry.get("nonexistent") is None

    def test_list_adapters(self):
        """Test listing registered adapters."""
        adapters = AdapterRegistry.list_adapters()
        assert isinstance(adapters, list)

    def test_create_reader(self):
        """Test creating reader instance."""
        from adapters.clickhouse_reader import ClickHouseReader

        AdapterRegistry.register("clickhouse", ClickHouseReader)
        reader = AdapterRegistry.create("clickhouse")
        assert isinstance(reader, ClickHouseReader)

    def test_create_nonexistent(self):
        """Test creating non-existent adapter."""
        with pytest.raises(ValueError, match="not found"):
            AdapterRegistry.create("nonexistent")

