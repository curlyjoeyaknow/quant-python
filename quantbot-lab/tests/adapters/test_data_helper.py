"""Tests for data_helper module."""

import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from adapters.data_helper import DataAccessHelper
from adapters.duckdb_reader import AlertFilters


class TestDataAccessHelper:
    """Tests for DataAccessHelper class."""

    def test_init(self):
        """Test DataAccessHelper initialization."""
        helper = DataAccessHelper()
        assert helper._ch_reader is None
        assert helper._duckdb_reader is None
        assert not helper._connected

    @patch("adapters.data_helper.ClickHouseReader")
    def test_connect_clickhouse(self, mock_ch_reader):
        """Test connecting to ClickHouse when configured."""
        mock_instance = MagicMock()
        mock_ch_reader.return_value = mock_instance

        helper = DataAccessHelper()
        os.environ["CLICKHOUSE_HOST"] = "localhost"
        os.environ["CLICKHOUSE_PORT"] = "8123"

        try:
            helper.connect()
            assert helper._connected
            mock_ch_reader.assert_called_once()
        finally:
            # Cleanup
            if "CLICKHOUSE_HOST" in os.environ:
                del os.environ["CLICKHOUSE_HOST"]
            if "CLICKHOUSE_PORT" in os.environ:
                del os.environ["CLICKHOUSE_PORT"]

    @patch("adapters.data_helper.DuckDBReader")
    def test_connect_duckdb(self, mock_duckdb_reader):
        """Test connecting to DuckDB."""
        mock_instance = MagicMock()
        mock_duckdb_reader.return_value = mock_instance

        helper = DataAccessHelper()
        with tempfile.NamedTemporaryFile(suffix=".duckdb", delete=False) as tmp:
            db_path = tmp.name

        try:
            os.environ["QUANTBOT_DUCKDB_PATH"] = db_path
            helper.connect()
            assert helper._connected
        finally:
            # Cleanup
            if "QUANTBOT_DUCKDB_PATH" in os.environ:
                del os.environ["QUANTBOT_DUCKDB_PATH"]
            if os.path.exists(db_path):
                os.unlink(db_path)

    def test_disconnect(self):
        """Test disconnecting from databases."""
        helper = DataAccessHelper()
        helper._connected = True
        mock_ch_reader = MagicMock()
        mock_duckdb_reader = MagicMock()
        helper._ch_reader = mock_ch_reader
        helper._duckdb_reader = mock_duckdb_reader

        helper.close()

        assert not helper._connected
        mock_ch_reader.close.assert_called_once()
        mock_duckdb_reader.close.assert_called_once()

    def test_get_alerts_not_connected(self):
        """Test get_alerts returns empty DataFrame when not connected."""
        helper = DataAccessHelper()

        alerts = helper.get_alerts()
        assert len(alerts) == 0
        assert "caller_name" in alerts.columns

    @patch("adapters.data_helper.DuckDBReader")
    @patch("adapters.data_helper.get_duckdb_schema")
    def test_get_alerts(self, mock_get_schema, mock_duckdb_reader):
        """Test getting alerts."""
        mock_instance = MagicMock()
        mock_connection = MagicMock()
        mock_instance._connection = mock_connection
        mock_connection.execute.return_value.fetchdf.return_value = pd.DataFrame({
            "id": ["1"],
            "caller_name": ["test"],
            "mint": ["token1"],
            "alert_timestamp": [datetime.now(timezone.utc)],
            "side": ["buy"],
        })
        # Mock schema discovery
        mock_get_schema.return_value = {
            "table_name": "alerts",
            "timestamp_column": "alert_timestamp",
            "caller_column": "caller_name",
            "mint_column": "mint",
            "side_column": "side",
        }
        mock_duckdb_reader.return_value = mock_instance

        helper = DataAccessHelper()
        with tempfile.NamedTemporaryFile(suffix=".duckdb", delete=False) as tmp:
            db_path = tmp.name

        try:
            os.environ["QUANTBOT_DUCKDB_PATH"] = db_path
            helper.connect()

            alerts = helper.get_alerts(caller_names=["test"])

            assert len(alerts) == 1
            assert "caller_name" in alerts.columns
        finally:
            # Cleanup
            if "QUANTBOT_DUCKDB_PATH" in os.environ:
                del os.environ["QUANTBOT_DUCKDB_PATH"]
            if os.path.exists(db_path):
                os.unlink(db_path)

    def test_get_candles_not_connected(self):
        """Test get_candles raises error when not connected."""
        helper = DataAccessHelper()

        with pytest.raises(RuntimeError, match="ClickHouse not configured"):
            helper.get_candles(["token1"], datetime.now(), datetime.now())

    @patch("adapters.data_helper.ClickHouseReader")
    @patch("adapters.data_helper.get_clickhouse_schema")
    def test_get_candles(self, mock_get_schema, mock_ch_reader):
        """Test getting candles."""
        mock_instance = MagicMock()
        # get_candle_range returns a dict mapping token to DataFrame
        mock_instance.get_candle_range.return_value = {
            "token1": pd.DataFrame({
                "timestamp": [datetime.now(timezone.utc)],
                "open": [100.0],
                "high": [101.0],
                "low": [99.0],
                "close": [100.5],
                "volume": [1000.0],
                "interval": ["5m"],
                "mint": ["token1"],
            })
        }
        # Mock schema discovery
        mock_get_schema.return_value = {
            "table_name": "candles",
            "timestamp_column": "timestamp",
            "mint_column": "mint",
            "price_columns": {"open": "open", "high": "high", "low": "low", "close": "close"},
            "volume_column": "volume",
        }
        mock_ch_reader.return_value = mock_instance

        helper = DataAccessHelper()
        os.environ["CLICKHOUSE_HOST"] = "localhost"

        try:
            helper.connect()

            candles = helper.get_candles(
                ["token1"], datetime.now(timezone.utc), datetime.now(timezone.utc)
            )

            assert len(candles) == 1
            assert "close" in candles.columns
        finally:
            # Cleanup
            if "CLICKHOUSE_HOST" in os.environ:
                del os.environ["CLICKHOUSE_HOST"]

    def test_discover_schemas_not_connected(self):
        """Test discover_schemas when not connected."""
        helper = DataAccessHelper()

        ch_schema, duckdb_schema = helper.discover_schemas()

        assert ch_schema is None
        assert duckdb_schema is None

