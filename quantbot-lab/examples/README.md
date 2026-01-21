# QuantBot Lab - Examples

This directory contains example scripts demonstrating various features of the QuantBot Backtesting Lab.

## Available Examples

### Feature Pipeline Examples

#### `feature_pipeline_example.py`
Demonstrates the complete feature engineering workflow:
- Creating sample OHLCV data
- Configuring multiple feature plugins (SMA, EMA, RSI, MACD, VWAP)
- Executing the feature pipeline
- Writing features to Parquet with fingerprints
- Computing path metrics (drawdown, volatility, returns)
- Writing path metrics to Parquet

**Run:**
```bash
cd quantbot-lab
python examples/feature_pipeline_example.py
```

**Output:**
- `examples/output/features.parquet` - Feature-enhanced candles
- `examples/output/paths.parquet` - Path metrics

#### `custom_plugin_example.py`
Shows how to create custom feature plugins:
- Implementing `FeaturePlugin` interface
- Creating Bollinger Bands indicator
- Creating Price Position indicator
- Registering plugins in the registry
- Testing Time Fence enforcement
- Using custom plugins in a pipeline

**Run:**
```bash
cd quantbot-lab
python examples/custom_plugin_example.py
```

### Simulator Examples

#### `simulator_example.py`
Demonstrates the complete backtesting simulation workflow:
- Creating sample OHLCV data
- Generating features
- Configuring signal plugins
- Configuring execution policy plugins (TrailingStop, PositionSizing)
- Running deterministic simulation
- Saving events to Parquet
- Analyzing results (capital, trades, win rate)

**Run:**
```bash
cd quantbot-lab
python examples/simulator_example.py
```

**Output:**
- `examples/output/events.parquet` - Complete event ledger

#### `custom_execution_policy_example.py`
Shows how to create custom execution policy plugins:
- Implementing `ExecutionPolicyPlugin` interface
- Creating ProfitTargetPartialExit policy (partial exits at targets)
- Creating TimeBasedExit policy (exit after duration)
- Registering plugins in the registry
- Testing custom policies in simulation
- Analyzing policy behavior

**Run:**
```bash
cd quantbot-lab
python examples/custom_execution_policy_example.py
```

### Signal Generation Examples

#### `signal_pipeline_example.py`
Demonstrates the complete signal generation workflow:
- Creating feature-enhanced candles
- Configuring signal plugins (CrossAboveVWAP, RSIOversold, BreakoutAboveHigh)
- Executing the signal pipeline
- Analyzing generated signals
- Writing signals to Parquet with fingerprints
- Signal quality metrics and distribution analysis

**Run:**
```bash
cd quantbot-lab
python examples/signal_pipeline_example.py
```

**Output:**
- `examples/output/signals.parquet` - Generated trading signals

#### `custom_signal_example.py`
Shows how to create custom signal plugins:
- Implementing `SignalPlugin` interface
- Creating MACD crossover signals
- Creating Golden/Death cross signals
- Creating volume breakout signals
- Creating RSI divergence signals
- Registering plugins in the registry
- Testing Time Fence enforcement
- Combining multiple custom plugins

**Run:**
```bash
cd quantbot-lab
python examples/custom_signal_example.py
```

## Running Examples

### Prerequisites

Ensure the package is installed:
```bash
pip install -e .
```

### Run All Examples

```bash
# Feature pipeline examples
python examples/feature_pipeline_example.py
python examples/custom_plugin_example.py

# Signal generation examples
python examples/signal_pipeline_example.py
python examples/custom_signal_example.py

# Simulator examples
python examples/simulator_example.py
python examples/custom_execution_policy_example.py
```

### Expected Output Structure

```
examples/
├── output/
│   ├── features.parquet    # Feature-enhanced candles
│   ├── paths.parquet        # Path metrics
│   ├── signals.parquet      # Generated signals
│   └── events.parquet       # Simulation events
├── feature_pipeline_example.py
├── custom_plugin_example.py
├── signal_pipeline_example.py
├── custom_signal_example.py
├── simulator_example.py
├── custom_execution_policy_example.py
└── README.md
```

## Example Outputs

### Feature Pipeline Example

```
==============================================================
Feature Pipeline Example
==============================================================

[1] Creating sample OHLCV data...
Created 200 candles
Date range: 2024-01-01 00:00:00+00:00 to 2024-01-01 16:35:00+00:00
Price range: $97.23 - $122.45

[2] Configuring feature plugins...
Configured 8 plugins:
  - sma v1.0.0
    Output columns: ['sma_20']
  - sma v1.0.0
    Output columns: ['sma_50']
  ...

[3] Executing feature pipeline...
Features computed: 200 rows
Total columns: 18
New feature columns: 11

[4] Writing features to Parquet...
Written to: examples/output/features.parquet
Fingerprint: a1b2c3d4e5f6g7h8...
Row count: 200

[5] Computing path metrics...
Path metrics computed: 200 rows
Path metric columns: 11

[8] Summary statistics:
Price statistics:
  Initial price: $100.23
  Final price: $119.87
  Total return: 19.61%

Feature statistics:
  SMA 20 (last): $118.45
  RSI 14 (last): 67.32
  VWAP (last): $110.23

Path metrics:
  Max drawdown: -5.67%
  Avg volatility: 1.23%
  Cumulative return: 19.61%
```

