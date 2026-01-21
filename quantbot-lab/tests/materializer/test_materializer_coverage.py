"""Additional tests for Materializer to increase coverage."""

import tempfile
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest

from adapters.clickhouse_reader import ClickHouseReader
from adapters.duckdb_reader import DuckDBReader, AlertFilters
from contracts.schemas import RunSpec, RunMeta, Universe, TimeRange, DataConfig
from materializer.materializer import Materializer


class TestMaterializerCoverage:
    """Additional tests for Materializer to increase coverage."""

    def test_materialize_ohlcv_coverage_threshold_violation(self, tmp_path):
        """Test materializing OHLCV with coverage threshold violation."""
        materializer = Materializer(tmp_path, enforce_threshold=True, coverage_threshold=0.99)
        
        mock_reader = Mock(spec=ClickHouseReader)
        time_range = TimeRange(
            start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_ts=datetime(2024, 1, 31, tzinfo=timezone.utc),
        )
        
        # Create sparse data (low coverage)
        sparse_data = pd.DataFrame({
            "timestamp": [datetime(2024, 1, 1, tzinfo=timezone.utc), datetime(2024, 1, 31, tzinfo=timezone.utc)],
            "mint": ["token1", "token1"],
            "open": [100.0, 102.0],
            "high": [105.0, 107.0],
            "low": [95.0, 97.0],
            "close": [102.0, 104.0],
            "volume": [1000.0, 1100.0],
            "interval": ["5m", "5m"],
        })
        
        mock_reader.get_candle_range.return_value = {"token1": sparse_data}
        
        with pytest.raises(ValueError, match="Coverage threshold violation"):
            materializer.materialize_ohlcv(
                mock_reader, tokens=["token1"], time_range=time_range, interval="5m"
            )

    def test_materialize_ohlcv_coverage_threshold_warning_only(self, tmp_path):
        """Test materializing OHLCV with coverage threshold warning only."""
        materializer = Materializer(tmp_path, enforce_threshold=False, coverage_threshold=0.99)
        
        mock_reader = Mock(spec=ClickHouseReader)
        time_range = TimeRange(
            start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_ts=datetime(2024, 1, 31, tzinfo=timezone.utc),
        )
        
        sparse_data = pd.DataFrame({
            "timestamp": [datetime(2024, 1, 1, tzinfo=timezone.utc), datetime(2024, 1, 31, tzinfo=timezone.utc)],
            "mint": ["token1", "token1"],
            "open": [100.0, 102.0],
            "high": [105.0, 107.0],
            "low": [95.0, 97.0],
            "close": [102.0, 104.0],
            "volume": [1000.0, 1100.0],
            "interval": ["5m", "5m"],
        })
        
        mock_reader.get_candle_range.return_value = {"token1": sparse_data}
        
        # Should not raise, just warn
        result = materializer.materialize_ohlcv(
            mock_reader, tokens=["token1"], time_range=time_range, interval="5m"
        )
        assert result is not None

    def test_materialize_ohlcv_multiple_tokens_coverage(self, tmp_path):
        """Test materializing OHLCV with multiple tokens and coverage checking."""
        materializer = Materializer(tmp_path, enforce_threshold=False)  # Don't enforce threshold
        
        mock_reader = Mock(spec=ClickHouseReader)
        time_range = TimeRange(
            start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_ts=datetime(2024, 1, 2, tzinfo=timezone.utc),  # Shorter range
        )
        
        # Create dense data for multiple tokens (good coverage)
        timestamps = pd.date_range("2024-01-01", periods=288, freq="5min", tz=timezone.utc)  # 1 day of 5min candles
        data1 = pd.DataFrame({
            "timestamp": timestamps,
            "mint": ["token1"] * 288,
            "open": range(100, 388),
            "high": range(105, 393),
            "low": range(95, 383),
            "close": range(102, 390),
            "volume": [1000.0] * 288,
            "interval": ["5m"] * 288,
        })
        
        data2 = pd.DataFrame({
            "timestamp": timestamps,
            "mint": ["token2"] * 288,
            "open": range(200, 488),
            "high": range(205, 493),
            "low": range(195, 483),
            "close": range(202, 490),
            "volume": [2000.0] * 288,
            "interval": ["5m"] * 288,
        })
        
        mock_reader.get_candle_range.return_value = {"token1": data1, "token2": data2}
        
        result = materializer.materialize_ohlcv(
            mock_reader, tokens=["token1", "token2"], time_range=time_range, interval="5m"
        )
        
        assert result["tokens"] == ["token1", "token2"]

    def test_materialize_run_inputs_extract_tokens_from_alerts(self, tmp_path):
        """Test materializing run inputs when tokens extracted from alerts."""
        materializer = Materializer(tmp_path)
        
        runspec = RunSpec(
            run_meta=RunMeta(engine_version="0.1.0"),
            universe=Universe(mints=[]),  # Empty mints - should extract from alerts
            time_range=TimeRange(
                start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
                end_ts=datetime(2024, 1, 2, tzinfo=timezone.utc),  # Shorter range
            ),
            data=DataConfig(),
        )
        
        mock_ch_reader = Mock(spec=ClickHouseReader)
        # Create dense data
        timestamps = pd.date_range("2024-01-01", periods=288, freq="5min", tz=timezone.utc)
        mock_ch_reader.get_candle_range.return_value = {
            "token1": pd.DataFrame({
                "timestamp": timestamps,
                "mint": ["token1"] * 288,
                "open": range(100, 388),
                "high": range(105, 393),
                "low": range(95, 383),
                "close": range(102, 390),
                "volume": [1000.0] * 288,
                "interval": ["5m"] * 288,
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
            runspec, mock_ch_reader, mock_db_reader
        )
        
        assert result is not None
        assert "artifacts" in result
        assert "alerts" in result["artifacts"]["inputs"]
        assert "ohlcv" in result["artifacts"]["inputs"]

