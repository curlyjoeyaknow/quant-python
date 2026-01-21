"""Comprehensive tests for ClickHouseReader with mocks."""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timezone
import pandas as pd

from adapters.clickhouse_reader import ClickHouseReader


class TestClickHouseReaderComprehensive:
    """Comprehensive tests for ClickHouseReader."""

    def test_init_defaults(self):
        """Test initialization with default parameters."""
        reader = ClickHouseReader()
        
        assert reader.host == "localhost"
        assert reader.port == 8123
        assert reader.database == "default"
        assert reader.username is None
        assert reader.password is None
        assert reader.secure is False
        assert reader._client is None

    def test_init_custom_params(self):
        """Test initialization with custom parameters."""
        reader = ClickHouseReader(
            host="remote.host",
            port=9000,
            database="test_db",
            username="user",
            password="pass",
            secure=True,
        )
        
        assert reader.host == "remote.host"
        assert reader.port == 9000
        assert reader.database == "test_db"
        assert reader.username == "user"
        assert reader.password == "pass"
        assert reader.secure is True

    @patch('adapters.clickhouse_reader.clickhouse_connect.get_client')
    def test_connect(self, mock_get_client):
        """Test connecting to ClickHouse."""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        reader = ClickHouseReader()
        reader.connect()
        
        assert reader._client == mock_client
        mock_get_client.assert_called_once_with(
            host="localhost",
            port=8123,
            database="default",
            username=None,
            password=None,
            secure=False,
        )

    @patch('adapters.clickhouse_reader.clickhouse_connect.get_client')
    def test_close(self, mock_get_client):
        """Test closing connection."""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        reader = ClickHouseReader()
        reader.connect()
        reader.close()
        
        mock_client.close.assert_called_once()
        assert reader._client is None

    def test_context_manager(self):
        """Test using reader as context manager."""
        with patch('adapters.clickhouse_reader.clickhouse_connect.get_client') as mock_get_client:
            mock_client = Mock()
            mock_get_client.return_value = mock_client
            
            with ClickHouseReader() as reader:
                assert reader._client == mock_client
            
            mock_client.close.assert_called_once()

    @patch('adapters.clickhouse_reader.clickhouse_connect.get_client')
    def test_get_candles_not_connected(self, mock_get_client):
        """Test get_candles raises error when not connected."""
        reader = ClickHouseReader()
        
        with pytest.raises(RuntimeError, match="Not connected"):
            reader.get_candles("token123", datetime.now(timezone.utc), datetime.now(timezone.utc))

    @patch('adapters.clickhouse_reader.clickhouse_connect.get_client')
    def test_get_candles_invalid_interval(self, mock_get_client):
        """Test get_candles with invalid interval."""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        reader = ClickHouseReader()
        reader.connect()
        
        with pytest.raises(ValueError, match="Invalid interval"):
            reader.get_candles(
                "token123",
                datetime.now(timezone.utc),
                datetime.now(timezone.utc),
                interval="invalid",
            )

    @patch('adapters.clickhouse_reader.clickhouse_connect.get_client')
    def test_get_candles_success(self, mock_get_client):
        """Test successful get_candles query."""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        # Mock query result
        mock_result = Mock()
        mock_result.result_df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
            "mint": ["token123"] * 10,
            "open": range(100, 110),
            "high": range(101, 111),
            "low": range(99, 109),
            "close": range(100, 110),
            "volume": [1000] * 10,
            "interval": ["5m"] * 10,
        })
        mock_client.query.return_value = mock_result
        
        reader = ClickHouseReader()
        reader.connect()
        
        df = reader.get_candles(
            "token123",
            datetime(2024, 1, 1, tzinfo=timezone.utc),
            datetime(2024, 1, 2, tzinfo=timezone.utc),
            interval="5m",
        )
        
        assert len(df) == 10
        assert "timestamp" in df.columns
        assert "mint" in df.columns
        assert "open" in df.columns

    @patch('adapters.clickhouse_reader.clickhouse_connect.get_client')
    def test_get_candles_with_schema(self, mock_get_client):
        """Test get_candles with discovered schema."""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        # Mock query result
        mock_result = Mock()
        mock_result.result_df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=5, freq="5min", tz=timezone.utc),
            "mint": ["token123"] * 5,
            "open": range(100, 105),
            "high": range(101, 106),
            "low": range(99, 104),
            "close": range(100, 105),
            "volume": [1000] * 5,
            "interval": ["5m"] * 5,
        })
        mock_client.query.return_value = mock_result
        
        reader = ClickHouseReader()
        reader._schema = {
            "table_name": "candles_5m",
            "timestamp_column": "ts",
            "mint_column": "token",
            "price_columns": {"open": "o", "high": "h", "low": "l", "close": "c"},
            "volume_column": "vol",
        }
        reader.connect()
        
        df = reader.get_candles(
            "token123",
            datetime(2024, 1, 1, tzinfo=timezone.utc),
            datetime(2024, 1, 2, tzinfo=timezone.utc),
            interval="5m",
        )
        
        # Verify query used schema columns
        call_args = mock_client.query.call_args
        query = call_args[0][0]
        assert "ts" in query or "token" in query

    @patch('adapters.clickhouse_reader.clickhouse_connect.get_client')
    def test_get_candle_range_single_token(self, mock_get_client):
        """Test get_candle_range with single token."""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        mock_result = Mock()
        mock_result.result_df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=5, freq="5min", tz=timezone.utc),
            "mint": ["token123"] * 5,
            "open": range(100, 105),
            "high": range(101, 106),
            "low": range(99, 104),
            "close": range(100, 105),
            "volume": [1000] * 5,
            "interval": ["5m"] * 5,
        })
        mock_client.query.return_value = mock_result
        
        reader = ClickHouseReader()
        reader.connect()
        
        results = reader.get_candle_range(
            ["token123"],
            datetime(2024, 1, 1, tzinfo=timezone.utc),
            datetime(2024, 1, 2, tzinfo=timezone.utc),
        )
        
        assert "token123" in results
        assert len(results["token123"]) == 5

    @patch('adapters.clickhouse_reader.clickhouse_connect.get_client')
    def test_get_candle_range_empty_tokens(self, mock_get_client):
        """Test get_candle_range with empty token list."""
        reader = ClickHouseReader()
        reader.connect()
        
        results = reader.get_candle_range(
            [],
            datetime(2024, 1, 1, tzinfo=timezone.utc),
            datetime(2024, 1, 2, tzinfo=timezone.utc),
        )
        
        assert results == {}

    @patch('adapters.clickhouse_reader.clickhouse_connect.get_client')
    def test_check_data_coverage(self, mock_get_client):
        """Test check_data_coverage."""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        # Mock successful query
        mock_result = Mock()
        mock_result.result_df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=100, freq="5min", tz=timezone.utc),
            "mint": ["token123"] * 100,
            "open": range(100, 200),
            "high": range(101, 201),
            "low": range(99, 199),
            "close": range(100, 200),
            "volume": [1000] * 100,
            "interval": ["5m"] * 100,
        })
        mock_client.query.return_value = mock_result
        
        reader = ClickHouseReader()
        reader.connect()
        
        report = reader.check_data_coverage(
            ["token123"],
            datetime(2024, 1, 1, tzinfo=timezone.utc),
            datetime(2024, 1, 2, tzinfo=timezone.utc),
            interval="5m",
        )
        
        assert report.tokens == ["token123"]
        assert report.coverage_percentage > 0

    @patch('adapters.clickhouse_reader.clickhouse_connect.get_client')
    def test_check_data_coverage_no_data(self, mock_get_client):
        """Test check_data_coverage with no data."""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        # Mock empty result
        mock_result = Mock()
        mock_result.result_df = pd.DataFrame()
        mock_client.query.return_value = mock_result
        
        reader = ClickHouseReader()
        reader.connect()
        
        report = reader.check_data_coverage(
            ["token123"],
            datetime(2024, 1, 1, tzinfo=timezone.utc),
            datetime(2024, 1, 2, tzinfo=timezone.utc),
        )
        
        assert report.coverage_percentage == 0.0
        # With no data, gaps may be empty or contain gap information
        assert isinstance(report.gaps, list)

