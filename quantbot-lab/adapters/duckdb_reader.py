"""DuckDB read-only adapter for alerts.

This module provides DuckDBReader for reading alerts from DuckDB.
All operations are read-only (SELECT only).
"""

from datetime import datetime
from typing import Dict, List, Optional

import duckdb
import pandas as pd

from adapters.base import Reader
from contracts.schemas import Alert


class AlertFilters:
    """Filters for querying alerts."""

    def __init__(
        self,
        from_time: Optional[datetime] = None,
        to_time: Optional[datetime] = None,
        caller_name: Optional[str] = None,
        mint: Optional[str] = None,
    ):
        """Initialize alert filters.

        Args:
            from_time: Start timestamp (UTC)
            to_time: End timestamp (UTC)
            caller_name: Filter by caller name
            mint: Filter by token mint address
        """
        self.from_time = from_time
        self.to_time = to_time
        self.caller_name = caller_name
        self.mint = mint


class DuckDBReader(Reader):
    """Read-only adapter for alerts from DuckDB."""

    def __init__(self, database_path: Optional[str] = None, read_only: bool = True):
        """Initialize DuckDBReader.

        Args:
            database_path: Path to DuckDB database file (None = in-memory)
            read_only: Ensure read-only access (default: True)
        """
        self.database_path = database_path
        self.read_only = read_only
        self._connection: Optional[duckdb.DuckDBPyConnection] = None

    def connect(self) -> None:
        """Establish connection to DuckDB."""
        if self._connection is None:
            if self.database_path:
                # File-based database
                self._connection = duckdb.connect(
                    self.database_path, read_only=self.read_only
                )
            else:
                # In-memory database
                self._connection = duckdb.connect(":memory:", read_only=self.read_only)

    def close(self) -> None:
        """Close connection to DuckDB."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def get_alerts(self, filters: AlertFilters) -> pd.DataFrame:
        """Get alerts from DuckDB based on filters.

        Args:
            filters: AlertFilters with query parameters

        Returns:
            DataFrame with alert records

        Raises:
            RuntimeError: If not connected
            ValueError: If query fails
        """
        if self._connection is None:
            raise RuntimeError("Not connected to DuckDB. Call connect() first.")

        # Use schema if available, otherwise use defaults
        schema = getattr(self, "_schema", None)
        if schema:
            table_name = schema["table_name"]
            timestamp_col = schema["timestamp_column"]
            caller_col = schema["caller_column"]
            mint_col = schema["mint_column"]
        else:
            # Default schema (fallback)
            table_name = "alerts"
            timestamp_col = "alert_timestamp"
            caller_col = "caller_name"
            mint_col = "mint"

        # Build SELECT query (read-only)
        # DuckDB supports parameterized queries using ? placeholders
        conditions = []
        params = []

        if filters.from_time:
            conditions.append(f"{timestamp_col} >= ?")
            params.append(filters.from_time)

        if filters.to_time:
            conditions.append(f"{timestamp_col} <= ?")
            params.append(filters.to_time)

        if filters.caller_name:
            conditions.append(f"{caller_col} = ?")
            params.append(filters.caller_name)

        if filters.mint:
            conditions.append(f"{mint_col} = ?")
            params.append(filters.mint)

        where_clause = " AND ".join(conditions) if conditions else "1=1"
        query = f"SELECT * FROM {table_name} WHERE {where_clause} ORDER BY {timestamp_col} ASC"

        try:
            # Execute parameterized query
            if params:
                result = self._connection.execute(query, params).fetchdf()
            else:
                result = self._connection.execute(query).fetchdf()

            # Ensure timestamp column is datetime
            if "alert_timestamp" in result.columns:
                result["alert_timestamp"] = pd.to_datetime(result["alert_timestamp"], utc=True)

            return result

        except Exception as e:
            raise ValueError(f"Failed to query DuckDB: {e}") from e

    def query_alerts(self, query: str) -> pd.DataFrame:
        """Execute custom SQL query on alerts (read-only).

        Args:
            query: SQL SELECT query

        Returns:
            DataFrame with query results

        Raises:
            RuntimeError: If not connected
            ValueError: If query is not SELECT-only or query fails
        """
        if self._connection is None:
            raise RuntimeError("Not connected to DuckDB. Call connect() first.")

        # Validate query is SELECT-only (basic check)
        query_upper = query.strip().upper()
        
        # Check for dangerous keywords first (before SELECT check)
        dangerous_keywords = ["INSERT", "UPDATE", "DELETE", "DROP", "CREATE", "ALTER", "TRUNCATE"]
        for keyword in dangerous_keywords:
            if keyword in query_upper:
                raise ValueError(f"Query contains forbidden keyword: {keyword} (read-only mode)")
        
        # Then check if it's a SELECT query
        if not query_upper.startswith("SELECT"):
            raise ValueError("Only SELECT queries are allowed (read-only mode)")

        try:
            result = self._connection.execute(query).fetchdf()
            return result

        except Exception as e:
            raise ValueError(f"Failed to execute query: {e}") from e

