"""Data adapters for reading from external data sources.

This package provides read-only adapters for:
- ClickHouse: OHLCV candle data
- DuckDB: Alert data

The adapters support:
- Connection pooling
- Parallel queries
- Read-only enforcement
- Error handling with retries
"""

from adapters.base import Reader
from adapters.clickhouse_reader import ClickHouseReader
from adapters.duckdb_reader import DuckDBReader, AlertFilters
from adapters.registry import AdapterRegistry

__all__ = [
    "ClickHouseReader",
    "DuckDBReader",
    "AlertFilters",
    "Reader",
    "AdapterRegistry",
]
