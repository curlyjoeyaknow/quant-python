"""Data adapters for reading from external data sources.

This package provides read-only adapters for:
- ClickHouse: OHLCV candle data
- DuckDB: Alert data

The adapters support:
- Connection pooling
- Parallel queries
- Read-only enforcement
- Error handling with retries
- Schema discovery and automatic adaptation

**IMPORTANT**: All scripts/modules should use `DataAccessHelper` instead of
calling adapters directly. This ensures schema changes only need to be
handled in one place.
"""

from adapters.base import Reader
from adapters.clickhouse_reader import ClickHouseReader
from adapters.data_helper import DataAccessHelper, get_data_helper, reset_helper
from adapters.duckdb_reader import DuckDBReader, AlertFilters
from adapters.duckdb_writer import DuckDBWriter
from adapters.registry import AdapterRegistry
from adapters.schema_discovery import SchemaDiscovery, get_clickhouse_schema, get_duckdb_schema

__all__ = [
    "ClickHouseReader",
    "DuckDBReader",
    "DuckDBWriter",
    "AlertFilters",
    "Reader",
    "AdapterRegistry",
    "DataAccessHelper",
    "get_data_helper",
    "reset_helper",
    "SchemaDiscovery",
    "get_clickhouse_schema",
    "get_duckdb_schema",
]
