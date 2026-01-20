"""Rolling volume FeaturePlugin."""

from typing import Any, Dict, List

import pandas as pd

from features.base import FeaturePlugin
from features.time_fence import TimeFenceContext


class RollingVolume(FeaturePlugin):
    """Rolling volume indicator.

    Computes rolling statistics on volume (sum, mean, etc.).
    """

    def __init__(self, name: str = "RollingVolume", version: str = "1.0.0", params: Dict[str, Any] = None):
        """Initialize RollingVolume plugin.

        Args:
            name: Plugin name
            version: Plugin version
            params: Plugin parameters:
                - window: Rolling window size (default: 20)
                - stat: Statistic to compute ('sum', 'mean', 'max', 'min') (default: 'sum')
                - volume_column: Column for volume (default: 'volume')
                - output_column: Output column name (default: 'rolling_volume_{stat}_{window}')
        """
        super().__init__(name, version, params)
        self.window = self.params.get("window", 20)
        self.stat = self.params.get("stat", "sum")
        self.volume_column = self.params.get("volume_column", "volume")
        stat_name = self.stat
        self.output_column = self.params.get(
            "output_column", f"rolling_volume_{stat_name}_{self.window}"
        )
        self._validate_params()

    def _validate_params(self) -> None:
        """Validate RollingVolume parameters."""
        if self.window <= 0:
            raise ValueError(f"RollingVolume window must be > 0, got {self.window}")
        if self.stat not in ["sum", "mean", "max", "min"]:
            raise ValueError(f"stat must be one of ['sum', 'mean', 'max', 'min'], got {self.stat}")

    def compute(self, context: TimeFenceContext) -> pd.DataFrame:
        """Compute rolling volume statistic for current row.

        Args:
            context: TimeFenceContext

        Returns:
            DataFrame with rolling volume column
        """
        # Get window of data
        window_df = context.get_window(self.window, columns=[self.volume_column])

        # Check if we have enough data
        if len(window_df) < self.window:
            # Not enough data - return NaN
            volume_value = pd.NA
        else:
            volumes = window_df[self.volume_column].values
            # Compute statistic
            if self.stat == "sum":
                volume_value = volumes.sum()
            elif self.stat == "mean":
                volume_value = volumes.mean()
            elif self.stat == "max":
                volume_value = volumes.max()
            elif self.stat == "min":
                volume_value = volumes.min()
            else:
                volume_value = pd.NA

        return pd.DataFrame({self.output_column: [volume_value]}, index=[context.current_index])

    def get_output_columns(self) -> List[str]:
        """Get output column names."""
        return [self.output_column]

