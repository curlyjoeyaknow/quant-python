"""Integration tests for ClickHouseReader with real ClickHouse instance.

These tests require a running ClickHouse instance (use docker-compose.test.yml).
"""

import pytest
from datetime import datetime, timedelta
import pandas as pd

from adapters.clickhouse_reader import ClickHouseReader

# Mark all tests in this module as integration tests
pytestmark = pytest.mark.integration


@pytest.fixture
def clickhouse_config():
    """ClickHouse test configuration."""
    return {
        "host": "localhost",
        "port": 8123,
        "database": "test_db",
        "username": "test_user",
        "password": "test_password",
    }


@pytest.fixture
def clickhouse_reader(clickhouse_config):
    """Create ClickHouseReader instance."""
    reader = ClickHouseReader(**clickhouse_config)
    yield reader
    reader.close()


@pytest.mark.skip(reason="Requires running ClickHouse instance")
def test_connection(clickhouse_reader):
    """Test basic connection to ClickHouse."""
    clickhouse_reader.connect()
    assert clickhouse_reader._client is not None
    clickhouse_reader.close()
    assert clickhouse_reader._client is None


@pytest.mark.skip(reason="Requires running ClickHouse instance with test data")
def test_get_candles(clickhouse_reader):
    """Test fetching candles for a single token."""
    with clickhouse_reader:
        from_time = datetime.utcnow() - timedelta(days=1)
        to_time = datetime.utcnow()
        
        df = clickhouse_reader.get_candles(
            token="test_token_123",
            from_time=from_time,
            to_time=to_time,
            interval="5m"
        )
        
        assert isinstance(df, pd.DataFrame)
        # May be empty if no test data exists


@pytest.mark.skip(reason="Requires running ClickHouse instance with test data")
def test_get_candle_range_parallel(clickhouse_reader):
    """Test parallel fetching of candles for multiple tokens."""
    with clickhouse_reader:
        tokens = ["token_1", "token_2", "token_3"]
        from_time = datetime.utcnow() - timedelta(hours=1)
        to_time = datetime.utcnow()
        
        results = clickhouse_reader.get_candle_range(
            tokens=tokens,
            from_time=from_time,
            to_time=to_time,
            interval="5m",
            max_workers=3
        )
        
        assert isinstance(results, dict)
        assert len(results) == len(tokens)
        for token in tokens:
            assert token in results
            assert isinstance(results[token], pd.DataFrame)


@pytest.mark.skip(reason="Requires running ClickHouse instance with test data")
def test_check_data_coverage(clickhouse_reader):
    """Test data coverage check."""
    with clickhouse_reader:
        tokens = ["token_1", "token_2"]
        from_time = datetime.utcnow() - timedelta(hours=1)
        to_time = datetime.utcnow()
        
        coverage = clickhouse_reader.check_data_coverage(
            tokens=tokens,
            from_time=from_time,
            to_time=to_time,
            interval="5m"
        )
        
        assert coverage.tokens == tokens
        assert coverage.start_ts == from_time
        assert coverage.end_ts == to_time
        assert 0 <= coverage.coverage_percentage <= 100

