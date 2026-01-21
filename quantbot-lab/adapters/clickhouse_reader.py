"""ClickHouse read-only adapter for OHLCV data.

This module provides ClickHouseReader for reading OHLCV candle data
from ClickHouse. All operations are read-only (SELECT only).
"""

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Dict, List, Optional

import pandas as pd
import clickhouse_connect

logger = logging.getLogger(__name__)

from adapters.base import Reader, retry_on_error
from contracts.schemas import CoverageReport

# Valid candle intervals (whitelist for SQL injection prevention)
VALID_INTERVALS = {"1m", "5m", "15m", "1h", "4h", "1d"}


class ClickHouseReader(Reader):
    """Read-only adapter for OHLCV data from ClickHouse."""

    def __init__(
        self,
        host: str = "localhost",
        port: int = 8123,
        database: str = "default",
        username: Optional[str] = None,
        password: Optional[str] = None,
        secure: bool = False,
    ):
        """Initialize ClickHouseReader.

        Args:
            host: ClickHouse host
            port: ClickHouse port
            database: ClickHouse database name
            username: ClickHouse username (optional)
            password: ClickHouse password (optional)
            secure: Use secure connection (HTTPS)
        """
        self.host = host
        self.port = port
        self.database = database
        self.username = username
        self.password = password
        self.secure = secure
        self._client: Optional[clickhouse_connect.driver.Client] = None

    def connect(self) -> None:
        """Establish connection to ClickHouse."""
        if self._client is None:
            self._client = clickhouse_connect.get_client(
                host=self.host,
                port=self.port,
                database=self.database,
                username=self.username,
                password=self.password,
                secure=self.secure,
            )

    def close(self) -> None:
        """Close connection to ClickHouse."""
        if self._client is not None:
            self._client.close()
            self._client = None

    @retry_on_error(max_retries=3, delay=1.0)
    def get_candles(
        self,
        token: str,
        from_time: datetime,
        to_time: datetime,
        interval: str = "5m",
    ) -> pd.DataFrame:
        """Get OHLCV candles for a single token.

        Args:
            token: Token mint address
            from_time: Start timestamp (UTC)
            to_time: End timestamp (UTC)
            interval: Candle interval (e.g., '1m', '5m', '1h', '1d')

        Returns:
            DataFrame with columns: timestamp, mint, open, high, low, close, volume, interval

        Raises:
            RuntimeError: If not connected
            ValueError: If query fails
        """
        if self._client is None:
            raise RuntimeError("Not connected to ClickHouse. Call connect() first.")

        # Validate interval to prevent SQL injection
        if interval not in VALID_INTERVALS:
            raise ValueError(f"Invalid interval: {interval}. Must be one of {VALID_INTERVALS}")

        # Use schema if available, otherwise use defaults
        schema = getattr(self, "_schema", None)
        if schema and schema.get("table_name"):
            # Use discovered table name
            # If table name contains interval pattern (like candles_5m), try to use it
            base_table = schema["table_name"]
            # Check if table name already includes interval
            if interval in base_table or "_" not in base_table:
                table_name = base_table
            else:
                # Try interval-based naming (candles_5m, ohlcv_5m, etc.)
                # Extract base name and append interval
                if "_" in base_table:
                    base_name = base_table.rsplit("_", 1)[0]
                    table_name = f"{base_name}_{interval}"
                else:
                    table_name = f"{base_table}_{interval}"
            
            timestamp_col = schema["timestamp_column"]
            mint_col = schema["mint_column"]
            open_col = schema["price_columns"].get("open", "open")
            high_col = schema["price_columns"].get("high", "high")
            low_col = schema["price_columns"].get("low", "low")
            close_col = schema["price_columns"].get("close", "close")
            volume_col = schema["volume_column"]
        else:
            # Default schema (fallback)
            table_name = f"candles_{interval}"
            timestamp_col = "timestamp"
            mint_col = "mint"
            open_col = "open"
            high_col = "high"
            low_col = "low"
            close_col = "close"
            volume_col = "volume"

        # Build SELECT query using discovered column names (read-only)
        query = f"""
        SELECT
            {timestamp_col} as timestamp,
            {mint_col} as mint,
            {open_col} as open,
            {high_col} as high,
            {low_col} as low,
            {close_col} as close,
            {volume_col} as volume,
            '{interval}' as interval
        FROM {table_name}
        WHERE {mint_col} = %(mint)s
          AND {timestamp_col} >= %(from_time)s
          AND {timestamp_col} <= %(to_time)s
        ORDER BY {timestamp_col} ASC
        """

        try:
            result = self._client.query(
                query,
                parameters={
                    "mint": token,
                    "from_time": from_time,
                    "to_time": to_time,
                },
            )
            df = result.result_df

            # Ensure timestamp column is datetime
            if "timestamp" in df.columns:
                df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)

            return df

        except Exception as e:
            raise ValueError(f"Failed to query ClickHouse: {e}") from e

    @retry_on_error(max_retries=3, delay=1.0)
    def get_candle_range(
        self,
        tokens: List[str],
        from_time: datetime,
        to_time: datetime,
        interval: str = "5m",
        max_workers: Optional[int] = None,
    ) -> Dict[str, pd.DataFrame]:
        """Get OHLCV candles for multiple tokens (parallel execution).

        Args:
            tokens: List of token mint addresses
            from_time: Start timestamp (UTC)
            to_time: End timestamp (UTC)
            interval: Candle interval
            max_workers: Maximum number of parallel workers (default: min(32, len(tokens) + 4))

        Returns:
            Dictionary mapping token mint to DataFrame

        Raises:
            RuntimeError: If not connected
        """
        if self._client is None:
            raise RuntimeError("Not connected to ClickHouse. Call connect() first.")

        if not tokens:
            return {}

        # Sort tokens for deterministic iteration (contract compliance)
        sorted_tokens = sorted(tokens)
        
        # Use parallel execution for multiple tokens
        if len(sorted_tokens) == 1:
            # Single token - no need for parallel execution
            token = sorted_tokens[0]
            try:
                df = self.get_candles(token, from_time, to_time, interval)
                return {token: df}
            except Exception as e:
                logger.warning(f"Failed to load candles for {token}: {e}")
                return {token: pd.DataFrame()}

        # Parallel execution for multiple tokens
        results = {}
        if max_workers is None:
            max_workers = min(32, len(sorted_tokens) + 4)

        def fetch_candles(token: str) -> tuple[str, pd.DataFrame]:
            """Fetch candles for a single token."""
            try:
                df = self.get_candles(token, from_time, to_time, interval)
                return (token, df)
            except Exception as e:
                logger.warning(f"Failed to load candles for {token}: {e}")
                return (token, pd.DataFrame())

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all tasks
            future_to_token = {
                executor.submit(fetch_candles, token): token for token in sorted_tokens
            }

            # Collect results as they complete
            for future in as_completed(future_to_token):
                token, df = future.result()
                results[token] = df

        return results

    @retry_on_error(max_retries=3, delay=1.0)
    def check_data_coverage(
        self,
        tokens: List[str],
        from_time: datetime,
        to_time: datetime,
        interval: str = "5m",
    ) -> CoverageReport:
        """Check data coverage for tokens in time range.

        Args:
            tokens: List of token mint addresses
            from_time: Start timestamp (UTC)
            to_time: End timestamp (UTC)

        Returns:
            CoverageReport with coverage statistics

        Raises:
            RuntimeError: If not connected
        """
        if self._client is None:
            raise RuntimeError("Not connected to ClickHouse. Call connect() first.")

        # Validate interval
        if interval not in VALID_INTERVALS:
            raise ValueError(f"Invalid interval: {interval}. Must be one of {VALID_INTERVALS}")

        # Calculate expected number of candles based on interval
        total_seconds = (to_time - from_time).total_seconds()
        interval_seconds = {
            "1m": 60,
            "5m": 300,
            "15m": 900,
            "1h": 3600,
            "4h": 14400,
            "1d": 86400,
        }[interval]
        expected_candles = int(total_seconds / interval_seconds)

        gaps = []
        duplicates = 0
        outliers = 0
        total_actual_candles = 0

        # Check coverage for each token (sort for determinism)
        for token in sorted(tokens):
            try:
                df = self.get_candles(token, from_time, to_time, interval=interval)
                actual_candles = len(df)

                if actual_candles > 0:
                    total_actual_candles += actual_candles

                    # Check for gaps (simplified - would need more sophisticated logic)
                    if actual_candles < expected_candles * 0.95:  # 95% threshold
                        gaps.append(
                            {
                                "token": token,
                                "expected": expected_candles,
                                "actual": actual_candles,
                                "coverage": actual_candles / expected_candles * 100,
                            }
                        )

                    # Check for duplicates
                    if df.duplicated(subset=["timestamp"]).any():
                        duplicates += df.duplicated(subset=["timestamp"]).sum()

            except Exception:
                # Token has no data
                gaps.append(
                    {
                        "token": token,
                        "expected": expected_candles,
                        "actual": 0,
                        "coverage": 0.0,
                    }
                )

        # Calculate overall coverage percentage
        total_expected = expected_candles * len(tokens)
        coverage_percentage = (
            (total_actual_candles / total_expected * 100) if total_expected > 0 else 0.0
        )

        from contracts.schemas import CoverageReport

        return CoverageReport(
            tokens=tokens,
            start_ts=from_time,
            end_ts=to_time,
            coverage_percentage=coverage_percentage,
            gaps=gaps,
            duplicates=duplicates,
            outliers=outliers,
        )

