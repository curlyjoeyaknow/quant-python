"""Edge case tests for materializer."""

import pytest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

import pandas as pd

from adapters.clickhouse_reader import ClickHouseReader
from adapters.duckdb_reader import DuckDBReader, AlertFilters
from contracts.schemas import RunSpec, RunMeta, Universe, TimeRange, DataConfig
from materializer.materializer import Materializer


class TestMaterializerEdgeCases:
    """Tests for edge cases in materializer."""

    def test_materialize_empty_alerts(self, tmp_path):
        """Test materializing empty alerts list."""
        materializer = Materializer(tmp_path)

        mock_reader = Mock(spec=DuckDBReader)
        mock_reader.get_alerts.return_value = pd.DataFrame()  # Empty DataFrame

        filters = AlertFilters()
        result = materializer.materialize_alerts(mock_reader, filters)

        assert "file_path" in result
        assert "fingerprint" in result
        assert result["row_count"] == 0

    def test_materialize_empty_ohlcv(self, tmp_path):
        """Test materializing empty OHLCV data."""
        materializer = Materializer(tmp_path)

        mock_reader = Mock(spec=ClickHouseReader)
        # Mock get_candle_range to return dict with empty DataFrame (materializer uses this)
        mock_reader.get_candle_range.return_value = {"token1": pd.DataFrame()}
        mock_reader.get_candles.return_value = pd.DataFrame()  # Empty DataFrame

        time_range = TimeRange(
            start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_ts=datetime(2024, 1, 31, tzinfo=timezone.utc),
        )

        result = materializer.materialize_ohlcv(
            mock_reader, tokens=["token1"], time_range=time_range
        )

        assert "file_path" in result
        assert "fingerprint" in result
        assert result["row_count"] == 0

    def test_materialize_no_tokens(self, tmp_path):
        """Test materializing OHLCV with no tokens."""
        materializer = Materializer(tmp_path)

        mock_reader = Mock(spec=ClickHouseReader)
        # get_candles won't be called for empty tokens list
        mock_reader.get_candles.return_value = pd.DataFrame()

        from datetime import timezone
        time_range = TimeRange(
            start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_ts=datetime(2024, 1, 31, tzinfo=timezone.utc),
        )

        result = materializer.materialize_ohlcv(
            mock_reader, tokens=[], time_range=time_range
        )

        assert "file_path" in result
        assert result["row_count"] == 0

    def test_materialize_run_inputs_empty_universe(self, tmp_path):
        """Test materializing run inputs with empty universe."""
        materializer = Materializer(tmp_path)

        runspec = RunSpec(
            run_meta=RunMeta(engine_version="0.1.0"),
            universe=Universe(mints=[]),  # Empty mints
            time_range=TimeRange(
                start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
                end_ts=datetime(2024, 1, 31, tzinfo=timezone.utc),
            ),
            data=DataConfig(),
        )

        mock_ch_reader = Mock(spec=ClickHouseReader)
        mock_db_reader = Mock(spec=DuckDBReader)
        mock_db_reader.get_alerts.return_value = pd.DataFrame()  # Empty DataFrame

        result = materializer.materialize_run_inputs(
            runspec, mock_ch_reader, mock_db_reader
        )

        assert "artifacts" in result
        assert "output_dir" in result

    def test_materialize_custom_output_path(self, tmp_path):
        """Test materializing with custom output path."""
        materializer = Materializer(tmp_path)

        custom_path = tmp_path / "custom" / "alerts.parquet"
        custom_path.parent.mkdir(parents=True)

        mock_reader = Mock(spec=DuckDBReader)
        mock_reader.get_alerts.return_value = pd.DataFrame({
            "id": ["alert1"],
            "caller_name": ["caller1"],
            "mint": ["token1"],
            "alert_timestamp": [datetime(2024, 1, 1)],
            "side": ["buy"],
            "raw_payload": [{}],
        })

        filters = AlertFilters()
        result = materializer.materialize_alerts(mock_reader, filters, output_file=custom_path)

        assert result["file_path"] == str(custom_path)
        assert custom_path.exists()

    def test_materialize_invalid_schema_handling(self, tmp_path):
        """Test materializer handles schema validation errors gracefully."""
        materializer = Materializer(tmp_path)

        mock_reader = Mock(spec=DuckDBReader)
        # DataFrame with wrong column types
        mock_reader.get_alerts.return_value = pd.DataFrame({
            "id": [123],  # Wrong type (should be string)
            "caller_name": ["caller1"],
            "mint": ["token1"],
            "alert_timestamp": [datetime(2024, 1, 1)],
            "side": ["buy"],
            "raw_payload": [{}],
        })

        filters = AlertFilters()

        # Should handle schema conversion or raise clear error
        try:
            result = materializer.materialize_alerts(mock_reader, filters)
            # If it succeeds, verify result
            assert "file_path" in result
        except Exception as e:
            # If it fails, error should be clear (check for schema/validation/cast errors)
            error_str = str(e).lower()
            assert any(keyword in error_str for keyword in ["schema", "validation", "cast", "type"]), \
                f"Error should mention schema/validation/cast, got: {e}"

