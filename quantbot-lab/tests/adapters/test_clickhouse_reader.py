"""Tests for ClickHouseReader."""

import pytest
from datetime import datetime, timezone
from unittest.mock import Mock, patch, MagicMock

from adapters.clickhouse_reader import ClickHouseReader
from contracts.schemas import CoverageReport


class TestClickHouseReader:
    """Tests for ClickHouseReader."""

    def test_initialization(self):
        """Test ClickHouseReader initialization."""
        reader = ClickHouseReader(host="localhost", port=8123)
        assert reader.host == "localhost"
        assert reader.port == 8123
        assert reader._client is None

    def test_context_manager(self):
        """Test ClickHouseReader as context manager."""
        with patch("adapters.clickhouse_reader.clickhouse_connect.get_client") as mock_get_client:
            mock_client = Mock()
            mock_get_client.return_value = mock_client

            with ClickHouseReader() as reader:
                assert reader._client is not None
                mock_get_client.assert_called_once()

            # Connection should be closed
            mock_client.close.assert_called_once()

    @patch("adapters.clickhouse_reader.clickhouse_connect.get_client")
    def test_get_candles(self, mock_get_client):
        """Test get_candles method."""
        # Mock ClickHouse client
        mock_client = Mock()
        mock_result = Mock()
        mock_result.result_df = Mock()
        mock_client.query.return_value = mock_result
        mock_get_client.return_value = mock_client

        # Mock DataFrame
        import pandas as pd
        test_df = pd.DataFrame(
            {
                "timestamp": [datetime.now(timezone.utc)],
                "mint": ["token1"],
                "open": [100.0],
                "high": [105.0],
                "low": [95.0],
                "close": [102.0],
                "volume": [1000.0],
            }
        )
        mock_result.result_df = test_df

        reader = ClickHouseReader()
        reader.connect()

        from_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        to_time = datetime(2024, 1, 31, tzinfo=timezone.utc)

        result = reader.get_candles("token1", from_time, to_time, interval="5m")

        assert isinstance(result, pd.DataFrame)
        mock_client.query.assert_called_once()

    def test_get_candles_not_connected(self):
        """Test get_candles raises error when not connected."""
        reader = ClickHouseReader()
        from_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        to_time = datetime(2024, 1, 31, tzinfo=timezone.utc)

        with pytest.raises(RuntimeError, match="Not connected"):
            reader.get_candles("token1", from_time, to_time)

    @patch("adapters.clickhouse_reader.clickhouse_connect.get_client")
    def test_get_candle_range(self, mock_get_client):
        """Test get_candle_range method."""
        mock_client = Mock()
        mock_result = Mock()
        import pandas as pd
        test_df = pd.DataFrame(
            {
                "timestamp": [datetime.now(timezone.utc)],
                "mint": ["token1"],
                "open": [100.0],
                "high": [105.0],
                "low": [95.0],
                "close": [102.0],
                "volume": [1000.0],
            }
        )
        mock_result.result_df = test_df
        mock_client.query.return_value = mock_result
        mock_get_client.return_value = mock_client

        reader = ClickHouseReader()
        reader.connect()

        from_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        to_time = datetime(2024, 1, 31, tzinfo=timezone.utc)

        results = reader.get_candle_range(["token1", "token2"], from_time, to_time)

        assert isinstance(results, dict)
        assert "token1" in results
        assert "token2" in results

    @patch("adapters.clickhouse_reader.clickhouse_connect.get_client")
    def test_check_data_coverage(self, mock_get_client):
        """Test check_data_coverage method."""
        mock_client = Mock()
        mock_result = Mock()
        import pandas as pd
        # Create test data with some coverage
        test_df = pd.DataFrame(
            {
                "timestamp": pd.date_range(
                    start=datetime(2024, 1, 1, tzinfo=timezone.utc),
                    end=datetime(2024, 1, 2, tzinfo=timezone.utc),
                    freq="5min",
                )[:100],  # 100 candles
                "mint": ["token1"] * 100,
                "open": [100.0] * 100,
                "high": [105.0] * 100,
                "low": [95.0] * 100,
                "close": [102.0] * 100,
                "volume": [1000.0] * 100,
            }
        )
        mock_result.result_df = test_df
        mock_client.query.return_value = mock_result
        mock_get_client.return_value = mock_client

        reader = ClickHouseReader()
        reader.connect()

        from_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        to_time = datetime(2024, 1, 2, tzinfo=timezone.utc)

        report = reader.check_data_coverage(["token1"], from_time, to_time)

        assert isinstance(report, CoverageReport)
        assert report.tokens == ["token1"]
        assert 0 <= report.coverage_percentage <= 100

