"""Candles Repository - Data Access Layer for OHLCV candle data.

This repository encapsulates all queries for OHLCV candle data,
isolating schema and backend changes from application logic.
"""

import logging
import os
from datetime import datetime
from typing import List, Optional

import pandas as pd

from adapters.clickhouse_reader import ClickHouseReader
from adapters.schema_discovery import get_clickhouse_schema
from dal.base import BaseRepository

logger = logging.getLogger(__name__)


class CandlesRepository(BaseRepository):
    """Repository for OHLCV candle data from ClickHouse.

    Encapsulates all queries for candle data, automatically adapting
    to discovered database schemas.
    """

    def __init__(self):
        """Initialize candles repository."""
        super().__init__()
        self._client: Optional[ClickHouseReader] = None
        self._schema: Optional[dict] = None

    def connect(self) -> None:
        """Connect to ClickHouse and discover schema."""
        if self._connected:
            return

        # Get connection parameters from environment
        ch_host = (
            os.environ.get("QUANTBOT_CLICKHOUSE_HOST")
            or os.environ.get("CLICKHOUSE_HOST")
        )

        if not ch_host:
            logger.warning("CLICKHOUSE_HOST not set - candles repository unavailable")
            super().connect()
            return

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
        self._client = ClickHouseReader(
            host=ch_host,
            port=ch_port,
            database=ch_database,
            username=ch_username,
            password=ch_password,
            secure=ch_secure,
        )
        self._client.connect()

        # Discover schema and store in client
        self._schema = get_clickhouse_schema(self._client._client, ch_database)
        self._client._schema = self._schema
        logger.info(f"ClickHouse schema discovered: table={self._schema['table_name']}")

        super().connect()

    def close(self) -> None:
        """Close ClickHouse connection."""
        if self._client:
            try:
                self._client.close()
            except Exception as e:
                logger.warning(f"Error closing ClickHouse connection: {e}")
            self._client = None
        self._schema = None
        super().close()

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
        if not self._client:
            raise RuntimeError(
                "ClickHouse not configured. Set CLICKHOUSE_HOST environment variable."
            )

        if not self._connected:
            raise RuntimeError("Not connected. Call connect() first.")

        # Fetch candles using adapter (which uses discovered schema)
        candle_dict = self._client.get_candle_range(
            tokens=tokens,
            from_time=from_time,
            to_time=to_time,
            interval=interval,
        )

        # Combine all token DataFrames
        candles_list = []
        for token, df in candle_dict.items():
            if not df.empty:
                # Ensure mint column exists
                if "mint" not in df.columns:
                    df["mint"] = token
                # Ensure interval column exists
                if "interval" not in df.columns:
                    df["interval"] = interval
                candles_list.append(df)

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

