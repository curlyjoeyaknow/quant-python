"""Comprehensive tests for DuckDBReader with mocks."""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timezone
import pandas as pd

from adapters.duckdb_reader import DuckDBReader, AlertFilters


class TestDuckDBReaderComprehensive:
    """Comprehensive tests for DuckDBReader."""

    def test_init_defaults(self):
        """Test initialization with default parameters."""
        reader = DuckDBReader()
        
        assert reader.database_path is None
        assert reader.read_only is True
        assert reader._connection is None

    def test_init_with_path(self):
        """Test initialization with database path."""
        reader = DuckDBReader(database_path="/path/to/db.duckdb", read_only=False)
        
        assert reader.database_path == "/path/to/db.duckdb"
        assert reader.read_only is False

    @patch('adapters.duckdb_reader.duckdb.connect')
    def test_connect_in_memory(self, mock_connect):
        """Test connecting to in-memory database."""
        mock_conn = Mock()
        mock_connect.return_value = mock_conn
        
        reader = DuckDBReader()
        reader.connect()
        
        assert reader._connection == mock_conn
        mock_connect.assert_called_once_with(":memory:", read_only=True)

    @patch('adapters.duckdb_reader.duckdb.connect')
    def test_connect_file_based(self, mock_connect):
        """Test connecting to file-based database."""
        mock_conn = Mock()
        mock_connect.return_value = mock_conn
        
        reader = DuckDBReader(database_path="/path/to/db.duckdb")
        reader.connect()
        
        assert reader._connection == mock_conn
        mock_connect.assert_called_once_with("/path/to/db.duckdb", read_only=True)

    @patch('adapters.duckdb_reader.duckdb.connect')
    def test_close(self, mock_connect):
        """Test closing connection."""
        mock_conn = Mock()
        mock_connect.return_value = mock_conn
        
        reader = DuckDBReader()
        reader.connect()
        reader.close()
        
        mock_conn.close.assert_called_once()
        assert reader._connection is None

    def test_context_manager(self):
        """Test using reader as context manager."""
        with patch('adapters.duckdb_reader.duckdb.connect') as mock_connect:
            mock_conn = Mock()
            mock_connect.return_value = mock_conn
            
            with DuckDBReader() as reader:
                assert reader._connection == mock_conn
            
            mock_conn.close.assert_called_once()

    def test_get_alerts_not_connected(self):
        """Test get_alerts raises error when not connected."""
        reader = DuckDBReader()
        filters = AlertFilters()
        
        with pytest.raises(RuntimeError, match="Not connected"):
            reader.get_alerts(filters)

    @patch('adapters.duckdb_reader.duckdb.connect')
    def test_get_alerts_success(self, mock_connect):
        """Test successful get_alerts query."""
        mock_conn = Mock()
        mock_connect.return_value = mock_conn
        
        # Mock execute and fetchdf
        mock_result = pd.DataFrame({
            "alert_timestamp": pd.date_range("2024-01-01", periods=5, freq="1h", tz=timezone.utc),
            "caller_name": ["caller1"] * 5,
            "mint": ["token123"] * 5,
            "alert_type": ["buy"] * 5,
        })
        mock_conn.execute.return_value.fetchdf.return_value = mock_result
        
        reader = DuckDBReader()
        reader.connect()
        
        filters = AlertFilters(
            from_time=datetime(2024, 1, 1, tzinfo=timezone.utc),
            to_time=datetime(2024, 1, 2, tzinfo=timezone.utc),
        )
        
        df = reader.get_alerts(filters)
        
        assert len(df) == 5
        assert "alert_timestamp" in df.columns

    @patch('adapters.duckdb_reader.duckdb.connect')
    def test_get_alerts_with_all_filters(self, mock_connect):
        """Test get_alerts with all filters."""
        mock_conn = Mock()
        mock_connect.return_value = mock_conn
        
        mock_result = pd.DataFrame()
        mock_conn.execute.return_value.fetchdf.return_value = mock_result
        
        reader = DuckDBReader()
        reader.connect()
        
        filters = AlertFilters(
            from_time=datetime(2024, 1, 1, tzinfo=timezone.utc),
            to_time=datetime(2024, 1, 2, tzinfo=timezone.utc),
            caller_name="caller1",
            mint="token123",
        )
        
        reader.get_alerts(filters)
        
        # Verify query includes all filters
        call_args = mock_conn.execute.call_args
        query = call_args[0][0]
        assert "caller_name" in query or "caller" in query
        assert "mint" in query

    @patch('adapters.duckdb_reader.duckdb.connect')
    def test_query_alerts_not_connected(self, mock_connect):
        """Test query_alerts raises error when not connected."""
        reader = DuckDBReader()
        
        with pytest.raises(RuntimeError, match="Not connected"):
            reader.query_alerts("SELECT * FROM alerts")

    @patch('adapters.duckdb_reader.duckdb.connect')
    def test_query_alerts_success(self, mock_connect):
        """Test successful query_alerts."""
        mock_conn = Mock()
        mock_connect.return_value = mock_conn
        
        mock_result = pd.DataFrame({"col1": [1, 2, 3]})
        mock_conn.execute.return_value.fetchdf.return_value = mock_result
        
        reader = DuckDBReader()
        reader.connect()
        
        df = reader.query_alerts("SELECT * FROM alerts")
        
        assert len(df) == 3

    @patch('adapters.duckdb_reader.duckdb.connect')
    def test_query_alerts_forbidden_keywords(self, mock_connect):
        """Test query_alerts rejects forbidden keywords."""
        reader = DuckDBReader()
        reader.connect()
        
        forbidden = ["INSERT", "UPDATE", "DELETE", "DROP", "CREATE", "ALTER", "TRUNCATE"]
        
        for keyword in forbidden:
            with pytest.raises(ValueError, match="forbidden keyword|read-only"):
                reader.query_alerts(f"{keyword} INTO alerts")

    @patch('adapters.duckdb_reader.duckdb.connect')
    def test_query_alerts_non_select(self, mock_connect):
        """Test query_alerts rejects non-SELECT queries."""
        reader = DuckDBReader()
        reader.connect()
        
        with pytest.raises(ValueError, match="Only SELECT queries"):
            reader.query_alerts("UPDATE alerts SET col1=1")

    @patch('adapters.duckdb_reader.duckdb.connect')
    def test_get_alerts_with_schema(self, mock_connect):
        """Test get_alerts with discovered schema."""
        mock_conn = Mock()
        mock_connect.return_value = mock_conn
        
        mock_result = pd.DataFrame({
            "ts": pd.date_range("2024-01-01", periods=3, freq="1h", tz=timezone.utc),
            "caller": ["caller1"] * 3,
            "token": ["token123"] * 3,
        })
        mock_conn.execute.return_value.fetchdf.return_value = mock_result
        
        reader = DuckDBReader()
        reader._schema = {
            "table_name": "alerts_table",
            "timestamp_column": "ts",
            "caller_column": "caller",
            "mint_column": "token",
        }
        reader.connect()
        
        filters = AlertFilters()
        df = reader.get_alerts(filters)
        
        # Verify query used schema columns
        call_args = mock_conn.execute.call_args
        query = call_args[0][0]
        assert "ts" in query or "caller" in query or "token" in query


class TestAlertFilters:
    """Tests for AlertFilters class."""

    def test_init_defaults(self):
        """Test initialization with default parameters."""
        filters = AlertFilters()
        
        assert filters.from_time is None
        assert filters.to_time is None
        assert filters.caller_name is None
        assert filters.mint is None

    def test_init_with_params(self):
        """Test initialization with all parameters."""
        from_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        to_time = datetime(2024, 1, 2, tzinfo=timezone.utc)
        
        filters = AlertFilters(
            from_time=from_time,
            to_time=to_time,
            caller_name="caller1",
            mint="token123",
        )
        
        assert filters.from_time == from_time
        assert filters.to_time == to_time
        assert filters.caller_name == "caller1"
        assert filters.mint == "token123"