### Custom Plugin Example

```
==============================================================
Custom Feature Plugin Example
==============================================================

[1] Registering custom plugins...
Registered plugins: ['SMA', 'EMA', 'RSI', 'MACD', 'VWAP', 
                     'RollingVolume', 'DrawdownFromPeak', 
                     'Volatility', 'BollingerBands', 'PricePosition']

[3] Creating plugin instances...
Plugin 1: BollingerBands(name=bollinger_bands, version=1.0.0)
  Output columns: ['bb_middle', 'bb_upper', 'bb_lower', 'bb_width']

Plugin 2: PricePosition(name=price_position, version=1.0.0)
  Output columns: ['price_position']

[5] Sample results (last 10 rows):
         timestamp   close  bb_lower  bb_middle  bb_upper  bb_width  price_position
90  2024-01-01 ...  107.45    105.23     107.89    110.55    0.0493          0.4234
91  2024-01-01 ...  108.12    105.67     108.23    110.79    0.0473          0.4789
...

[6] Analysis:
Price position distribution:
  Below middle band: 42 (52.5%)
  Above middle band: 38 (47.5%)

Extremes:
  Near upper band (>0.9): 3
  Near lower band (<0.1): 5

Band width statistics:
  Mean: 0.0487
  Min: 0.0234
  Max: 0.0789

[Test] Time Fence Enforcement
------------------------------------------------------------
✓ Test 1: Historical access
  Successfully accessed 20 historical rows
✓ Test 2: Current row access
  Successfully accessed current row: close=50
✓ Test 3: Future access prevention
  ✓ SUCCESS: Future access prevented: Cannot access future data
✓ Test 4: Negative lookback prevention
  ✓ SUCCESS: Negative lookback prevented: lookback must be positive
```

## Learning Path

### Feature Engineering (Phase 3)

1. **Start with `feature_pipeline_example.py`**
   - Understand the basic workflow
   - See how built-in plugins work
   - Learn about Parquet output

2. **Move to `custom_plugin_example.py`**
   - Learn to create custom feature plugins
   - Understand the FeaturePlugin interface
   - See Time Fence API in action

### Signal Generation (Phase 4)

3. **Continue with `signal_pipeline_example.py`**
   - Learn signal generation workflow
   - See built-in signal plugins
   - Understand signal types and analysis

4. **Advance to `custom_signal_example.py`**
   - Create custom signal plugins
   - Implement complex signal logic
   - Combine multiple signal strategies

### Backtesting Simulation (Phase 5)

5. **Try `simulator_example.py`**
   - Learn simulation workflow
   - See execution policies in action
   - Understand event ledger
   - Analyze backtest results

6. **Explore `custom_execution_policy_example.py`**
   - Create custom execution policies
   - Implement risk management rules
   - Test custom policies

### Experimentation

7. **Experiment and Combine**
   - Modify plugin parameters
   - Create your own custom plugins
   - Combine features and signals
   - Build complete trading strategies

## Common Patterns

### Creating Sample Data

```python
import pandas as pd
import numpy as np
from datetime import datetime, timezone, timedelta

def create_sample_data(num_rows: int = 100) -> pd.DataFrame:
    start_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
    timestamps = [start_time + timedelta(minutes=5*i) for i in range(num_rows)]
    
    close_prices = 100 + np.cumsum(np.random.normal(0, 1, num_rows))
    
    return pd.DataFrame({
        'timestamp': timestamps,
        'close': close_prices,
        'volume': np.random.uniform(1000, 2000, num_rows),
    })
```

### Using Multiple Plugins

```python
from features.executor import FeaturePipelineExecutor
from features.plugins import SMA, EMA, RSI

plugins = [
    SMA(window=20),
    EMA(window=12),
    RSI(window=14),
]

executor = FeaturePipelineExecutor()
executor._plugins = plugins
features_df = executor.execute(candles_df)
```

### Writing to Parquet

```python
from pathlib import Path

result = executor.write_features(
    features_df=features_df,
    output_file=Path("output/features.parquet"),
    schema_version="1.0"
)

print(f"Fingerprint: {result['fingerprint']}")
```

## Troubleshooting

### Import Errors

```bash
# Ensure package is installed
pip install -e .
```

### Missing Output Directory

The examples automatically create the `examples/output/` directory.

### NumPy Random Seed

For reproducible results, set a random seed:
```python
import numpy as np
np.random.seed(42)
```

## Next Steps

- Read `docs/FEATURES_GUIDE.md` for feature engineering documentation
- Read `docs/SIGNALS_GUIDE.md` for signal generation documentation
- Read `simulator/README.md` for simulator documentation
- Explore `features/plugins/` and `signals/plugins/` for plugin implementations
- Check `tests/` for test examples
- Review `docs/API.md` for API reference

## Contributing

To add a new example:
1. Create a new `.py` file in this directory
2. Follow the existing example structure
3. Add documentation to this README
4. Test the example thoroughly

