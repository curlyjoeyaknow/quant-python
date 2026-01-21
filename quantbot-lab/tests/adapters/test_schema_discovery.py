"""Comprehensive tests for schema discovery."""

import pytest
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime, timezone
import pandas as pd

# Import directly by mocking duckdb first to avoid import errors
with patch('adapters.duckdb_reader.duckdb'):
    from adapters.schema_discovery import SchemaDiscovery, get_clickhouse_schema, get_duckdb_schema


class TestSchemaDiscovery:
    """Tests for SchemaDiscovery class."""

    def test_init(self):
        """Test initialization."""
        discovery = SchemaDiscovery()
        
        assert discovery._clickhouse_schema is None
        assert discovery._duckdb_schema is None

    def test_discover_clickhouse_schema_cached(self):
        """Test schema caching."""
        discovery = SchemaDiscovery()
        
        # Create mock client
        mock_client = Mock()
        mock_result = Mock()
        mock_result.result_rows = [
            ("candles_5m", "timestamp", "DateTime"),
            ("candles_5m", "mint", "String"),
            ("candles_5m", "open", "Float64"),
            ("candles_5m", "high", "Float64"),
            ("candles_5m", "low", "Float64"),
            ("candles_5m", "close", "Float64"),
            ("candles_5m", "volume", "Float64"),
        ]
        mock_client.query.return_value = mock_result
        
        # First call should query
        schema1 = discovery.discover_clickhouse_schema(mock_client, "default")
        assert mock_client.query.call_count == 1
        
        # Second call should use cache
        schema2 = discovery.discover_clickhouse_schema(mock_client, "default")
        assert mock_client.query.call_count == 1  # No additional query
        assert schema1 == schema2

    def test_discover_clickhouse_schema_success(self):
        """Test successful ClickHouse schema discovery."""
        discovery = SchemaDiscovery()
        
        mock_client = Mock()
        mock_result = Mock()
        mock_result.result_rows = [
            ("ohlcv", "timestamp", "DateTime"),
            ("ohlcv", "mint", "String"),
            ("ohlcv", "open", "Float64"),
            ("ohlcv", "high", "Float64"),
            ("ohlcv", "low", "Float64"),
            ("ohlcv", "close", "Float64"),
            ("ohlcv", "volume", "Float64"),
        ]
        mock_client.query.return_value = mock_result
        
        schema = discovery.discover_clickhouse_schema(mock_client, "default")
        
        assert schema["table_name"] == "ohlcv"
        assert schema["timestamp_column"] == "timestamp"
        assert schema["mint_column"] == "mint"
        assert schema["price_columns"]["open"] == "open"
        assert schema["price_columns"]["high"] == "high"
        assert schema["price_columns"]["low"] == "low"
        assert schema["price_columns"]["close"] == "close"
        assert schema["volume_column"] == "volume"
        assert "timestamp" in schema["columns"]

    def test_discover_clickhouse_schema_alternative_names(self):
        """Test ClickHouse schema discovery with alternative column names."""
        discovery = SchemaDiscovery()
        
        mock_client = Mock()
        mock_result = Mock()
        mock_result.result_rows = [
            ("candles", "ts", "DateTime"),
            ("candles", "token", "String"),
            ("candles", "o", "Float64"),
            ("candles", "h", "Float64"),
            ("candles", "l", "Float64"),
            ("candles", "c", "Float64"),
            ("candles", "vol", "Float64"),
        ]
        mock_client.query.return_value = mock_result
        
        schema = discovery.discover_clickhouse_schema(mock_client, "default")
        
        assert schema["table_name"] == "candles"
        assert schema["timestamp_column"] == "ts"
        assert schema["mint_column"] == "token"
        assert schema["price_columns"]["open"] == "o"
        assert schema["price_columns"]["high"] == "h"
        assert schema["price_columns"]["low"] == "l"
        assert schema["price_columns"]["close"] == "c"
        assert schema["volume_column"] == "vol"

    def test_discover_clickhouse_schema_no_match(self):
        """Test ClickHouse schema discovery with no matching table."""
        discovery = SchemaDiscovery()
        
        mock_client = Mock()
        mock_result = Mock()
        mock_result.result_rows = []  # No matching columns
        mock_client.query.return_value = mock_result
        
        schema = discovery.discover_clickhouse_schema(mock_client, "default")
        
        # Should fall back to defaults
        assert schema["table_name"] == "ohlcv"
        assert schema["timestamp_column"] == "timestamp"
        assert schema["mint_column"] == "mint"

    def test_discover_clickhouse_schema_error(self):
        """Test ClickHouse schema discovery with error."""
        discovery = SchemaDiscovery()
        
        mock_client = Mock()
        mock_client.query.side_effect = Exception("Connection error")
        
        schema = discovery.discover_clickhouse_schema(mock_client, "default")
        
        # Should fall back to defaults
        assert schema["table_name"] == "ohlcv"
        assert schema["timestamp_column"] == "timestamp"
        assert schema["mint_column"] == "mint"

    def test_discover_duckdb_schema_cached(self):
        """Test DuckDB schema caching."""
        discovery = SchemaDiscovery()
        
        mock_conn = Mock()
        mock_result = pd.DataFrame({
            "table_name": ["alerts"] * 6,
            "column_name": ["id", "caller_name", "mint", "alert_timestamp", "side", "raw_payload"],
            "data_type": ["VARCHAR", "VARCHAR", "VARCHAR", "TIMESTAMP", "VARCHAR", "JSON"],
        })
        mock_conn.execute.return_value.fetchdf.return_value = mock_result
        
        # First call should query
        schema1 = discovery.discover_duckdb_schema(mock_conn)
        assert mock_conn.execute.call_count == 1
        
        # Second call should use cache
        schema2 = discovery.discover_duckdb_schema(mock_conn)
        assert mock_conn.execute.call_count == 1  # No additional query
        assert schema1 == schema2

    def test_discover_duckdb_schema_success(self):
        """Test successful DuckDB schema discovery."""
        discovery = SchemaDiscovery()
        
        mock_conn = Mock()
        mock_result = pd.DataFrame({
            "table_name": ["alerts"] * 6,
            "column_name": ["id", "caller_name", "mint", "alert_timestamp", "side", "raw_payload"],
            "data_type": ["VARCHAR", "VARCHAR", "VARCHAR", "TIMESTAMP", "VARCHAR", "JSON"],
        })
        mock_conn.execute.return_value.fetchdf.return_value = mock_result
        
        schema = discovery.discover_duckdb_schema(mock_conn)
        
        assert schema["table_name"] == "alerts"
        assert schema["id_column"] == "id"
        assert schema["caller_column"] == "caller_name"
        assert schema["mint_column"] == "mint"
        assert schema["timestamp_column"] == "alert_timestamp"
        assert schema["side_column"] == "side"
        assert schema["payload_column"] == "raw_payload"
        assert "id" in schema["columns"]

    def test_discover_duckdb_schema_alternative_names(self):
        """Test DuckDB schema discovery with alternative column names."""
        discovery = SchemaDiscovery()
        
        mock_conn = Mock()
        mock_result = pd.DataFrame({
            "table_name": ["alerts"] * 5,
            "column_name": ["alert_id", "caller", "token", "ts", "direction"],
            "data_type": ["VARCHAR", "VARCHAR", "VARCHAR", "TIMESTAMP", "VARCHAR"],
        })
        mock_conn.execute.return_value.fetchdf.return_value = mock_result
        
        schema = discovery.discover_duckdb_schema(mock_conn)
        
        assert schema["table_name"] == "alerts"
        assert schema["id_column"] == "alert_id"
        assert schema["caller_column"] == "caller"
        assert schema["mint_column"] == "token"
        assert schema["timestamp_column"] == "ts"
        assert schema["side_column"] == "direction"

    def test_discover_duckdb_schema_no_match(self):
        """Test DuckDB schema discovery with no matching table."""
        discovery = SchemaDiscovery()
        
        mock_conn = Mock()
        mock_result = pd.DataFrame({
            "table_name": ["other_table"],
            "column_name": ["col1"],
            "data_type": ["VARCHAR"],
        })
        mock_conn.execute.return_value.fetchdf.return_value = mock_result
        
        schema = discovery.discover_duckdb_schema(mock_conn)
        
        # Should fall back to defaults
        assert schema["table_name"] == "alerts"
        assert schema["id_column"] == "id"
        assert schema["caller_column"] == "caller_name"

    def test_discover_duckdb_schema_error(self):
        """Test DuckDB schema discovery with error."""
        discovery = SchemaDiscovery()
        
        mock_conn = Mock()
        mock_conn.execute.side_effect = Exception("Query error")
        
        schema = discovery.discover_duckdb_schema(mock_conn)
        
        # Should fall back to defaults
        assert schema["table_name"] == "alerts"
        assert schema["id_column"] == "id"
        assert schema["caller_column"] == "caller_name"

    def test_discover_duckdb_schema_timestamp_substring_match(self):
        """Test DuckDB schema discovery with timestamp column name containing keyword."""
        discovery = SchemaDiscovery()
        
        mock_conn = Mock()
        mock_result = pd.DataFrame({
            "table_name": ["alerts"] * 4,
            "column_name": ["id", "caller_name", "mint", "trigger_time"],
            "data_type": ["VARCHAR", "VARCHAR", "VARCHAR", "TIMESTAMP"],
        })
        mock_conn.execute.return_value.fetchdf.return_value = mock_result
        
        schema = discovery.discover_duckdb_schema(mock_conn)
        
        assert schema["timestamp_column"] == "trigger_time"


