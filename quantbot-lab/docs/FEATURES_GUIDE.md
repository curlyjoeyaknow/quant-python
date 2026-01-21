# Feature Engineering Guide

## Overview

The Feature/Path Builder layer provides a plugin-based system for computing technical indicators and features from OHLCV candles. All feature computation enforces **time safety** through the Time Fence API, preventing any lookahead bias.

## Quick Start

### Basic Feature Pipeline

```python
from features.executor import FeaturePipelineExecutor
from features.plugins import SMA, EMA, RSI
import pandas as pd

# Create sample candles DataFrame
candles_df = pd.DataFrame({
    'timestamp': pd.date_range('2024-01-01', periods=100, freq='5min'),
    'open': [100 + i for i in range(100)],
    'high': [102 + i for i in range(100)],
    'low': [98 + i for i in range(100)],
    'close': [101 + i for i in range(100)],
    'volume': [1000] * 100,
})

# Create feature plugins
plugins = [
    SMA(window=20),
    SMA(window=50),
    EMA(window=12),
    RSI(window=14),
]

# Execute feature pipeline
executor = FeaturePipelineExecutor()
executor._plugins = plugins
features_df = executor.execute(candles_df)

print(features_df.columns)
# ['timestamp', 'open', 'high', 'low', 'close', 'volume', 
#  'sma_20', 'sma_50', 'ema_12', 'rsi_14']
```

### Write Features to Parquet

```python
from pathlib import Path

# Write features to Parquet file
result = executor.write_features(
    features_df=features_df,
    output_file=Path("derived/features.parquet"),
    schema_version="1.0"
)

print(f"Written: {result['file_path']}")
print(f"Fingerprint: {result['fingerprint'][:16]}...")
print(f"Rows: {result['row_count']}")
```

## Available Feature Plugins

### 1. Simple Moving Average (SMA)

Computes rolling average of close prices.

```python
from features.plugins import SMA

plugin = SMA(window=20)
# Output columns: ['sma_20']
```

**Parameters:**
- `window` (int): Rolling window size (default: 20)

**Use Cases:**
- Trend identification
- Support/resistance levels
- Crossover strategies

### 2. Exponential Moving Average (EMA)

Computes exponentially weighted moving average.

```python
from features.plugins import EMA

plugin = EMA(window=12, adjust=False)
# Output columns: ['ema_12']
```

**Parameters:**
- `window` (int): EMA period (default: 12)
- `adjust` (bool): Use adjusted EMA calculation (default: False)

**Use Cases:**
- Faster trend detection than SMA
- MACD calculation
- Dynamic support/resistance

### 3. Relative Strength Index (RSI)

Measures momentum and overbought/oversold conditions.

```python
from features.plugins import RSI

plugin = RSI(window=14)
# Output columns: ['rsi_14']
```

**Parameters:**
- `window` (int): RSI period (default: 14)

**Interpretation:**
- RSI > 70: Overbought
- RSI < 30: Oversold
- RSI = 50: Neutral

**Use Cases:**
- Momentum analysis
- Divergence detection
- Entry/exit timing

### 4. MACD (Moving Average Convergence Divergence)

Trend-following momentum indicator.

```python
from features.plugins import MACD

plugin = MACD(fast=12, slow=26, signal=9)
# Output columns: ['macd', 'macd_signal', 'macd_histogram']
```

**Parameters:**
- `fast` (int): Fast EMA period (default: 12)
- `slow` (int): Slow EMA period (default: 26)
- `signal` (int): Signal line period (default: 9)

**Components:**
- `macd`: Fast EMA - Slow EMA
- `macd_signal`: EMA of MACD line
- `macd_histogram`: MACD - Signal

**Use Cases:**
- Trend changes
- Momentum shifts
- Crossover signals

### 5. VWAP (Volume Weighted Average Price)

Average price weighted by volume.

```python
from features.plugins import VWAP

plugin = VWAP()
# Output columns: ['vwap']
```

**Parameters:** None

**Calculation:**
- VWAP = Σ(Price × Volume) / Σ(Volume)
- Uses typical price: (High + Low + Close) / 3

**Use Cases:**
- Intraday benchmarking
- Institutional order execution
- Support/resistance levels

### 6. Rolling Volume

Rolling volume statistics.

```python
from features.plugins import RollingVolume

plugin = RollingVolume(window=20)
# Output columns: ['rolling_volume_mean', 'rolling_volume_std']
```

**Parameters:**
- `window` (int): Rolling window size (default: 20)

