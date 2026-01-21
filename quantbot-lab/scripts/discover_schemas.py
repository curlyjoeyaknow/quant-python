#!/usr/bin/env python3
"""Discover database schemas from ClickHouse and DuckDB.

This script queries the actual databases to discover table names and column names,
then prints the discovered schema information.

Usage:
    python scripts/discover_schemas.py
"""

import logging
import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from adapters.clickhouse_reader import ClickHouseReader
from adapters.duckdb_reader import DuckDBReader
from adapters.schema_discovery import get_clickhouse_schema, get_duckdb_schema
from dal import CandlesRepository, AlertsRepository

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def discover_clickhouse():
    """Discover ClickHouse schema."""
    ch_host = (
        os.environ.get("QUANTBOT_CLICKHOUSE_HOST")
        or os.environ.get("CLICKHOUSE_HOST")
    )

    if not ch_host:
        print("⚠️  CLICKHOUSE_HOST not set - skipping ClickHouse discovery")
        return None

    ch_port = int(
        os.environ.get("QUANTBOT_CLICKHOUSE_PORT")
        or os.environ.get("CLICKHOUSE_HTTP_PORT")
        or os.environ.get("CLICKHOUSE_PORT", "8123")
    )
    ch_database = (
        os.environ.get("QUANTBOT_CLICKHOUSE_DATABASE")
        or os.environ.get("CLICKHOUSE_DATABASE", "default")
    )
    ch_username = (
        os.environ.get("QUANTBOT_CLICKHOUSE_USERNAME")
        or os.environ.get("CLICKHOUSE_USERNAME")
    )
    ch_password = (
        os.environ.get("QUANTBOT_CLICKHOUSE_PASSWORD")
        or os.environ.get("CLICKHOUSE_PASSWORD")
    )
    ch_secure = (
        os.environ.get("QUANTBOT_CLICKHOUSE_SECURE", "false").lower() == "true"
        or os.environ.get("CLICKHOUSE_SECURE", "false").lower() == "true"
    )

    print(f"\n🔍 Discovering ClickHouse schema...")
    print(f"   Host: {ch_host}:{ch_port}")
    print(f"   Database: {ch_database}")

    try:
        reader = ClickHouseReader(
            host=ch_host,
            port=ch_port,
            database=ch_database,
            username=ch_username,
            password=ch_password,
            secure=ch_secure,
        )
        reader.connect()

        schema = get_clickhouse_schema(reader._client, ch_database)

        print(f"\n✅ ClickHouse Schema Discovered:")
        print(f"   Table Name: {schema['table_name']}")
        print(f"   Timestamp Column: {schema['timestamp_column']}")
        print(f"   Mint Column: {schema['mint_column']}")
        print(f"   Price Columns: {schema['price_columns']}")
        print(f"   Volume Column: {schema['volume_column']}")
        print(f"   All Columns: {schema['columns']}")

        reader.close()
        return schema

    except Exception as e:
        print(f"❌ Failed to discover ClickHouse schema: {e}")
        return None


def discover_duckdb():
    """Discover DuckDB schema."""
    db_path = (
        os.environ.get("QUANTBOT_DUCKDB_PATH")
        or os.environ.get("DUCKDB_PATH")
    )

    if not db_path:
        print("⚠️  DUCKDB_PATH not set - skipping DuckDB discovery")
        return None

    db_path = os.path.abspath(db_path)

    print(f"\n🔍 Discovering DuckDB schema...")
    print(f"   Path: {db_path}")

    if not os.path.exists(db_path):
        print(f"⚠️  DuckDB file does not exist: {db_path}")
        print("   DuckDB will create the file on first connection")
        return None

    try:
        reader = DuckDBReader(database_path=db_path, read_only=True)
        reader.connect()

        schema = get_duckdb_schema(reader._connection)

        print(f"\n✅ DuckDB Schema Discovered:")
        print(f"   Table Name: {schema['table_name']}")
        print(f"   ID Column: {schema['id_column']}")
        print(f"   Caller Column: {schema['caller_column']}")
        print(f"   Mint Column: {schema['mint_column']}")
        print(f"   Timestamp Column: {schema['timestamp_column']}")
        print(f"   Side Column: {schema['side_column']}")
        print(f"   Payload Column: {schema.get('payload_column', 'N/A')}")
        print(f"   All Columns: {schema['columns']}")

        reader.close()
        return schema

    except Exception as e:
        print(f"❌ Failed to discover DuckDB schema: {e}")
        return None


def main():
    """Main entry point."""
    print("=" * 60)
    print("Database Schema Discovery")
    print("=" * 60)

    ch_schema = discover_clickhouse()
    duckdb_schema = discover_duckdb()

    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)

    if ch_schema:
        print("✅ ClickHouse schema discovered and cached")
    else:
        print("⚠️  ClickHouse schema not discovered")

    if duckdb_schema:
        print("✅ DuckDB schema discovered and cached")
    else:
        print("⚠️  DuckDB schema not discovered")

    print("\n💡 The discovered schemas are now cached and will be used")
    print("   by the Data Access Layer (DAL) repositories for all future queries.")
    print("\n📚 Usage:")
    print("   from dal import CandlesRepository, AlertsRepository")
    print("   candles_repo = CandlesRepository()")
    print("   candles_repo.connect()  # Uses discovered schema automatically")


if __name__ == "__main__":
    main()

