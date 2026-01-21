"""Simulator Time Fence API - ensures causal accessor pattern in simulator.

This module provides simulator-specific time fence utilities to ensure
that all data access follows causal constraints (no lookahead).
"""

import logging
from typing import Optional

import pandas as pd

from features.time_fence import TimeFenceContext, TimeFenceError

logger = logging.getLogger(__name__)


class SimulatorTimeFence:
    """Time Fence wrapper for simulator context.
    
    Ensures that simulator operations only access data up to the current
    timestamp, preventing lookahead bias. This wraps the TimeFenceContext
    and provides simulator-specific validation.
    """
    
    def __init__(
        self,
        candles_df: pd.DataFrame,
        features_df: pd.DataFrame,
        current_index: int,
    ):
        """Initialize SimulatorTimeFence.
        
        Args:
            candles_df: Full candles DataFrame
            features_df: Features DataFrame
            current_index: Current candle index (0-based)
        """
        self.candles_df = candles_df
        self.features_df = features_df
        self.current_index = current_index
        self._context = TimeFenceContext(
            candles_df=candles_df,
            current_index=current_index,
            features_df=features_df,
        )
    
    @property
    def context(self) -> TimeFenceContext:
        """Get underlying TimeFenceContext."""
        return self._context
    
    @property
    def current_timestamp(self) -> pd.Timestamp:
        """Get current timestamp."""
        return self._context.current_timestamp
    
    def validate_no_lookahead(self, data_access: str = "") -> None:
        """Validate that no future data is being accessed.
        
        Args:
            data_access: Description of data access operation
        
        Raises:
            TimeFenceError: If lookahead is detected
        """
        # This is handled by TimeFenceContext automatically
        # This method is for explicit validation checks
        if self.current_index < 0:
            raise TimeFenceError(f"Invalid current_index: {self.current_index}")
        
        max_index = len(self.candles_df) - 1
        if self.current_index > max_index:
            raise TimeFenceError(
                f"current_index {self.current_index} exceeds max_index {max_index}"
            )
        
        logger.debug(
            f"Time Fence validation: index={self.current_index}/{max_index}, "
            f"timestamp={self.current_timestamp}, access={data_access}"
        )
    
    def get_current_candle(self) -> pd.Series:
        """Get current candle data (no lookahead).
        
        Returns:
            Current candle as Series
        
        Raises:
            TimeFenceError: If trying to access future data
        """
        self.validate_no_lookahead("get_current_candle")
        return self._context.current_row
    
    def get_current_features(self) -> pd.Series:
        """Get current features (no lookahead).
        
        Returns:
            Current row as Series (includes both candles and features).
            This returns the combined row from TimeFenceContext which merges
            candles and features together.
        
        Raises:
            TimeFenceError: If trying to access future data
        """
        self.validate_no_lookahead("get_current_features")
        # Note: current_row returns combined candles + features row
        # This is the intended behavior - plugins need access to both
        return self._context.current_row
    
    def get_window(self, window_size: int, columns: Optional[list[str]] = None) -> pd.DataFrame:
        """Get rolling window ending at current index.
        
        Args:
            window_size: Number of rows to include
            columns: Optional list of columns
        
        Returns:
            DataFrame with window data (no future rows)
        
        Raises:
            TimeFenceError: If window extends beyond current index
        """
        self.validate_no_lookahead(f"get_window({window_size})")
        return self._context.get_window(window_size, columns)
    
    def __repr__(self) -> str:
        """String representation."""
        return (
            f"SimulatorTimeFence(index={self.current_index}/"
            f"{len(self.candles_df)-1}, timestamp={self.current_timestamp})"
        )

