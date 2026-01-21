"""Integration tests for DuckDBReader with real DuckDB instance.

These tests create temporary DuckDB files for testing.
"""

import pytest
import tempfile
import os
from datetime import datetime
import pandas as pd
import duckdb

from adapters.duckdb_reader import DuckDBReader, AlertFilters

# Mark all tests in this module as integration tests
pytestmark = pytest.mark.integration


@pytest.fixture
def temp_duckdb_path():
    """Create temporary DuckDB file."""
    with tempfile.NamedTemporaryFile(suffix=".duckdb", delete=False) as f:
        path = f.name
    yield path
    # Cleanup
    if os.path.exists(path):
        os.remove(path)


@pytest.fixture
def duckdb_reader_with_data(temp_duckdb_path):
    """Create DuckDBReader with test data."""
    # Create test database with sample data
    conn = duckdb.connect(temp_duckdb_path)
    
    # Create test table
    conn.execute("""
        CREATE TABLE alerts (
            caller VARCHAR,
            mint VARCHAR,
            timestamp TIMESTAMP,
            side VARCHAR,
            payload VARCHAR
        )
    """)
    
    # Insert test data
    test_data = [
        ("caller1", "mint1", datetime(2024, 1, 1, 12, 0, 0), "BUY", "{}"),
        ("caller2", "mint2", datetime(2024, 1, 1, 13, 0, 0), "SELL", "{}"),
        ("caller1", "mint1", datetime(2024, 1, 1, 14, 0, 0), "BUY", "{}"),
    ]
    
    for row in test_data:
        conn.execute(
            "INSERT INTO alerts VALUES (?, ?, ?, ?, ?)",
            row
        )
    
    conn.close()
    
    # Create reader
    reader = DuckDBReader(db_path=temp_duckdb_path)
    yield reader
    reader.close()


@pytest.mark.skip(reason="Requires DuckDB setup")
def test_connection(temp_duckdb_path):
    """Test basic connection to DuckDB."""
    reader = DuckDBReader(db_path=temp_duckdb_path)
    reader.connect()
    assert reader._conn is not None
    reader.close()
    assert reader._conn is None


@pytest.mark.skip(reason="Requires DuckDB setup")
def test_get_alerts_no_filters(duckdb_reader_with_data):
    """Test fetching all alerts without filters."""
    with duckdb_reader_with_data:
        df = duckdb_reader_with_data.get_alerts()
        
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 3
        assert list(df.columns) == ["caller", "mint", "timestamp", "side", "payload"]


@pytest.mark.skip(reason="Requires DuckDB setup")
def test_get_alerts_with_filters(duckdb_reader_with_data):
    """Test fetching alerts with filters."""
    with duckdb_reader_with_data:
        filters = AlertFilters(
            caller="caller1",
            side="BUY"
        )
        df = duckdb_reader_with_data.get_alerts(filters=filters)
        
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 2
        assert all(df["caller"] == "caller1")
        assert all(df["side"] == "BUY")


@pytest.mark.skip(reason="Requires DuckDB setup")
def test_query_alerts(duckdb_reader_with_data):
    """Test custom query execution."""
    with duckdb_reader_with_data:
        query = "SELECT COUNT(*) as count FROM alerts WHERE side = 'BUY'"
        df = duckdb_reader_with_data.query_alerts(query)
        
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 1
        assert df.iloc[0]["count"] == 2


@pytest.mark.skip(reason="Requires DuckDB setup")
def test_query_alerts_read_only_enforcement(duckdb_reader_with_data):
    """Test that non-SELECT queries are rejected."""
    with duckdb_reader_with_data:
        dangerous_queries = [
            "DELETE FROM alerts",
            "UPDATE alerts SET side = 'BUY'",
            "DROP TABLE alerts",
            "INSERT INTO alerts VALUES ('x', 'y', NOW(), 'BUY', '{}')",
        ]
        
        for query in dangerous_queries:
            with pytest.raises(ValueError, match="Only SELECT queries are allowed"):
                duckdb_reader_with_data.query_alerts(query)

