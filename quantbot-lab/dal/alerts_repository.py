"""Alerts Repository - Data Access Layer for alert data.

This repository encapsulates all queries for alert data,
isolating schema and backend changes from application logic.
"""

import logging
import os
from datetime import datetime
from typing import Optional

import pandas as pd

from adapters.duckdb_reader import DuckDBReader
from adapters.schema_discovery import get_duckdb_schema
from dal.base import BaseRepository

logger = logging.getLogger(__name__)


class AlertsRepository(BaseRepository):
    """Repository for alert data from DuckDB.

    Encapsulates all queries for alert data, automatically adapting
    to discovered database schemas.
    """

    def __init__(self):
        """Initialize alerts repository."""
        super().__init__()
        self._client: Optional[DuckDBReader] = None
        self._schema: Optional[dict] = None

    def connect(self) -> None:
        """Connect to DuckDB and discover schema."""
        if self._connected:
            return

        # Get connection parameters from environment
        db_path = (
            os.environ.get("QUANTBOT_DUCKDB_PATH")
            or os.environ.get("DUCKDB_PATH")
        )

        if not db_path:
            logger.warning("DUCKDB_PATH not set - alerts repository unavailable")
            super().connect()
            return

        # Convert relative paths to absolute
        db_path = os.path.abspath(db_path)

        # Ensure parent directory exists
        db_dir = os.path.dirname(db_path)
        if db_dir and not os.path.exists(db_dir):
            logger.warning(f"DuckDB parent directory does not exist: {db_dir}")

        logger.info(f"Connecting to DuckDB: {db_path}")
        self._client = DuckDBReader(database_path=db_path, read_only=True)
        self._client.connect()

        # Discover schema and store in client
        self._schema = get_duckdb_schema(self._client._connection)
        self._client._schema = self._schema
        logger.info(f"DuckDB schema discovered: table={self._schema['table_name']}")

        super().connect()

    def close(self) -> None:
        """Close DuckDB connection."""
        if self._client:
            try:
                self._client.close()
            except Exception as e:
                logger.warning(f"Error closing DuckDB connection: {e}")
            self._client = None
        self._schema = None
        super().close()

    def get_alerts(
        self,
        from_time: Optional[datetime] = None,
        to_time: Optional[datetime] = None,
        caller_names: Optional[list[str]] = None,
        mints: Optional[list[str]] = None,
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
        if not self._client:
            logger.warning("DuckDB not configured. Returning empty alerts DataFrame.")
            return pd.DataFrame(
                columns=["id", "caller_name", "mint", "alert_timestamp", "side", "raw_payload"]
            )

        if not self._connected:
            raise RuntimeError("Not connected. Call connect() first.")

        # Use schema-aware query
        schema = self._schema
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
            logger.warning(f"Multiple mints specified, using first: {mint_filter}")

        # Build query using discovered column names
        conditions = []
        params = []

        # Handle timestamp filtering (skip if timestamp column not found)
        if timestamp_col:
            if from_time:
                # Convert datetime to milliseconds if column is trigger_ts_ms
                if timestamp_col.lower().endswith("_ms") or timestamp_col.lower().endswith("_ts_ms"):
                    from_time_ms = int(from_time.timestamp() * 1000)
                    conditions.append(f"{timestamp_col} >= ?")
                    params.append(from_time_ms)
                else:
                    conditions.append(f"{timestamp_col} >= ?")
                    params.append(from_time)

            if to_time:
                # Convert datetime to milliseconds if column is trigger_ts_ms
                if timestamp_col.lower().endswith("_ms") or timestamp_col.lower().endswith("_ts_ms"):
                    to_time_ms = int(to_time.timestamp() * 1000)
                    conditions.append(f"{timestamp_col} <= ?")
                    params.append(to_time_ms)
                else:
                    conditions.append(f"{timestamp_col} <= ?")
                    params.append(to_time)
        else:
            logger.warning("No timestamp column found in schema - skipping time-based filtering")

        if caller_filter:
            conditions.append(f"{caller_col} = ?")
            params.append(caller_filter)

        if mint_filter:
            conditions.append(f"{mint_col} = ?")
            params.append(mint_filter)

        where_clause = " AND ".join(conditions) if conditions else "1=1"
        # Only add ORDER BY if timestamp column exists
        order_by = f" ORDER BY {timestamp_col} ASC" if timestamp_col else ""
        query = f"SELECT * FROM {table_name} WHERE {where_clause}{order_by}"

        try:
            # Execute query
            if params:
                result = self._client._connection.execute(query, params).fetchdf()
            else:
                result = self._client._connection.execute(query).fetchdf()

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
                # Handle milliseconds timestamp (trigger_ts_ms)
                if result["alert_timestamp"].dtype in ["int64", "int32", "float64", "float32"]:
                    # Assume it's milliseconds if it's numeric
                    result["alert_timestamp"] = pd.to_datetime(
                        result["alert_timestamp"], unit="ms", utc=True
                    )
                else:
                    result["alert_timestamp"] = pd.to_datetime(result["alert_timestamp"], utc=True)

            return result

        except Exception as e:
            logger.error(f"Failed to query DuckDB: {e}")
            raise ValueError(f"Failed to query DuckDB: {e}") from e