class TestGlobalFunctions:
    """Tests for global schema discovery functions."""

    def test_get_clickhouse_schema(self):
        """Test get_clickhouse_schema function."""
        mock_client = Mock()
        mock_result = Mock()
        mock_result.result_rows = [
            ("ohlcv", "timestamp", "DateTime"),
            ("ohlcv", "mint", "String"),
            ("ohlcv", "open", "Float64"),
            ("ohlcv", "high", "Float64"),
            ("ohlcv", "low", "Float64"),
            ("ohlcv", "close", "Float64"),
            ("ohlcv", "volume", "Float64"),
        ]
        mock_client.query.return_value = mock_result
        
        schema = get_clickhouse_schema(mock_client, "default")
        
        assert schema["table_name"] == "ohlcv"
        assert schema["timestamp_column"] == "timestamp"

    def test_get_duckdb_schema(self):
        """Test get_duckdb_schema function."""
        mock_conn = Mock()
        mock_result = pd.DataFrame({
            "table_name": ["alerts"] * 4,
            "column_name": ["id", "caller_name", "mint", "alert_timestamp"],
            "data_type": ["VARCHAR", "VARCHAR", "VARCHAR", "TIMESTAMP"],
        })
        mock_conn.execute.return_value.fetchdf.return_value = mock_result
        
        schema = get_duckdb_schema(mock_conn)
        
        assert schema["table_name"] == "alerts"
        assert schema["id_column"] == "id"

