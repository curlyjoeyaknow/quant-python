"""Comprehensive tests for materializer to increase coverage."""

import tempfile
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

import pandas as pd
import pytest

from adapters.clickhouse_reader import ClickHouseReader
from adapters.duckdb_reader import DuckDBReader, AlertFilters
from contracts.schemas import RunSpec, RunMeta, Universe, TimeRange, DataConfig
from materializer.materializer import Materializer
from materializer.fingerprints import calculate_parquet_fingerprint


class TestMaterializerComprehensive:
    """Comprehensive tests for Materializer to increase coverage."""

    def test_materialize_alerts_with_existing_file_and_fingerprint(self, tmp_path):
        """Test materializing alerts when file exists with matching fingerprint."""
        materializer = Materializer(tmp_path)
        
        # Create existing file
        existing_file = tmp_path / "alerts.parquet"
        data = pd.DataFrame({
            "id": ["alert1"],
            "caller_name": ["caller1"],
            "mint": ["token1"],
            "alert_timestamp": [datetime(2024, 1, 1, tzinfo=timezone.utc)],
            "side": ["buy"],
            "raw_payload": [{}],
        })
        import pyarrow as pa
        import pyarrow.parquet as pq
        # Convert raw_payload to list of tuples for map type
        data["raw_payload"] = data["raw_payload"].apply(lambda x: list(x.items()) if isinstance(x, dict) else [])
        table = pa.Table.from_pandas(data)
        pq.write_table(table, existing_file)
        
        fingerprint = calculate_parquet_fingerprint(existing_file)
        
        mock_reader = Mock(spec=DuckDBReader)
        filters = AlertFilters()
        
        result = materializer.materialize_alerts(
            mock_reader, filters, output_file=existing_file, validate_fingerprint=fingerprint
        )
        
        assert result["file_path"] == str(existing_file)
        assert result["fingerprint"] == fingerprint

    def test_materialize_alerts_fingerprint_mismatch(self, tmp_path):
        """Test materializing alerts when fingerprint doesn't match."""
        materializer = Materializer(tmp_path)
        
        existing_file = tmp_path / "alerts.parquet"
        data = pd.DataFrame({
            "id": ["alert1"],
            "caller_name": ["caller1"],
            "mint": ["token1"],
            "alert_timestamp": [datetime(2024, 1, 1, tzinfo=timezone.utc)],
            "side": ["buy"],
            "raw_payload": [{}],
        })
        import pyarrow as pa
        import pyarrow.parquet as pq
        # Convert raw_payload to list of tuples for map type
        data["raw_payload"] = data["raw_payload"].apply(lambda x: list(x.items()) if isinstance(x, dict) else [])
        table = pa.Table.from_pandas(data)
        pq.write_table(table, existing_file)
        
        wrong_fingerprint = "a" * 64  # Valid SHA256 hex length
        
        mock_reader = Mock(spec=DuckDBReader)
        filters = AlertFilters()
        
        with pytest.raises(ValueError, match="Fingerprint mismatch"):
            materializer.materialize_alerts(
                mock_reader, filters, output_file=existing_file, validate_fingerprint=wrong_fingerprint
            )

    def test_materialize_ohlcv_with_existing_file_and_fingerprint(self, tmp_path):
        """Test materializing OHLCV when file exists with matching fingerprint."""
        materializer = Materializer(tmp_path)
        
        existing_file = tmp_path / "ohlcv.parquet"
        data = pd.DataFrame({
            "timestamp": [datetime(2024, 1, 1, tzinfo=timezone.utc)],
            "mint": ["token1"],
            "open": [100.0],
            "high": [105.0],
            "low": [95.0],
            "close": [102.0],
            "volume": [1000.0],
            "interval": ["5m"],
        })
        import pyarrow as pa
        import pyarrow.parquet as pq
        table = pa.Table.from_pandas(data)
        pq.write_table(table, existing_file)
        
        fingerprint = calculate_parquet_fingerprint(existing_file)
        
        mock_reader = Mock(spec=ClickHouseReader)
        time_range = TimeRange(
            start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_ts=datetime(2024, 1, 31, tzinfo=timezone.utc),
        )
        
        result = materializer.materialize_ohlcv(
            mock_reader, tokens=["token1"], time_range=time_range,
            output_file=existing_file, validate_fingerprint=fingerprint
        )
        
        assert result["file_path"] == str(existing_file)
        assert result["fingerprint"] == fingerprint

    def test_materialize_ohlcv_fingerprint_mismatch(self, tmp_path):
        """Test materializing OHLCV when fingerprint doesn't match."""
        materializer = Materializer(tmp_path)
        
        existing_file = tmp_path / "ohlcv.parquet"
        data = pd.DataFrame({
            "timestamp": [datetime(2024, 1, 1, tzinfo=timezone.utc)],
            "mint": ["token1"],
            "open": [100.0],
            "high": [105.0],
            "low": [95.0],
            "close": [102.0],
            "volume": [1000.0],
            "interval": ["5m"],
        })
        import pyarrow as pa
        import pyarrow.parquet as pq
        table = pa.Table.from_pandas(data)
        pq.write_table(table, existing_file)
        
        wrong_fingerprint = "wrong" * 16
        
        mock_reader = Mock(spec=ClickHouseReader)
        time_range = TimeRange(
            start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_ts=datetime(2024, 1, 31, tzinfo=timezone.utc),
        )
        
        with pytest.raises(ValueError, match="Fingerprint mismatch"):
            materializer.materialize_ohlcv(
                mock_reader, tokens=["token1"], time_range=time_range,
                output_file=existing_file, validate_fingerprint=wrong_fingerprint
            )

    def test_materialize_run_inputs_custom_output_dir(self, tmp_path):
        """Test materializing run inputs with custom output directory."""
        materializer = Materializer(tmp_path)
        
        custom_output = tmp_path / "custom_run"
        
        runspec = RunSpec(
            run_meta=RunMeta(engine_version="0.1.0"),
            universe=Universe(mints=["token1"]),
            time_range=TimeRange(
                start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
                end_ts=datetime(2024, 1, 31, tzinfo=timezone.utc),
            ),
            data=DataConfig(),
        )
        
        mock_ch_reader = Mock(spec=ClickHouseReader)
        mock_ch_reader.get_candle_range.return_value = {
            "token1": pd.DataFrame({
                "timestamp": [datetime(2024, 1, 1, tzinfo=timezone.utc)],
                "mint": ["token1"],
                "open": [100.0],
                "high": [105.0],
                "low": [95.0],
                "close": [102.0],
                "volume": [1000.0],
                "interval": ["5m"],
            })
        }
        
        mock_db_reader = Mock(spec=DuckDBReader)
        mock_db_reader.get_alerts.return_value = pd.DataFrame({
            "id": ["alert1"],
            "caller_name": ["caller1"],
            "mint": ["token1"],
            "alert_timestamp": [datetime(2024, 1, 1, tzinfo=timezone.utc)],
            "side": ["buy"],
            "raw_payload": [{}],
        })
        
        result = materializer.materialize_run_inputs(
            runspec, mock_ch_reader, mock_db_reader, output_dir=custom_output
        )
        
        assert result["output_dir"] == str(custom_output)
        assert custom_output.exists()

