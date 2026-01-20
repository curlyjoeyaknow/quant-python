"""Tests for Materializer."""

import tempfile
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

import pandas as pd
import pytest

from adapters.clickhouse_reader import ClickHouseReader
from adapters.duckdb_reader import DuckDBReader, AlertFilters
from contracts.schemas import DataConfig, PluginConfig, RunMeta, RunSpec, TimeRange, Universe
from materializer.materializer import Materializer


class TestMaterializer:
    """Tests for Materializer."""

    def test_initialization(self):
        """Test Materializer initialization."""
        with tempfile.TemporaryDirectory() as tmpdir:
            materializer = Materializer(Path(tmpdir))
            assert materializer.output_dir == Path(tmpdir)
            assert materializer.output_dir.exists()

    @patch("adapters.duckdb_reader.duckdb.connect")
    def test_materialize_alerts(self, mock_connect):
        """Test materialize_alerts method."""
        # Mock DuckDB connection
        mock_conn = Mock()
        test_df = pd.DataFrame(
            {
                "id": ["alert1", "alert2"],
                "caller_name": ["caller1", "caller2"],
                "mint": ["token1", "token2"],
                "alert_timestamp": [
                    datetime.now(timezone.utc),
                    datetime.now(timezone.utc),
                ],
                "side": ["buy", "sell"],
                "raw_payload": [{}, {}],
            }
        )
        mock_result = Mock()
        mock_result.fetchdf.return_value = test_df
        mock_conn.execute = Mock(return_value=mock_result)
        mock_connect.return_value = mock_conn

        with tempfile.TemporaryDirectory() as tmpdir:
            materializer = Materializer(Path(tmpdir))
            duckdb_reader = DuckDBReader()
            duckdb_reader.connect()

            filters = AlertFilters()
            result = materializer.materialize_alerts(duckdb_reader, filters)

            assert "file_path" in result
            assert "fingerprint" in result
            assert "row_count" in result
            assert result["row_count"] == 2

            # Verify file exists
            output_file = Path(result["file_path"])
            assert output_file.exists()

    @patch("clickhouse_connect.get_client")
    def test_materialize_ohlcv(self, mock_get_client):
        """Test materialize_ohlcv method."""
        # Mock ClickHouse client
        mock_client = Mock()
        test_df = pd.DataFrame(
            {
                "timestamp": [datetime.now(timezone.utc)],
                "mint": ["token1"],
                "open": [100.0],
                "high": [105.0],
                "low": [95.0],
                "close": [102.0],
                "volume": [1000.0],
                "interval": ["5m"],
            }
        )
        mock_result = Mock()
        mock_result.result_df = test_df
        mock_client.query.return_value = mock_result
        mock_get_client.return_value = mock_client

        with tempfile.TemporaryDirectory() as tmpdir:
            materializer = Materializer(Path(tmpdir))
            clickhouse_reader = ClickHouseReader()
            clickhouse_reader.connect()

            time_range = TimeRange(
                start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
                end_ts=datetime(2024, 1, 31, tzinfo=timezone.utc),
            )

            result = materializer.materialize_ohlcv(
                clickhouse_reader=clickhouse_reader,
                tokens=["token1"],
                time_range=time_range,
            )

            assert "file_path" in result
            assert "fingerprint" in result
            assert "row_count" in result

            # Verify file exists
            output_file = Path(result["file_path"])
            assert output_file.exists()

    @patch("clickhouse_connect.get_client")
    @patch("duckdb.connect")
    def test_materialize_run_inputs(self, mock_duckdb_connect, mock_ch_connect):
        """Test materialize_run_inputs method."""
        # Mock DuckDB
        mock_db_conn = Mock()
        alert_df = pd.DataFrame(
            {
                "id": ["alert1"],
                "caller_name": ["caller1"],
                "mint": ["token1"],
                "alert_timestamp": [datetime.now(timezone.utc)],
                "side": ["buy"],
                "raw_payload": [{}],
            }
        )
        mock_db_result = Mock()
        mock_db_result.fetchdf.return_value = alert_df
        mock_db_conn.execute = Mock(return_value=mock_db_result)
        mock_duckdb_connect.return_value = mock_db_conn

        # Mock ClickHouse
        mock_ch_client = Mock()
        candle_df = pd.DataFrame(
            {
                "timestamp": [datetime.now(timezone.utc)],
                "mint": ["token1"],
                "open": [100.0],
                "high": [105.0],
                "low": [95.0],
                "close": [102.0],
                "volume": [1000.0],
                "interval": ["5m"],
            }
        )
        mock_ch_result = Mock()
        mock_ch_result.result_df = candle_df
        mock_ch_client.query.return_value = mock_ch_result
        mock_ch_connect.return_value = mock_ch_client

        with tempfile.TemporaryDirectory() as tmpdir:
            materializer = Materializer(Path(tmpdir))

            runspec = RunSpec(
                run_meta=RunMeta(engine_version="0.1.0"),
                universe=Universe(mints=["token1"]),
                time_range=TimeRange(
                    start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
                    end_ts=datetime(2024, 1, 31, tzinfo=timezone.utc),
                ),
                data=DataConfig(),
            )

            clickhouse_reader = ClickHouseReader()
            clickhouse_reader.connect()
            duckdb_reader = DuckDBReader()
            duckdb_reader.connect()

            result = materializer.materialize_run_inputs(
                runspec=runspec,
                clickhouse_reader=clickhouse_reader,
                duckdb_reader=duckdb_reader,
            )

            assert "artifacts" in result
            assert "artifacts_file" in result
            assert "output_dir" in result

            # Verify artifacts.json exists
            artifacts_file = Path(result["artifacts_file"])
            assert artifacts_file.exists()