**Use Cases:**
- Volume trend analysis
- Liquidity assessment
- Breakout confirmation

### 7. Drawdown from Peak

Tracks drawdown from running peak.

```python
from features.plugins import DrawdownFromPeak

plugin = DrawdownFromPeak()
# Output columns: ['drawdown_from_peak', 'running_peak']
```

**Parameters:** None

**Calculation:**
- Tracks highest price seen so far
- Calculates percentage drawdown from peak

**Use Cases:**
- Risk management
- Stop loss placement
- Trend strength

### 8. Volatility

Rolling volatility indicators.

```python
from features.plugins import Volatility

plugin = Volatility(window=20, annualize=False)
# Output columns: ['volatility', 'volatility_pct']
```

**Parameters:**
- `window` (int): Rolling window size (default: 20)
- `annualize` (bool): Annualize volatility (default: False)

**Use Cases:**
- Risk assessment
- Position sizing
- Volatility breakouts

## Path Metrics

Path metrics provide aggregate statistics over the entire price path.

### Computing Path Metrics

```python
from features.paths import PathMetricsComputer

computer = PathMetricsComputer()

# Compute all path metrics
paths_df = computer.compute_all_paths(
    df=features_df,
    price_column='close',
    volatility_window=20,
    mint_column='mint'  # Optional for multi-token analysis
)

print(paths_df.columns)
# ['timestamp', 'mint', 'drawdown', 'drawdown_duration', 'recovery',
#  'running_peak', 'volatility', 'volatility_regime', 'returns',
#  'price_change', 'cumulative_returns']
```

### Individual Path Metrics

#### Drawdown Paths

```python
drawdown_paths = computer.compute_drawdown_paths(
    df=features_df,
    price_column='close'
)
# Columns: drawdown, drawdown_duration, recovery, running_peak
```

#### Volatility Paths

```python
volatility_paths = computer.compute_volatility_paths(
    df=features_df,
    price_column='close',
    window=20
)
# Columns: volatility, volatility_regime, returns
```

#### Price Paths

```python
price_paths = computer.compute_price_paths(
    df=features_df,
    price_column='close'
)
# Columns: returns, price_change, cumulative_returns
```

### Write Path Metrics to Parquet

```python
from pathlib import Path

result = computer.write_paths(
    paths_df=paths_df,
    output_file=Path("derived/paths.parquet"),
    schema_version="1.0"
)

print(f"Path metrics written: {result['file_path']}")
```

## Time Fence API

The Time Fence API prevents future data access, ensuring no lookahead bias.

### Basic Usage

```python
from features.time_fence import TimeFenceContext

# Create context for row index 50
context = TimeFenceContext(
    candles_df=features_df,
    current_index=50
)

# Access current row (safe)
current_price = context.current_row['close']

# Access historical data (safe)
window = context.get_window(lookback=20)
sma = window['close'].mean()

# Try to access future data (raises TimeFenceError)
try:
    future_data = context.get_window(lookback=-10)  # ❌ Error!
except TimeFenceError as e:
    print(f"Prevented lookahead: {e}")
```

### Rolling Windows

```python
# Get last 20 rows (including current)
window = context.get_window(lookback=20)

# Get all history up to current row
history = context.get_history()

# Get specific column values
close_prices = context.get_column('close', lookback=20)
```

### Safe Column Access

```python
# Access with bounds checking
value = context.get_value('close', offset=-1)  # Previous row
current_value = context.get_value('close', offset=0)  # Current row

# Attempting future access raises error
try:
    future_value = context.get_value('close', offset=1)  # ❌ Error!
except TimeFenceError:
    pass
```

## Creating Custom Feature Plugins

### Step 1: Define Plugin Class

```python
from features.base import FeaturePlugin
from features.time_fence import TimeFenceContext
import pandas as pd

class MyCustomFeature(FeaturePlugin):
    def __init__(self, window: int = 20, threshold: float = 0.5):
        super().__init__(
            name="my_custom_feature",
            version="1.0.0",
            params={"window": window, "threshold": threshold}
        )
        self.window = window
        self.threshold = threshold
    
    def compute(self, context: TimeFenceContext) -> pd.DataFrame:
        """Compute custom feature."""
        # Get historical data (safe - no future access)
        window_df = context.get_window(lookback=self.window)
        
        # Compute feature
        close_prices = window_df['close']
        feature_value = close_prices.mean() * self.threshold
        
        # Return as DataFrame with same index as current row
        result = pd.DataFrame(
            {self.get_output_columns()[0]: [feature_value]},
            index=[context.current_index]
        )
        return result
    
    def get_output_columns(self) -> list[str]:
        """Define output column names."""
        return [f"custom_feature_{self.window}"]
```

