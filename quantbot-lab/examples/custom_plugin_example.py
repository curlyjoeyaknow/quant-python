"""Example: Creating a Custom Feature Plugin

This example demonstrates how to:
1. Create a custom FeaturePlugin
2. Register it in the plugin registry
3. Use it in a feature pipeline
4. Test time fence enforcement
"""

import pandas as pd
import numpy as np
from datetime import datetime, timezone, timedelta
from typing import List

from features.base import FeaturePlugin, FeaturePluginRegistry
from features.time_fence import TimeFenceContext, TimeFenceError
from features.executor import FeaturePipelineExecutor


class BollingerBands(FeaturePlugin):
    """Custom plugin: Bollinger Bands indicator.
    
    Bollinger Bands consist of:
    - Middle band: Simple Moving Average
    - Upper band: SMA + (std * num_std)
    - Lower band: SMA - (std * num_std)
    """
    
    def __init__(self, window: int = 20, num_std: float = 2.0):
        """Initialize Bollinger Bands plugin.
        
        Args:
            window: Rolling window size for SMA and std calculation
            num_std: Number of standard deviations for bands
        """
        super().__init__(
            name="bollinger_bands",
            version="1.0.0",
            params={"window": window, "num_std": num_std}
        )
        self.window = window
        self.num_std = num_std
        self._validate_params()
    
    def _validate_params(self) -> None:
        """Validate plugin parameters."""
        if self.window < 2:
            raise ValueError("window must be >= 2")
        if self.num_std <= 0:
            raise ValueError("num_std must be > 0")
    
    def compute(self, context: TimeFenceContext) -> pd.DataFrame:
        """Compute Bollinger Bands for current row.
        
        Args:
            context: Time fence context with access to historical data
            
        Returns:
            DataFrame with bb_middle, bb_upper, bb_lower columns
        """
        # Get historical window (safe - no future access)
        window_df = context.get_window(lookback=self.window)
        
        if len(window_df) < self.window:
            # Not enough data yet - return NaN
            return pd.DataFrame({
                'bb_middle': [np.nan],
                'bb_upper': [np.nan],
                'bb_lower': [np.nan],
                'bb_width': [np.nan],
            }, index=[context.current_index])
        
        # Calculate middle band (SMA)
        close_prices = window_df['close']
        middle = close_prices.mean()
        
        # Calculate standard deviation
        std = close_prices.std()
        
        # Calculate upper and lower bands
        upper = middle + (self.num_std * std)
        lower = middle - (self.num_std * std)
        
        # Calculate band width (normalized)
        width = (upper - lower) / middle if middle > 0 else 0
        
        # Return as DataFrame
        return pd.DataFrame({
            'bb_middle': [middle],
            'bb_upper': [upper],
            'bb_lower': [lower],
            'bb_width': [width],
        }, index=[context.current_index])
    
    def get_output_columns(self) -> List[str]:
        """Get output column names."""
        return ['bb_middle', 'bb_upper', 'bb_lower', 'bb_width']


class PricePosition(FeaturePlugin):
    """Custom plugin: Price position relative to Bollinger Bands.
    
    Calculates where the current price sits within the bands:
    - 0.0 = at lower band
    - 0.5 = at middle band
    - 1.0 = at upper band
    """
    
    def __init__(self):
        """Initialize Price Position plugin."""
        super().__init__(
            name="price_position",
            version="1.0.0",
            params={}
        )
    
    def compute(self, context: TimeFenceContext) -> pd.DataFrame:
        """Compute price position within bands."""
        current_row = context.current_row
        
        # Check if Bollinger Bands columns exist
        required_cols = ['bb_upper', 'bb_lower', 'close']
        if not all(col in current_row.index for col in required_cols):
            return pd.DataFrame({
                'price_position': [np.nan],
            }, index=[context.current_index])
        
        upper = current_row['bb_upper']
        lower = current_row['bb_lower']
        close = current_row['close']
        
        # Calculate position (0 to 1)
        if pd.isna(upper) or pd.isna(lower) or upper == lower:
            position = np.nan
        else:
            position = (close - lower) / (upper - lower)
            # Clamp to [0, 1] range
            position = max(0.0, min(1.0, position))
        
        return pd.DataFrame({
            'price_position': [position],
        }, index=[context.current_index])
    
    def get_output_columns(self) -> List[str]:
        """Get output column names."""
        return ['price_position']


def create_sample_data(num_rows: int = 100) -> pd.DataFrame:
    """Create sample OHLCV data."""
    start_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
    timestamps = [start_time + timedelta(minutes=5*i) for i in range(num_rows)]
    
    # Generate price data with trend
    base_price = 100.0
    trend = np.linspace(0, 10, num_rows)
    noise = np.random.normal(0, 1, num_rows)
    close_prices = base_price + trend + noise
    
    return pd.DataFrame({
        'timestamp': timestamps,
        'open': close_prices,
        'high': close_prices + 1,
        'low': close_prices - 1,
        'close': close_prices,
        'volume': np.random.uniform(1000, 2000, num_rows),
    })


