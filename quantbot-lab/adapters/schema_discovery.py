"""Schema discovery for ClickHouse and DuckDB adapters.

This module queries the databases to discover actual table schemas,
allowing the adapters to work with any schema configuration.
"""

import logging
from typing import Any, Dict, List, Optional

import pandas as pd

logger = logging.getLogger(__name__)


class SchemaDiscovery:
    """Discover and cache database schemas."""

    def __init__(self):
        """Initialize schema discovery."""
        self._clickhouse_schema: Optional[Dict[str, Any]] = None
        self._duckdb_schema: Optional[Dict[str, Any]] = None

    def discover_clickhouse_schema(
        self, client: Any, database: str = "default"
    ) -> Dict[str, Any]:
        """Discover ClickHouse schema for OHLCV tables.

        Args:
            client: ClickHouse client connection
            database: Database name

        Returns:
            Dictionary with schema information:
            {
                "table_name": "ohlcv" or discovered name,
                "columns": ["timestamp", "mint", "open", ...],
                "timestamp_column": "timestamp",
                "mint_column": "mint",
                ...
            }
        """
        if self._clickhouse_schema:
            return self._clickhouse_schema

        logger.info(f"Discovering ClickHouse schema in database: {database}")

        schema = {
            "table_name": None,
            "columns": [],
            "timestamp_column": None,
            "mint_column": None,
            "price_columns": {},
            "volume_column": None,
        }

        try:
            # Query to find OHLCV-like tables
            # Look for tables with common OHLCV column patterns
            # Note: ClickHouse system.columns doesn't support parameterized queries easily,
            # but database name is validated (must be identifier, not user input)
            query = f"""
            SELECT table, name, type
            FROM system.columns
            WHERE database = '{database}'
            AND (
                name IN ('timestamp', 'time', 'ts', 'datetime', 'date')
                OR name IN ('mint', 'token', 'symbol', 'address')
                OR name IN ('open', 'high', 'low', 'close', 'price')
                OR name IN ('volume', 'vol', 'amount')
            )
            ORDER BY table, position
            """

            result = client.query(query)
            rows = result.result_rows

            # Group by table name
            tables = {}
            for table, column, col_type in rows:
                if table not in tables:
                    tables[table] = []
                tables[table].append((column, col_type))

            # Find the best matching table (has timestamp, mint, OHLC, volume)
            best_table = None
            best_score = 0

            for table_name, columns in tables.items():
                col_names = [col[0].lower() for col in columns]
                score = 0

                # Check for required columns
                has_timestamp = any(
                    name in col_names
                    for name in ["timestamp", "time", "ts", "datetime", "date"]
                )
                has_mint = any(
                    name in col_names for name in ["mint", "token", "symbol", "address"]
                )
                has_ohlc = all(name in col_names for name in ["open", "high", "low", "close"])
                has_volume = any(name in col_names for name in ["volume", "vol", "amount"])

                if has_timestamp:
                    score += 10
                if has_mint:
                    score += 10
                if has_ohlc:
                    score += 20
                if has_volume:
                    score += 10

                if score > best_score:
                    best_score = score
                    best_table = table_name

            if best_table:
                schema["table_name"] = best_table
                schema["columns"] = [col[0] for col in tables[best_table]]

                # Map column names
                col_names_lower = {col[0].lower(): col[0] for col in tables[best_table]}

                # Find timestamp column
                for name in ["timestamp", "time", "ts", "datetime", "date"]:
                    if name in col_names_lower:
                        schema["timestamp_column"] = col_names_lower[name]
                        break

                # Find mint column
                for name in ["mint", "token", "symbol", "address"]:
                    if name in col_names_lower:
                        schema["mint_column"] = col_names_lower[name]
                        break

                # Find price columns
                for name in ["open", "high", "low", "close"]:
                    if name in col_names_lower:
                        schema["price_columns"][name] = col_names_lower[name]

                # Find volume column
                for name in ["volume", "vol", "amount"]:
                    if name in col_names_lower:
                        schema["volume_column"] = col_names_lower[name]
                        break

                logger.info(f"Discovered ClickHouse table: {best_table}")
                logger.info(f"  Columns: {schema['columns']}")
                logger.info(f"  Timestamp: {schema['timestamp_column']}")
                logger.info(f"  Mint: {schema['mint_column']}")

            else:
                logger.warning("No suitable OHLCV table found in ClickHouse")
                # Use defaults
                schema["table_name"] = "ohlcv"
                schema["timestamp_column"] = "timestamp"
                schema["mint_column"] = "mint"
                schema["price_columns"] = {"open": "open", "high": "high", "low": "low", "close": "close"}
                schema["volume_column"] = "volume"

        except Exception as e:
            logger.error(f"Failed to discover ClickHouse schema: {e}")
            # Fall back to defaults
            schema["table_name"] = "ohlcv"
            schema["timestamp_column"] = "timestamp"
            schema["mint_column"] = "mint"
            schema["price_columns"] = {"open": "open", "high": "high", "low": "low", "close": "close"}
            schema["volume_column"] = "volume"

        self._clickhouse_schema = schema
        return schema

    def discover_duckdb_schema(self, connection: Any) -> Dict[str, Any]:
        """Discover DuckDB schema for alerts table.

        Args:
            connection: DuckDB connection

        Returns:
            Dictionary with schema information:
            {
                "table_name": "alerts" or discovered name,
                "columns": ["id", "caller_name", "mint", ...],
                "id_column": "id",
                "caller_column": "caller_name",
                ...
            }
        """
        if self._duckdb_schema:
            return self._duckdb_schema

        logger.info("Discovering DuckDB schema")

        schema = {
            "table_name": None,
            "columns": [],
            "id_column": None,
            "caller_column": None,
            "mint_column": None,
            "timestamp_column": None,
            "side_column": None,
            "payload_column": None,
        }

        try:
            # Query to find alerts-like tables
            query = """
            SELECT table_name, column_name, data_type
            FROM information_schema.columns
            WHERE table_schema = 'main'
            ORDER BY table_name, ordinal_position
            """

            result = connection.execute(query).fetchdf()

            # Group by table name
            tables = {}
            for _, row in result.iterrows():
                table = row["table_name"]
                column = row["column_name"]
                col_type = row["data_type"]
                if table not in tables:
                    tables[table] = []
                tables[table].append((column, col_type))

            # Find the best matching table (has id, caller, mint, timestamp, side)
            best_table = None
            best_score = 0

            for table_name, columns in tables.items():
                col_names = [col[0].lower() for col in columns]
                score = 0

                # Check for required columns
                has_id = any(name in col_names for name in ["id", "alert_id", "uuid"])
                has_caller = any(
                    name in col_names
                    for name in ["caller", "caller_name", "caller_id", "source"]
                )
                has_mint = any(
                    name in col_names for name in ["mint", "token", "symbol", "address"]
                )
                # Check for timestamp columns (exact match or substring match)
                timestamp_keywords = ["timestamp", "time", "ts", "datetime", "alert_timestamp", "trigger"]
                has_timestamp = any(
                    name in col_names or any(name in col for col in col_names)
                    for name in timestamp_keywords
                )
                has_side = any(
                    name in col_names for name in ["side", "direction", "type", "action"]
                )

                if has_id:
                    score += 10
                if has_caller:
                    score += 10
                if has_mint:
                    score += 10
                if has_timestamp:
                    score += 10
                if has_side:
                    score += 10

                if score > best_score:
                    best_score = score
                    best_table = table_name

            if best_table:
                schema["table_name"] = best_table
                schema["columns"] = [col[0] for col in tables[best_table]]

                # Map column names
                col_names_lower = {col[0].lower(): col[0] for col in tables[best_table]}

                # Find id column
                for name in ["id", "alert_id", "uuid"]:
                    if name in col_names_lower:
                        schema["id_column"] = col_names_lower[name]
                        break

                # Find caller column
                for name in ["caller", "caller_name", "caller_id", "source"]:
                    if name in col_names_lower:
                        schema["caller_column"] = col_names_lower[name]
                        break

                # Find mint column
                for name in ["mint", "token", "symbol", "address"]:
                    if name in col_names_lower:
                        schema["mint_column"] = col_names_lower[name]
                        break

                # Find timestamp column (check exact match first, then substring)
                timestamp_found = False
                for name in ["timestamp", "alert_timestamp", "datetime"]:
                    if name in col_names_lower:
                        schema["timestamp_column"] = col_names_lower[name]
                        timestamp_found = True
                        break
                
                # If not found, check for columns containing timestamp-related keywords
                if not timestamp_found:
                    for col_name_lower, col_name_original in col_names_lower.items():
                        if any(keyword in col_name_lower for keyword in ["ts", "time", "trigger"]):
                            schema["timestamp_column"] = col_name_original
                            timestamp_found = True
                            break

                # Find side column
                for name in ["side", "direction", "type", "action"]:
                    if name in col_names_lower:
                        schema["side_column"] = col_names_lower[name]
                        break

                # Find payload column (optional)
                for name in ["payload", "raw_payload", "data", "metadata"]:
                    if name in col_names_lower:
                        schema["payload_column"] = col_names_lower[name]
                        break

                logger.info(f"Discovered DuckDB table: {best_table}")
                logger.info(f"  Columns: {schema['columns']}")
                logger.info(f"  ID: {schema['id_column']}")
                logger.info(f"  Caller: {schema['caller_column']}")
                logger.info(f"  Timestamp: {schema['timestamp_column']}")

            else:
                logger.warning("No suitable alerts table found in DuckDB")
                # Use defaults
                schema["table_name"] = "alerts"
                schema["id_column"] = "id"
                schema["caller_column"] = "caller_name"
                schema["mint_column"] = "mint"
                schema["timestamp_column"] = "alert_timestamp"
                schema["side_column"] = "side"
                schema["payload_column"] = "raw_payload"

        except Exception as e:
            logger.error(f"Failed to discover DuckDB schema: {e}")
            # Fall back to defaults
            schema["table_name"] = "alerts"
            schema["id_column"] = "id"
            schema["caller_column"] = "caller_name"
            schema["mint_column"] = "mint"
            schema["timestamp_column"] = "alert_timestamp"
            schema["side_column"] = "side"
            schema["payload_column"] = "raw_payload"

        self._duckdb_schema = schema
        return schema


# Global schema discovery instance
_schema_discovery = SchemaDiscovery()


def get_clickhouse_schema(client: Any, database: str = "default") -> Dict[str, Any]:
    """Get ClickHouse schema (cached).

    Args:
        client: ClickHouse client
        database: Database name

    Returns:
        Schema dictionary
    """
    return _schema_discovery.discover_clickhouse_schema(client, database)


def get_duckdb_schema(connection: Any) -> Dict[str, Any]:
    """Get DuckDB schema (cached).

    Args:
        connection: DuckDB connection

    Returns:
        Schema dictionary
    """
    return _schema_discovery.discover_duckdb_schema(connection)

