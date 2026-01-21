"""DuckDB writer adapter for database operations.

This module provides DuckDBWriter for read-write database operations.
It extends DuckDBReader functionality with write operations (INSERT, UPDATE, DELETE, CREATE, etc.).
"""

from typing import Any, Dict, List, Optional

import duckdb
import pandas as pd

from adapters.duckdb_reader import DuckDBReader


class DuckDBWriter(DuckDBReader):
    """Read-write adapter for DuckDB operations.

    Extends DuckDBReader with write capabilities for repositories.
    Supports both read and write operations.
    """

    def __init__(self, database_path: Optional[str] = None):
        """Initialize DuckDBWriter.

        Args:
            database_path: Path to DuckDB database file (None = in-memory)
        """
        # Initialize parent with read_only=False for write access
        super().__init__(database_path=database_path, read_only=False)

    def execute(self, sql: str, params: Optional[List] = None) -> None:
        """Execute SQL statement (INSERT, UPDATE, DELETE, CREATE, etc.).

        Args:
            sql: SQL statement
            params: Optional list of parameters for parameterized query

        Raises:
            RuntimeError: If not connected
            ValueError: If execution fails
        """
        if self._connection is None:
            raise RuntimeError("Not connected to DuckDB. Call connect() first.")

        try:
            if params:
                self._connection.execute(sql, params)
            else:
                self._connection.execute(sql)
        except Exception as e:
            raise ValueError(f"Failed to execute SQL: {e}") from e

    def query(self, sql: str, params: Optional[List] = None) -> List[Dict[str, Any]]:
        """Execute SELECT query and return results as list of dictionaries.

        Args:
            sql: SELECT query
            params: Optional list of parameters for parameterized query

        Returns:
            List of dictionaries (one per row)

        Raises:
            RuntimeError: If not connected
            ValueError: If query fails
        """
        if self._connection is None:
            raise RuntimeError("Not connected to DuckDB. Call connect() first.")

        try:
            if params:
                result = self._connection.execute(sql, params).fetchdf()
            else:
                result = self._connection.execute(sql).fetchdf()

            # Convert DataFrame to list of dicts
            return result.to_dict("records")
        except Exception as e:
            raise ValueError(f"Failed to query DuckDB: {e}") from e

    def execute_many(self, sql: str, params_list: List[List]) -> None:
        """Execute SQL statement multiple times with different parameters.

        Args:
            sql: SQL statement
            params_list: List of parameter lists

        Raises:
            RuntimeError: If not connected
            ValueError: If execution fails
        """
        if self._connection is None:
            raise RuntimeError("Not connected to DuckDB. Call connect() first.")

        try:
            self._connection.executemany(sql, params_list)
        except Exception as e:
            raise ValueError(f"Failed to execute many SQL: {e}") from e

