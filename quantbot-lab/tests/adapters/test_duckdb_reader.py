"""Tests for DuckDBReader."""

import pytest
from datetime import datetime, timezone
from unittest.mock import Mock, patch

from adapters.duckdb_reader import DuckDBReader, AlertFilters


class TestDuckDBReader:
    """Tests for DuckDBReader."""

    def test_initialization(self):
        """Test DuckDBReader initialization."""
        reader = DuckDBReader(database_path="/path/to/db.duckdb")
        assert reader.database_path == "/path/to/db.duckdb"
        assert reader.read_only is True
        assert reader._connection is None

    def test_context_manager(self):
        """Test DuckDBReader as context manager."""
        with patch("adapters.duckdb_reader.duckdb.connect") as mock_connect:
            mock_conn = Mock()
            mock_connect.return_value = mock_conn

            with DuckDBReader() as reader:
                assert reader._connection is not None
                mock_connect.assert_called_once()

            # Connection should be closed
            mock_conn.close.assert_called_once()

    @patch("adapters.duckdb_reader.duckdb.connect")
    def test_get_alerts(self, mock_connect):
        """Test get_alerts method."""
        import pandas as pd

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
        # Mock execute to return a mock result object with fetchdf method
        # DuckDB execute() returns a relation object, fetchdf() is called on it
        mock_result = Mock()
        mock_result.fetchdf.return_value = test_df
        # Handle both execute(query) and execute(query, params) calls
        mock_conn.execute = Mock(return_value=mock_result)
        mock_connect.return_value = mock_conn

        reader = DuckDBReader()
        reader.connect()

        filters = AlertFilters(
            from_time=datetime(2024, 1, 1, tzinfo=timezone.utc),
            to_time=datetime(2024, 1, 31, tzinfo=timezone.utc),
            caller_name="caller1",
        )

        result = reader.get_alerts(filters)

        assert isinstance(result, pd.DataFrame)
        assert len(result) == 2

    def test_get_alerts_not_connected(self):
        """Test get_alerts raises error when not connected."""
        reader = DuckDBReader()
        filters = AlertFilters()

        with pytest.raises(RuntimeError, match="Not connected"):
            reader.get_alerts(filters)

    @patch("adapters.duckdb_reader.duckdb.connect")
    def test_query_alerts_select_only(self, mock_connect):
        """Test query_alerts allows SELECT queries."""
        import pandas as pd

        mock_conn = Mock()
        test_df = pd.DataFrame({"id": ["alert1"]})
        mock_conn.execute.return_value.fetchdf.return_value = test_df
        mock_connect.return_value = mock_conn

        reader = DuckDBReader()
        reader.connect()

        result = reader.query_alerts("SELECT * FROM alerts LIMIT 10")

        assert isinstance(result, pd.DataFrame)

    @patch("adapters.duckdb_reader.duckdb.connect")
    def test_query_alerts_rejects_non_select(self, mock_connect):
        """Test query_alerts rejects non-SELECT queries."""
        mock_conn = Mock()
        mock_connect.return_value = mock_conn

        reader = DuckDBReader()
        reader.connect()

        # INSERT query will be caught by dangerous keywords check
        with pytest.raises(ValueError, match="(forbidden keyword|Only SELECT queries)"):
            reader.query_alerts("INSERT INTO alerts VALUES (...)")
        
        # Test a query that doesn't start with SELECT and has no dangerous keywords
        with pytest.raises(ValueError, match="Only SELECT queries"):
            reader.query_alerts("SHOW TABLES")

    @patch("adapters.duckdb_reader.duckdb.connect")
    def test_query_alerts_rejects_dangerous_keywords(self, mock_connect):
        """Test query_alerts rejects queries with dangerous keywords."""
        mock_conn = Mock()
        mock_connect.return_value = mock_conn

        reader = DuckDBReader()
        reader.connect()

        # Test queries with dangerous keywords (should raise ValueError with "forbidden keyword")
        dangerous_queries = [
            ("SELECT * FROM alerts; DROP TABLE alerts", "forbidden keyword"),
            ("UPDATE alerts SET ...", "forbidden keyword"),
            ("DELETE FROM alerts", "forbidden keyword"),
        ]

        for query, expected_match in dangerous_queries:
            with pytest.raises(ValueError, match=expected_match):
                reader.query_alerts(query)