### Step 2: Register Plugin

```python
from features.base import FeaturePluginRegistry

FeaturePluginRegistry.register("MyCustomFeature", MyCustomFeature)
```

### Step 3: Use Plugin

```python
plugin = MyCustomFeature(window=30, threshold=1.2)
executor._plugins = [plugin]
features_df = executor.execute(candles_df)
```

## Best Practices

### 1. Time Safety

✅ **DO:**
- Always use `TimeFenceContext` to access data
- Use `get_window()` or `get_history()` for historical data
- Test plugins with time fence validation

❌ **DON'T:**
- Access future rows directly
- Use `df.shift(-1)` or negative shifts
- Peek ahead in any way

### 2. Pure Functions

✅ **DO:**
- Keep plugins stateless
- Return new columns only
- Use deterministic calculations

❌ **DON'T:**
- Maintain internal state between rows
- Perform I/O operations
- Use random numbers without fixed seed

### 3. Performance

✅ **DO:**
- Vectorize operations when possible
- Cache expensive calculations
- Use efficient pandas operations

❌ **DON'T:**
- Use slow loops for simple operations
- Recalculate same values
- Create unnecessary copies

### 4. Testing

```python
import pytest
from features.time_fence import TimeFenceContext, TimeFenceError

def test_my_plugin():
    """Test custom plugin."""
    plugin = MyCustomFeature(window=20)
    
    # Create test data
    test_df = pd.DataFrame({
        'close': range(100),
        'volume': [1000] * 100
    })
    
    # Test computation
    context = TimeFenceContext(test_df, current_index=50)
    result = plugin.compute(context)
    
    assert len(result) == 1
    assert plugin.get_output_columns()[0] in result.columns
    
def test_time_fence_violation():
    """Test that time fence prevents future access."""
    plugin = MyCustomFeature(window=20)
    test_df = pd.DataFrame({'close': range(100)})
    
    # Should not be able to access future data
    context = TimeFenceContext(test_df, current_index=50)
    
    # This should work (historical data)
    result = plugin.compute(context)
    assert result is not None
```

## Multi-Token Analysis

When working with multiple tokens:

```python
# Candles with multiple tokens
multi_token_df = pd.DataFrame({
    'timestamp': pd.date_range('2024-01-01', periods=200, freq='5min'),
    'mint': ['SOL'] * 100 + ['BTC'] * 100,
    'close': list(range(100)) + list(range(100, 200)),
    'volume': [1000] * 200
})

# Compute features per token
executor = FeaturePipelineExecutor()
executor._plugins = [SMA(window=20), RSI(window=14)]
features_df = executor.execute(multi_token_df)

# Compute path metrics per token
computer = PathMetricsComputer()
paths_df = computer.compute_all_paths(
    df=features_df,
    mint_column='mint'  # Group by token
)
```

## Integration with RunSpec

```python
from contracts.schemas import PluginConfig

# Define feature pipeline in RunSpec
feature_pipeline = [
    PluginConfig(plugin="SMA", params={"window": 20}),
    PluginConfig(plugin="EMA", params={"window": 12}),
    PluginConfig(plugin="RSI", params={"window": 14}),
    PluginConfig(plugin="MACD", params={"fast": 12, "slow": 26, "signal": 9}),
]

# Load plugins from RunSpec
executor = FeaturePipelineExecutor()
executor.load_plugins(feature_pipeline)

# Execute
features_df = executor.execute(candles_df)
```

## Troubleshooting

### TimeFenceError

```
TimeFenceError: Cannot access future data
```

**Solution:** Ensure you're only accessing historical data through `get_window()` or `get_history()`.

### Empty Results

```python
# Check if window size is too large
if len(candles_df) < plugin.window:
    print("Not enough data for window size")
```

### NaN Values

```python
# Handle NaN in rolling calculations
features_df = features_df.fillna(method='ffill')  # Forward fill
# Or
features_df = features_df.fillna(0)  # Fill with zero
```

### Performance Issues

```python
# Profile plugin execution
import time

start = time.time()
features_df = executor.execute(candles_df)
print(f"Execution time: {time.time() - start:.2f}s")

# Reduce window sizes or optimize calculations
```

## References

- **API Documentation**: `docs/API.md`
- **Time Fence Implementation**: `features/time_fence.py`
- **Plugin Examples**: `features/plugins/`
- **Tests**: `tests/features/`