def test_time_fence_enforcement():
    """Test that Time Fence API prevents future data access."""
    print("\n[Test] Time Fence Enforcement")
    print("-" * 60)
    
    # Create test data
    test_df = pd.DataFrame({
        'close': range(100),
        'volume': [1000] * 100
    })
    
    # Create context at row 50
    context = TimeFenceContext(test_df, current_index=50)
    
    # Test 1: Historical access (should work)
    print("✓ Test 1: Historical access")
    try:
        window = context.get_window(lookback=20)
        print(f"  Successfully accessed {len(window)} historical rows")
    except TimeFenceError as e:
        print(f"  ✗ Unexpected error: {e}")
    
    # Test 2: Current row access (should work)
    print("✓ Test 2: Current row access")
    try:
        current = context.current_row
        print(f"  Successfully accessed current row: close={current['close']}")
    except Exception as e:
        print(f"  ✗ Unexpected error: {e}")
    
    # Test 3: Future access attempt (should fail)
    print("✓ Test 3: Future access prevention")
    try:
        # Attempting to access future data
        future = context.get_value('close', offset=1)
        print(f"  ✗ FAILED: Future access was allowed! Value={future}")
    except TimeFenceError as e:
        print(f"  ✓ SUCCESS: Future access prevented: {e}")
    
    # Test 4: Negative lookback (should fail)
    print("✓ Test 4: Negative lookback prevention")
    try:
        future_window = context.get_window(lookback=-10)
        print(f"  ✗ FAILED: Negative lookback was allowed!")
    except TimeFenceError as e:
        print(f"  ✓ SUCCESS: Negative lookback prevented: {e}")
    
    print("-" * 60)


def main():
    """Run custom plugin example."""
    print("=" * 60)
    print("Custom Feature Plugin Example")
    print("=" * 60)
    
    # Step 1: Register custom plugins
    print("\n[1] Registering custom plugins...")
    FeaturePluginRegistry.register("BollingerBands", BollingerBands)
    FeaturePluginRegistry.register("PricePosition", PricePosition)
    
    print(f"Registered plugins: {FeaturePluginRegistry.list_plugins()}")
    
    # Step 2: Create sample data
    print("\n[2] Creating sample data...")
    candles_df = create_sample_data(num_rows=100)
    print(f"Created {len(candles_df)} candles")
    
    # Step 3: Create plugin instances
    print("\n[3] Creating plugin instances...")
    bb_plugin = BollingerBands(window=20, num_std=2.0)
    pos_plugin = PricePosition()
    
    print(f"Plugin 1: {bb_plugin}")
    print(f"  Output columns: {bb_plugin.get_output_columns()}")
    print(f"  Metadata: {bb_plugin.get_metadata()}")
    
    print(f"\nPlugin 2: {pos_plugin}")
    print(f"  Output columns: {pos_plugin.get_output_columns()}")
    
    # Step 4: Execute feature pipeline
    print("\n[4] Executing feature pipeline...")
    executor = FeaturePipelineExecutor()
    executor._plugins = [bb_plugin, pos_plugin]
    
    features_df = executor.execute(candles_df)
    
    print(f"Features computed: {len(features_df)} rows")
    print(f"New columns: {[col for col in features_df.columns if col not in candles_df.columns]}")
    
    # Step 5: Display results
    print("\n[5] Sample results (last 10 rows):")
    display_cols = ['timestamp', 'close', 'bb_lower', 'bb_middle', 'bb_upper', 
                    'bb_width', 'price_position']
    print(features_df[display_cols].tail(10).to_string())
    
    # Step 6: Analyze results
    print("\n[6] Analysis:")
    
    # Count positions
    valid_positions = features_df['price_position'].dropna()
    if len(valid_positions) > 0:
        below_middle = (valid_positions < 0.5).sum()
        above_middle = (valid_positions >= 0.5).sum()
        
        print(f"Price position distribution:")
        print(f"  Below middle band: {below_middle} ({below_middle/len(valid_positions)*100:.1f}%)")
        print(f"  Above middle band: {above_middle} ({above_middle/len(valid_positions)*100:.1f}%)")
        
        # Identify extremes
        at_upper = (valid_positions > 0.9).sum()
        at_lower = (valid_positions < 0.1).sum()
        print(f"\nExtremes:")
        print(f"  Near upper band (>0.9): {at_upper}")
        print(f"  Near lower band (<0.1): {at_lower}")
        
        # Band width statistics
        valid_width = features_df['bb_width'].dropna()
        if len(valid_width) > 0:
            print(f"\nBand width statistics:")
            print(f"  Mean: {valid_width.mean():.4f}")
            print(f"  Min: {valid_width.min():.4f}")
            print(f"  Max: {valid_width.max():.4f}")
    
    # Step 7: Test time fence enforcement
    test_time_fence_enforcement()
    
    print("\n" + "=" * 60)
    print("Example completed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    main()

