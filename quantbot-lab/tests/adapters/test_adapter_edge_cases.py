"""Edge case tests for adapters."""

import pytest
from datetime import datetime, timezone
from unittest.mock import Mock, patch

from adapters.clickhouse_reader import ClickHouseReader
from adapters.duckdb_reader import DuckDBReader, AlertFilters


class TestAdapterEdgeCases:
    """Tests for edge cases in adapters."""

    @patch("adapters.clickhouse_reader.clickhouse_connect.get_client")
    def test_clickhouse_empty_result(self, mock_get_client):
        """Test ClickHouseReader handles empty results."""
        mock_client = Mock()
        import pandas as pd
        mock_result = Mock()
        mock_result.result_df = pd.DataFrame()  # Empty DataFrame
        mock_client.query.return_value = mock_result
        mock_get_client.return_value = mock_client

        reader = ClickHouseReader()
        reader.connect()

        from_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        to_time = datetime(2024, 1, 31, tzinfo=timezone.utc)

        result = reader.get_candles("nonexistent_token", from_time, to_time)
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0

    @patch("adapters.clickhouse_reader.clickhouse_connect.get_client")
    def test_clickhouse_connection_error_retry(self, mock_get_client):
        """Test ClickHouseReader retries on connection errors."""
        mock_client = Mock()
        # First call fails, second succeeds
        mock_client.query.side_effect = [
            Exception("Connection error"),
            Mock(result_df=Mock()),
        ]
        mock_get_client.return_value = mock_client

        reader = ClickHouseReader()
        reader.connect()

        from_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        to_time = datetime(2024, 1, 31, tzinfo=timezone.utc)

        # Should retry and eventually succeed (or fail after max retries)
        # This test verifies retry logic is called
        try:
            reader.get_candles("token1", from_time, to_time)
        except Exception:
            pass  # Expected to fail after retries

        # Verify query was called multiple times (retries)
        assert mock_client.query.call_count > 1

    @patch("adapters.duckdb_reader.duckdb.connect")
    def test_duckdb_empty_result(self, mock_connect):
        """Test DuckDBReader handles empty results."""
        import pandas as pd
        mock_conn = Mock()
        mock_result = Mock()
        mock_result.fetchdf.return_value = pd.DataFrame()  # Empty DataFrame
        mock_conn.execute.return_value = mock_result
        mock_connect.return_value = mock_conn

        reader = DuckDBReader()
        reader.connect()

        filters = AlertFilters()
        result = reader.get_alerts(filters)

        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0

    @patch("adapters.duckdb_reader.duckdb.connect")
    def test_duckdb_query_with_sql_injection_attempt(self, mock_connect):
        """Test DuckDBReader rejects SQL injection attempts."""
        mock_conn = Mock()
        mock_connect.return_value = mock_conn

        reader = DuckDBReader()
        reader.connect()

        # Attempt SQL injection via query_alerts
        malicious_queries = [
            "SELECT * FROM alerts; DROP TABLE alerts; --",
            "SELECT * FROM alerts WHERE id = '1' OR '1'='1'",
        ]

        for query in malicious_queries:
            # Should either reject or sanitize
            # For now, we check that DROP is caught
            if "DROP" in query.upper():
                with pytest.raises(ValueError, match="forbidden keyword"):
                    reader.query_alerts(query)

    @patch("adapters.clickhouse_reader.clickhouse_connect.get_client")
    def test_clickhouse_multiple_tokens_partial_failure(self, mock_get_client):
        """Test get_candle_range handles partial failures."""
        mock_client = Mock()
        import pandas as pd

        # First token succeeds, second fails
        def side_effect(*args, **kwargs):
            if "token1" in str(kwargs.get("parameters", {})):
                mock_result = Mock()
                mock_result.result_df = pd.DataFrame({
                    "timestamp": [datetime.now(timezone.utc)],
                    "mint": ["token1"],
                    "open": [100.0],
                    "high": [105.0],
                    "low": [95.0],
                    "close": [102.0],
                    "volume": [1000.0],
                })
                return mock_result
            else:
                raise Exception("Token not found")

        mock_client.query.side_effect = side_effect
        mock_get_client.return_value = mock_client

        reader = ClickHouseReader()
        reader.connect()

        from_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        to_time = datetime(2024, 1, 31, tzinfo=timezone.utc)

        results = reader.get_candle_range(["token1", "token2"], from_time, to_time)

        # Should have results for token1, empty for token2
        assert "token1" in results
        assert "token2" in results
        assert len(results["token1"]) > 0
        assert len(results["token2"]) == 0  # Empty due to error

    def test_alert_filters_all_none(self):
        """Test AlertFilters with all None values."""
        filters = AlertFilters()
        assert filters.from_time is None
        assert filters.to_time is None
        assert filters.caller_name is None
        assert filters.mint is None

    def test_alert_filters_all_set(self):
        """Test AlertFilters with all values set."""
        from_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        to_time = datetime(2024, 1, 31, tzinfo=timezone.utc)

        filters = AlertFilters(
            from_time=from_time,
            to_time=to_time,
            caller_name="test_caller",
            mint="token123",
        )

        assert filters.from_time == from_time
        assert filters.to_time == to_time
        assert filters.caller_name == "test_caller"
        assert filters.mint == "token123"

