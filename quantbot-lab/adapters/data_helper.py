"""Unified data access helper.

This module provides a single entry point for all data access operations.
All scripts/modules should use this helper instead of calling adapters directly.
This ensures schema changes only need to be handled in one place.
"""

import logging
import os
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

import pandas as pd

from adapters.clickhouse_reader import ClickHouseReader
from adapters.duckdb_reader import AlertFilters, DuckDBReader
from adapters.schema_discovery import get_clickhouse_schema, get_duckdb_schema

logger = logging.getLogger(__name__)


class DataAccessHelper:
    """Unified helper for accessing data from ClickHouse and DuckDB.

    This class provides a single point of access for all data operations.
    It handles schema discovery, connection management, and data transformation.
    """

    def __init__(self):
        """Initialize DataAccessHelper."""
        self._ch_reader: Optional[ClickHouseReader] = None
        self._duckdb_reader: Optional[DuckDBReader] = None
        self._ch_schema: Optional[dict] = None
        self._duckdb_schema: Optional[dict] = None
        self._connected = False

    def connect(self) -> None:
        """Connect to ClickHouse and DuckDB if configured."""
        if self._connected:
            return

        # Connect to ClickHouse if configured
        ch_host = (
            os.environ.get("QUANTBOT_CLICKHOUSE_HOST")
            or os.environ.get("CLICKHOUSE_HOST")
        )

        if ch_host:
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

            logger.info(f"Connecting to ClickHouse: {ch_host}:{ch_port}/{ch_database}")
            self._ch_reader = ClickHouseReader(
                host=ch_host,
                port=ch_port,
                database=ch_database,
                username=ch_username,
                password=ch_password,
                secure=ch_secure,
            )
            self._ch_reader.connect()

            # Discover schema
            self._ch_schema = get_clickhouse_schema(self._ch_reader._client, ch_database)
            logger.info(f"ClickHouse schema discovered: table={self._ch_schema['table_name']}")
            
            # Store schema in reader for use in queries
            self._ch_reader._schema = self._ch_schema

        # Connect to DuckDB if configured
        db_path = (
            os.environ.get("QUANTBOT_DUCKDB_PATH")
            or os.environ.get("DUCKDB_PATH")
        )

        if db_path:
            # Convert relative paths to absolute
            db_path = os.path.abspath(db_path)

            # Ensure parent directory exists
            db_dir = os.path.dirname(db_path)
            if db_dir and not os.path.exists(db_dir):
                logger.warning(f"DuckDB parent directory does not exist: {db_dir}")

            logger.info(f"Connecting to DuckDB: {db_path}")
            self._duckdb_reader = DuckDBReader(database_path=db_path, read_only=True)
            self._duckdb_reader.connect()

            # Discover schema
            self._duckdb_schema = get_duckdb_schema(self._duckdb_reader._connection)
            logger.info(f"DuckDB schema discovered: table={self._duckdb_schema['table_name']}")
            
            # Store schema in reader for use in queries
            self._duckdb_reader._schema = self._duckdb_schema

        self._connected = True

    def close(self) -> None:
        """Close all connections."""
        if self._ch_reader:
            try:
                self._ch_reader.close()
            except Exception as e:
                logger.warning(f"Error closing ClickHouse connection: {e}")
            self._ch_reader = None

        if self._duckdb_reader:
            try:
                self._duckdb_reader.close()
            except Exception as e:
                logger.warning(f"Error closing DuckDB connection: {e}")
            self._duckdb_reader = None

        self._connected = False

    def get_candles(
        self,
        tokens: List[str],
        from_time: datetime,
        to_time: datetime,
        interval: str = "5m",
    ) -> pd.DataFrame:
        """Get OHLCV candles for specified tokens.

        Args:
            tokens: List of token mint addresses
            from_time: Start timestamp (UTC)
            to_time: End timestamp (UTC)
            interval: Candle interval (e.g., '1m', '5m', '1h', '1d')

        Returns:
            DataFrame with candles (columns: timestamp, mint, open, high, low, close, volume, interval)

        Raises:
            RuntimeError: If ClickHouse is not configured or connection fails
        """
        if not self._ch_reader:
            raise RuntimeError(
                "ClickHouse not configured. Set CLICKHOUSE_HOST environment variable."
            )

        if not self._ch_schema:
            raise RuntimeError("ClickHouse schema not discovered. Call connect() first.")

        # Use schema-aware query
        schema = self._ch_schema
        table_name = schema["table_name"]
        timestamp_col = schema["timestamp_column"]
        mint_col = schema["mint_column"]
        open_col = schema["price_columns"].get("open", "open")
        high_col = schema["price_columns"].get("high", "high")
        low_col = schema["price_columns"].get("low", "low")
        close_col = schema["price_columns"].get("close", "close")
        volume_col = schema["volume_column"]

        # Get candles using adapter's get_candle_range
        # But we need to update the adapter to use discovered schema
        # For now, use the adapter directly but with schema-aware column mapping
        candle_dict = self._ch_reader.get_candle_range(
            tokens=tokens,
            from_time=from_time,
            to_time=to_time,
            interval=interval,
        )

        # Combine all token DataFrames
        candles_list = []
        for token, df in candle_dict.items():
            if not df.empty:
                # Map columns to standard names if needed
                df_mapped = df.copy()

                # Rename columns to standard names
                column_mapping = {}
                if timestamp_col != "timestamp" and timestamp_col in df_mapped.columns:
                    column_mapping[timestamp_col] = "timestamp"
                if mint_col != "mint" and mint_col in df_mapped.columns:
                    column_mapping[mint_col] = "mint"
                if open_col != "open" and open_col in df_mapped.columns:
                    column_mapping[open_col] = "open"
                if high_col != "high" and high_col in df_mapped.columns:
                    column_mapping[high_col] = "high"
                if low_col != "low" and low_col in df_mapped.columns:
                    column_mapping[low_col] = "low"
                if close_col != "close" and close_col in df_mapped.columns:
                    column_mapping[close_col] = "close"
                if volume_col != "volume" and volume_col in df_mapped.columns:
                    column_mapping[volume_col] = "volume"

                if column_mapping:
                    df_mapped = df_mapped.rename(columns=column_mapping)

                # Ensure mint column exists
                if "mint" not in df_mapped.columns:
                    df_mapped["mint"] = token

                # Ensure interval column exists
                if "interval" not in df_mapped.columns:
                    df_mapped["interval"] = interval

                candles_list.append(df_mapped)

        if candles_list:
            candles_df = pd.concat(candles_list, ignore_index=True)
        else:
            candles_df = pd.DataFrame(
                columns=["timestamp", "mint", "open", "high", "low", "close", "volume", "interval"]
            )

        # Ensure timestamp is datetime
        if not candles_df.empty and "timestamp" in candles_df.columns:
            candles_df["timestamp"] = pd.to_datetime(candles_df["timestamp"], utc=True)

        return candles_df

    def get_alerts(
        self,
        from_time: Optional[datetime] = None,
        to_time: Optional[datetime] = None,
        caller_names: Optional[List[str]] = None,
        mints: Optional[List[str]] = None,
    ) -> pd.DataFrame:
        """Get alerts from DuckDB.

        Args:
            from_time: Start timestamp (UTC)
            to_time: End timestamp (UTC)
            caller_names: List of caller names to filter (uses first if multiple)
            mints: List of mint addresses to filter (uses first if multiple)

        Returns:
            DataFrame with alerts

        Raises:
            RuntimeError: If DuckDB is not configured
        """
        if not self._duckdb_reader:
            logger.warning("DuckDB not configured. Returning empty alerts DataFrame.")
            return pd.DataFrame(
                columns=["id", "caller_name", "mint", "alert_timestamp", "side", "raw_payload"]
            )

        if not self._duckdb_schema:
            raise RuntimeError("DuckDB schema not discovered. Call connect() first.")

        # Use schema-aware query
        schema = self._duckdb_schema
        table_name = schema["table_name"]
        timestamp_col = schema["timestamp_column"]
        caller_col = schema["caller_column"]
        mint_col = schema["mint_column"]
        side_col = schema["side_column"]

        # Build filters (AlertFilters only supports single caller/mint)
        caller_filter = caller_names[0] if caller_names and len(caller_names) > 0 else None
        mint_filter = mints[0] if mints and len(mints) > 0 else None

        if caller_names and len(caller_names) > 1:
            logger.warning(f"Multiple callers specified, using first: {caller_filter}")
        if mints and len(mints) > 1:
            logger.warning(f"Multiple mints specified in AlertFilters, using first: {mint_filter}")

        # Build query using discovered column names
        conditions = []
        params = []

        if from_time:
            conditions.append(f"{timestamp_col} >= ?")
            params.append(from_time)

        if to_time:
            conditions.append(f"{timestamp_col} <= ?")
            params.append(to_time)

        if caller_filter:
            conditions.append(f"{caller_col} = ?")
            params.append(caller_filter)

        if mint_filter:
            conditions.append(f"{mint_col} = ?")
            params.append(mint_filter)

        where_clause = " AND ".join(conditions) if conditions else "1=1"
        query = f"SELECT * FROM {table_name} WHERE {where_clause} ORDER BY {timestamp_col} ASC"

        try:
            # Execute query
            if params:
                result = self._duckdb_reader._connection.execute(query, params).fetchdf()
            else:
                result = self._duckdb_reader._connection.execute(query).fetchdf()

            # Map columns to standard names
            column_mapping = {}
            if timestamp_col != "alert_timestamp" and timestamp_col in result.columns:
                column_mapping[timestamp_col] = "alert_timestamp"
            if caller_col != "caller_name" and caller_col in result.columns:
                column_mapping[caller_col] = "caller_name"
            if mint_col != "mint" and mint_col in result.columns:
                column_mapping[mint_col] = "mint"
            if side_col != "side" and side_col in result.columns:
                column_mapping[side_col] = "side"

            if column_mapping:
                result = result.rename(columns=column_mapping)

            # Ensure timestamp is datetime
            if "alert_timestamp" in result.columns:
                result["alert_timestamp"] = pd.to_datetime(result["alert_timestamp"], utc=True)

            return result

        except Exception as e:
            logger.error(f"Failed to query DuckDB: {e}")
            raise ValueError(f"Failed to query DuckDB: {e}") from e

    def discover_schemas(self) -> Tuple[Optional[dict], Optional[dict]]:
        """Discover schemas from ClickHouse and DuckDB.

        Returns:
            Tuple of (ClickHouse schema dict, DuckDB schema dict) or (None, None) if not connected
        """
        if not self._connected:
            return None, None
        return self._ch_schema, self._duckdb_schema

    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()


# Global helper instance (singleton pattern)
_helper_instance: Optional[DataAccessHelper] = None


def get_data_helper() -> DataAccessHelper:
    """Get the global DataAccessHelper instance.

    Returns:
        DataAccessHelper instance
    """
    global _helper_instance
    if _helper_instance is None:
        _helper_instance = DataAccessHelper()
    return _helper_instance


def reset_helper() -> None:
    """Reset the global helper instance (useful for testing)."""
    global _helper_instance
    if _helper_instance:
        _helper_instance.close()
    _helper_instance = None

