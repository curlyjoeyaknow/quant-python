"""Time Fence API: Prevents future data access in feature computation.

This module provides TimeFenceContext which ensures that FeaturePlugins
can only access data up to the current timestamp, preventing lookahead bias.
"""

import logging
from typing import Dict, List, Optional

import pandas as pd

logger = logging.getLogger(__name__)


class TimeFenceError(Exception):
    """Raised when Time Fence API detects future data access."""

    pass


class TimeFenceContext:
    """Context object that enforces causal constraints on data access.

    Provides access to:
    - Current row (candle at time t)
    - Rolling windows ending at current index
    - Precomputed feature columns up to current index

    Prevents access to:
    - Future rows (after current index)
    - Raw dataframes (must use provided accessors)
    """

    def __init__(
        self,
        candles_df: pd.DataFrame,
        current_index: int,
        features_df: Optional[pd.DataFrame] = None,
    ):
        """Initialize TimeFenceContext.

        Args:
            candles_df: Full candles DataFrame (immutable reference)
            current_index: Current row index (0-based)
            features_df: Optional DataFrame with precomputed features (immutable reference)

        Raises:
            ValueError: If current_index is out of bounds
        """
        if current_index < 0 or current_index >= len(candles_df):
            raise ValueError(f"current_index {current_index} out of bounds [0, {len(candles_df)})")

        self._candles_df = candles_df.copy()  # Immutable copy
        self._features_df = features_df.copy() if features_df is not None else None
        self._current_index = current_index
        self._max_index = len(candles_df) - 1

        # Validate index is within bounds
        if self._current_index > self._max_index:
            raise ValueError(f"current_index {self._current_index} exceeds max_index {self._max_index}")

    @property
    def current_index(self) -> int:
        """Get current row index."""
        return self._current_index

    @property
    def current_row(self) -> pd.Series:
        """Get current row (candle at time t).

        Returns:
            Series with current candle data + features

        Raises:
            TimeFenceError: If trying to access future data
        """
        return self._get_row(self._current_index)

    @property
    def current_timestamp(self) -> pd.Timestamp:
        """Get current timestamp."""
        # Check if timestamp is in columns
        if "timestamp" in self._candles_df.columns:
            return pd.to_datetime(self._candles_df.iloc[self._current_index]["timestamp"])
        # Check if DataFrame has DatetimeIndex
        if isinstance(self._candles_df.index, pd.DatetimeIndex):
            return self._candles_df.index[self._current_index]
        # Fallback: try to get from index name or use current_index
        if hasattr(self._candles_df.index, 'name') and self._candles_df.index.name == 'timestamp':
            return pd.to_datetime(self._candles_df.index[self._current_index])
        # Last resort: use current_index as timestamp (for testing)
        return pd.Timestamp(self._current_index)

    def get_window(self, window_size: int, columns: Optional[List[str]] = None) -> pd.DataFrame:
        """Get rolling window ending at current index.

        Args:
            window_size: Number of rows to include (including current row)
            columns: Optional list of columns to include (None = all columns)

        Returns:
            DataFrame with window_size rows ending at current_index

        Raises:
            TimeFenceError: If window extends beyond current_index
            ValueError: If window_size is invalid
        """
        if window_size <= 0:
            raise ValueError(f"window_size must be > 0, got {window_size}")

        start_index = max(0, self._current_index - window_size + 1)
        end_index = self._current_index + 1

        # Validate no future access
        if end_index > self._current_index + 1:
            raise TimeFenceError(
                f"Cannot access future data: window end_index {end_index} > current_index {self._current_index}"
            )

        # Get window from candles
        window_df = self._candles_df.iloc[start_index:end_index].copy()

        # Add features if available
        if self._features_df is not None and len(self._features_df) > 0:
            feature_window = self._features_df.iloc[start_index:end_index].copy()
            # Merge features (features may have fewer columns)
            for col in feature_window.columns:
                if col not in window_df.columns:
                    window_df[col] = feature_window[col].values

        # Filter columns if specified
        if columns:
            available_cols = [col for col in columns if col in window_df.columns]
            window_df = window_df[available_cols]

        return window_df

    def get_history(self, lookback: int, columns: Optional[List[str]] = None) -> pd.DataFrame:
        """Get historical data up to current index.

        Args:
            lookback: Number of rows to look back (including current row)
            columns: Optional list of columns to include

        Returns:
            DataFrame with lookback rows ending at current_index

        Raises:
            TimeFenceError: If lookback extends beyond current_index
        """
        return self.get_window(lookback, columns)

    def _get_row(self, index: int) -> pd.Series:
        """Get row at specific index (internal method with bounds checking).

        Args:
            index: Row index

        Returns:
            Series with row data

        Raises:
            TimeFenceError: If index > current_index (future access)
            IndexError: If index out of bounds
        """
        if index > self._current_index:
            raise TimeFenceError(
                f"Cannot access future data: index {index} > current_index {self._current_index}"
            )

        if index < 0 or index > self._max_index:
            raise IndexError(f"Index {index} out of bounds [0, {self._max_index}]")

        # Combine candles and features
        row = self._candles_df.iloc[index].copy()

        if self._features_df is not None and index < len(self._features_df):
            feature_row = self._features_df.iloc[index]
            # Add features that don't exist in candles
            for col in feature_row.index:
                if col not in row.index:
                    row[col] = feature_row[col]

        return row

    def has_column(self, column_name: str) -> bool:
        """Check if column exists in current context.

        Args:
            column_name: Column name to check

        Returns:
            True if column exists in candles or features
        """
        return (
            column_name in self._candles_df.columns
            or (self._features_df is not None and column_name in self._features_df.columns)
        )

    def get_column(self, column_name: str) -> pd.Series:
        """Get column values up to current index.

        Args:
            column_name: Column name

        Returns:
            Series with column values up to current_index

        Raises:
            KeyError: If column not found
            TimeFenceError: If trying to access future data
        """
        if column_name in self._candles_df.columns:
            return self._candles_df[column_name].iloc[: self._current_index + 1]
        elif self._features_df is not None and column_name in self._features_df.columns:
            return self._features_df[column_name].iloc[: self._current_index + 1]
        else:
            raise KeyError(f"Column '{column_name}' not found in candles or features")

    def __repr__(self) -> str:
        """String representation of context."""
        return f"TimeFenceContext(index={self._current_index}/{self._max_index}, timestamp={self.current_timestamp})"

