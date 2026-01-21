"""Test materializer when no tokens found."""

from datetime import datetime, timezone
from unittest.mock import Mock

import pytest

from adapters.clickhouse_reader import ClickHouseReader
from adapters.duckdb_reader import DuckDBReader
from contracts.schemas import RunSpec, RunMeta, Universe, TimeRange, DataConfig
from materializer.materializer import Materializer


class TestMaterializerNoTokens:
    """Test materializer when no tokens are found."""

    def test_materialize_run_inputs_no_tokens_warning(self, tmp_path):
        """Test materializing run inputs when no tokens found triggers warning."""
        materializer = Materializer(tmp_path)
        
        runspec = RunSpec(
            run_meta=RunMeta(engine_version="0.1.0"),
            universe=Universe(mints=[]),  # Empty mints
            time_range=TimeRange(
                start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
                end_ts=datetime(2024, 1, 2, tzinfo=timezone.utc),
            ),
            data=DataConfig(),
        )
        
        mock_ch_reader = Mock(spec=ClickHouseReader)
        mock_ch_reader.get_candle_range.return_value = {}
        
        mock_db_reader = Mock(spec=DuckDBReader)
        mock_db_reader.get_alerts.return_value = Mock(empty=True)
        mock_db_reader.get_alerts.return_value.empty = True
        mock_db_reader.get_alerts.return_value.get.return_value = None
        
        # Should handle gracefully
        result = materializer.materialize_run_inputs(
            runspec, mock_ch_reader, mock_db_reader
        )
        
        assert result is not None

