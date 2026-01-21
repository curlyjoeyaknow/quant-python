# Signal Generation Guide

## Overview

The Signal Generation layer provides a plugin-based system for generating trading signals from feature-enhanced candles. All signal generation enforces **time safety** through the Time Fence API and follows the **separation principle** - signals are "intents" separate from execution policy.

## Key Concepts

### Signals vs Execution

**Signals** are discrete events that express trading intent:
- `ENTER`: Intent to enter a position
- `EXIT`: Intent to exit current position
- `SET_STOP`: Set stop loss level
- `TRAIL_UPDATE`: Update trailing stop
- `REENTER_ARM`: Arm re-entry condition
- `TAKE_PROFIT`: Take profit signal
- `SCALE_IN`: Scale into position
- `SCALE_OUT`: Scale out of position

**Execution** (Phase 5) determines how these intents are acted upon based on execution policy.

### Time Safety

All signal plugins use the Time Fence API to ensure no lookahead bias. Signals can only be generated from data available up to the current timestamp.

## Quick Start

### Basic Signal Pipeline

```python
from signals.executor import SignalPipelineExecutor
from signals.plugins import CrossAboveVWAP, RSIOversold
import pandas as pd

# Assume features_df has candles + features (close, vwap, rsi_14, etc.)
features_df = pd.DataFrame({
    'timestamp': pd.date_range('2024-01-01', periods=100, freq='5min'),
    'close': range(100, 200),
    'vwap': range(98, 198),
    'rsi_14': [30 + i % 40 for i in range(100)],
})

# Create signal plugins
plugins = [
    CrossAboveVWAP(),
    RSIOversold(threshold=30),
]

# Execute signal pipeline
executor = SignalPipelineExecutor()
executor._plugins = plugins
signals = executor.execute(
    candles_df=features_df,
    features_df=features_df
)

print(f"Generated {len(signals)} signals")
for signal in signals[:5]:
    print(f"  {signal.signal_type.name} at {signal.timestamp}")
```

### Write Signals to Parquet

```python
from pathlib import Path

result = executor.write_signals(
    signals=signals,
    output_file=Path("derived/signals.parquet"),
    schema_version="1.0"
)

print(f"Signals written: {result['file_path']}")
print(f"Fingerprint: {result['fingerprint'][:16]}...")
```

## Available Signal Plugins

### 1. CrossAboveVWAP

Generates ENTER signal when price crosses above VWAP.

```python
from signals.plugins import CrossAboveVWAP

plugin = CrossAboveVWAP()
# Generates: ENTER signal
```

**Logic**:
- Previous close < previous VWAP
- Current close > current VWAP
- Indicates bullish momentum

**Use Cases**:
- Intraday breakout entries
- Institutional order flow alignment
- Momentum confirmation

**Example Signal**:
```python
Signal(
    signal_type=SignalType.ENTER,
    timestamp=datetime(2024, 1, 1, 10, 30),
    params={"reason": "price_crossed_above_vwap"}
)
```

### 2. RSIOversold

Generates REENTER_ARM signal when RSI enters oversold territory.

```python
from signals.plugins import RSIOversold

plugin = RSIOversold(threshold=30)
# Generates: REENTER_ARM signal
```

**Parameters**:
- `threshold` (float): RSI threshold for oversold (default: 30)

**Logic**:
- Current RSI < threshold
- Indicates potential reversal opportunity

**Use Cases**:
- Mean reversion strategies
- Bounce trading
- Re-entry after pullback

**Example Signal**:
```python
Signal(
    signal_type=SignalType.REENTER_ARM,
    timestamp=datetime(2024, 1, 1, 11, 15),
    params={"rsi_value": 28.5, "threshold": 30}
)
```

### 3. BreakoutAboveHigh

Generates ENTER signal when price breaks above prior high.

```python
from signals.plugins import BreakoutAboveHigh

plugin = BreakoutAboveHigh(lookback=20)
# Generates: ENTER signal
```

**Parameters**:
- `lookback` (int): Lookback period for finding high (default: 20)

**Logic**:
- Current close > highest high in lookback period
- Indicates breakout momentum

**Use Cases**:
- Breakout trading
- Trend continuation
- Range expansion

**Example Signal**:
```python
Signal(
    signal_type=SignalType.ENTER,
    timestamp=datetime(2024, 1, 1, 14, 00),
    params={
        "current_price": 105.5,
        "prior_high": 104.2,
        "lookback": 20
    }
)
```

## Signal Types Reference

### Entry Signals

#### ENTER
Primary entry signal for initiating a position.

**When to Use**:
- Breakouts
- Trend confirmations
- Pattern completions

**Example Conditions**:
- Price crosses above moving average
- RSI exits oversold
- Volume spike with price increase

#### REENTER_ARM
Arms a re-entry condition after exit.

**When to Use**:
- Mean reversion setups
- Pullback entries
- Failed breakout recoveries

**Example Conditions**:
- RSI oversold
- Price touches support
- Volatility contraction

#### SCALE_IN
Signal to add to existing position.

**When to Use**:
- Trend continuation
- Averaging into position
- Pyramiding strategies

**Example Conditions**:
- New high after entry
- Pullback to moving average
- Volume confirmation

### Exit Signals

#### EXIT
Primary exit signal for closing position.

**When to Use**:
- Stop loss hit
- Target reached
- Signal reversal

**Example Conditions**:
- Price crosses below moving average
- RSI overbought
- Time-based exit

#### TAKE_PROFIT
Profit-taking signal.

**When to Use**:
- Target levels reached
- Resistance zones
- Profit protection

**Example Conditions**:
- Price reaches Fibonacci level
- RSI > 70
- Volatility spike

#### SCALE_OUT
Signal to reduce position size.

**When to Use**:
- Partial profit taking
- Risk reduction
- Pyramid unwinding

**Example Conditions**:
- Multiple targets
- Time-based scaling
- Volatility increase

### Management Signals

#### SET_STOP
Set or update stop loss level.

**When to Use**:
- Initial stop placement
- Stop adjustment
- Risk management

**Example Conditions**:
- Below recent low
- ATR-based distance
- Percentage-based

#### TRAIL_UPDATE
Update trailing stop level.

**When to Use**:
- Profit protection
- Trend following
- Dynamic risk management

**Example Conditions**:
- New high reached
- ATR-based trailing
- Percentage trailing

## Creating Custom Signal Plugins

### Step 1: Define Plugin Class

```python
from signals.base import SignalPlugin, Signal, SignalType
from features.time_fence import TimeFenceContext
from typing import Optional

class MACDCrossover(SignalPlugin):
    """Generate signals on MACD crossovers."""
    
    def __init__(self):
        super().__init__(
            name="macd_crossover",
            version="1.0.0",
            params={}
        )
    
    def generate(self, context: TimeFenceContext) -> Optional[Signal]:
        """Generate signal based on MACD crossover."""
        # Get current and previous rows
        current = context.current_row
        
        # Check if required columns exist
        if 'macd' not in current.index or 'macd_signal' not in current.index:
            return None
        
        # Get previous row safely
        if context.current_index == 0:
            return None
        
        prev_window = context.get_window(lookback=2)
        if len(prev_window) < 2:
            return None
        
        prev = prev_window.iloc[-2]
        
        # Detect bullish crossover (MACD crosses above signal)
        if prev['macd'] <= prev['macd_signal'] and \
           current['macd'] > current['macd_signal']:
            return Signal(
                signal_type=SignalType.ENTER,
                timestamp=context.current_timestamp,
                params={
                    "reason": "macd_bullish_crossover",
                    "macd": float(current['macd']),
                    "signal": float(current['macd_signal'])
                }
            )
        
        # Detect bearish crossover (MACD crosses below signal)
        if prev['macd'] >= prev['macd_signal'] and \
           current['macd'] < current['macd_signal']:
            return Signal(
                signal_type=SignalType.EXIT,
                timestamp=context.current_timestamp,
                params={
                    "reason": "macd_bearish_crossover",
                    "macd": float(current['macd']),
                    "signal": float(current['macd_signal'])
                }
            )
        
        return None
```

### Step 2: Register Plugin

```python
from signals.base import SignalPluginRegistry

SignalPluginRegistry.register("MACDCrossover", MACDCrossover)
```

### Step 3: Use Plugin

```python
plugin = MACDCrossover()
executor._plugins = [plugin]
signals = executor.execute(features_df)
```

## Advanced Patterns

### Multi-Condition Signals

```python
class MultiConditionEntry(SignalPlugin):
    """Generate ENTER signal when multiple conditions met."""
    
    def __init__(self, rsi_threshold: float = 30, volume_multiplier: float = 1.5):
        super().__init__(
            name="multi_condition_entry",
            version="1.0.0",
            params={
                "rsi_threshold": rsi_threshold,
                "volume_multiplier": volume_multiplier
            }
        )
        self.rsi_threshold = rsi_threshold
        self.volume_multiplier = volume_multiplier
    
    def generate(self, context: TimeFenceContext) -> Optional[Signal]:
        """Generate signal when RSI oversold AND volume spike."""
        current = context.current_row
        
        # Check RSI condition
        if 'rsi_14' not in current.index:
            return None
        
        rsi_oversold = current['rsi_14'] < self.rsi_threshold
        
        # Check volume condition
        if 'volume' not in current.index or 'rolling_volume_mean' not in current.index:
            return None
        
        volume_spike = current['volume'] > (
            current['rolling_volume_mean'] * self.volume_multiplier
        )
        
        # Generate signal if both conditions met
        if rsi_oversold and volume_spike:
            return Signal(
                signal_type=SignalType.ENTER,
                timestamp=context.current_timestamp,
                params={
                    "reason": "rsi_oversold_with_volume",
                    "rsi": float(current['rsi_14']),
                    "volume": float(current['volume']),
                    "avg_volume": float(current['rolling_volume_mean'])
                }
            )
        
        return None
```

### State-Based Signals

```python
class TrendFollowing(SignalPlugin):
    """Generate signals based on trend state."""
    
    def __init__(self, fast_ma: int = 20, slow_ma: int = 50):
        super().__init__(
            name="trend_following",
            version="1.0.0",
            params={"fast_ma": fast_ma, "slow_ma": slow_ma}
        )
        self.fast_col = f"sma_{fast_ma}"
        self.slow_col = f"sma_{slow_ma}"
    
    def generate(self, context: TimeFenceContext) -> Optional[Signal]:
        """Generate signals based on MA crossovers."""
        current = context.current_row
        
        # Check if required columns exist
        if self.fast_col not in current.index or self.slow_col not in current.index:
            return None
        
        # Get previous state
        if context.current_index == 0:
            return None
        
        prev_window = context.get_window(lookback=2)
        if len(prev_window) < 2:
            return None
        
        prev = prev_window.iloc[-2]
        
        # Detect golden cross (bullish)
        if prev[self.fast_col] <= prev[self.slow_col] and \
           current[self.fast_col] > current[self.slow_col]:
            return Signal(
                signal_type=SignalType.ENTER,
                timestamp=context.current_timestamp,
                params={"reason": "golden_cross"}
            )
        
        # Detect death cross (bearish)
        if prev[self.fast_col] >= prev[self.slow_col] and \
           current[self.fast_col] < current[self.slow_col]:
            return Signal(
                signal_type=SignalType.EXIT,
                timestamp=context.current_timestamp,
                params={"reason": "death_cross"}
            )
        
        return None
```

## Best Practices

### 1. Time Safety

✅ **DO:**
- Always use `TimeFenceContext` to access data
- Use `get_window()` for historical data
- Check `current_index` before accessing previous rows

❌ **DON'T:**
- Access future data
- Use negative offsets
- Peek ahead in any way

### 2. Signal Quality

✅ **DO:**
- Validate required columns exist
- Handle edge cases (first row, missing data)
- Include meaningful params in signals
- Return `None` when no signal

❌ **DON'T:**
- Generate signals without validation
- Assume data availability
- Generate duplicate signals
- Include sensitive data in params

### 3. Plugin Design

✅ **DO:**
- Keep plugins focused (single responsibility)
- Make parameters configurable
- Document signal logic clearly
- Test thoroughly

❌ **DON'T:**
- Create overly complex plugins
- Hard-code values
- Mix multiple strategies
- Skip error handling

### 4. Testing

```python
import pytest
from signals.base import Signal, SignalType
from features.time_fence import TimeFenceContext

def test_macd_crossover():
    """Test MACD crossover signal generation."""
    plugin = MACDCrossover()
    
    # Create test data with crossover
    test_df = pd.DataFrame({
        'macd': [-0.5, -0.2, 0.1, 0.3],
        'macd_signal': [0.0, 0.0, 0.0, 0.0],
    })
    
    # Test at crossover point (index 2)
    context = TimeFenceContext(test_df, current_index=2)
    signal = plugin.generate(context)
    
    assert signal is not None
    assert signal.signal_type == SignalType.ENTER
    assert "macd_bullish_crossover" in signal.params["reason"]
    
def test_no_signal_before_crossover():
    """Test that no signal generated before crossover."""
    plugin = MACDCrossover()
    
    test_df = pd.DataFrame({
        'macd': [-0.5, -0.4, -0.3],
        'macd_signal': [0.0, 0.0, 0.0],
    })
    
    context = TimeFenceContext(test_df, current_index=2)
    signal = plugin.generate(context)
    
    assert signal is None
```

## Integration with RunSpec

```python
from contracts.schemas import PluginConfig

# Define signal pipeline in RunSpec
signal_pipeline = [
    PluginConfig(plugin="CrossAboveVWAP", params={}),
    PluginConfig(plugin="RSIOversold", params={"threshold": 30}),
    PluginConfig(plugin="BreakoutAboveHigh", params={"lookback": 20}),
]

# Load plugins from RunSpec
executor = SignalPipelineExecutor()
executor.load_plugins(signal_pipeline)

# Execute
signals = executor.execute(candles_df, features_df)
```

## Signal Analysis

### Counting Signals

```python
from collections import Counter

signal_counts = Counter(s.signal_type for s in signals)
print("Signal distribution:")
for signal_type, count in signal_counts.items():
    print(f"  {signal_type.name}: {count}")
```

### Signal Timing

```python
# Analyze signal timing
signal_df = pd.DataFrame([{
    'timestamp': s.timestamp,
    'type': s.signal_type.name,
    'params': s.params
} for s in signals])

print(f"First signal: {signal_df['timestamp'].min()}")
print(f"Last signal: {signal_df['timestamp'].max()}")
print(f"Signal frequency: {len(signals) / len(features_df) * 100:.2f}%")
```

### Signal Params Analysis

```python
# Extract specific params
enter_signals = [s for s in signals if s.signal_type == SignalType.ENTER]
reasons = [s.params.get('reason', 'unknown') for s in enter_signals]

print("Entry reasons:")
for reason, count in Counter(reasons).items():
    print(f"  {reason}: {count}")
```

## Troubleshooting

### No Signals Generated

**Possible Causes**:
- Required feature columns missing
- Conditions never met
- Time fence preventing access

**Solutions**:
```python
# Check required columns
required_cols = ['close', 'vwap', 'rsi_14']
missing = [col for col in required_cols if col not in features_df.columns]
if missing:
    print(f"Missing columns: {missing}")

# Add debug logging
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Too Many Signals

**Possible Causes**:
- Conditions too loose
- No signal cooldown
- Duplicate detection missing

**Solutions**:
```python
# Add minimum time between signals
class CooldownPlugin(SignalPlugin):
    def __init__(self, min_bars: int = 5):
        self.min_bars = min_bars
        self.last_signal_index = -999
    
    def generate(self, context):
        if context.current_index - self.last_signal_index < self.min_bars:
            return None
        
        # ... signal logic ...
        
        if signal:
            self.last_signal_index = context.current_index
        return signal
```

### Signal Params Not Serializing

**Issue**: Complex objects in params

**Solution**:
```python
# Convert to JSON-serializable types
return Signal(
    signal_type=SignalType.ENTER,
    timestamp=context.current_timestamp,
    params={
        "price": float(current['close']),  # Convert numpy types
        "volume": int(current['volume']),
        "reason": str(reason)  # Ensure string
    }
)
```

## Performance Optimization

### Minimize Lookbacks

```python
# Bad: Large lookback every row
window = context.get_window(lookback=1000)

# Good: Only what's needed
window = context.get_window(lookback=20)
```

### Cache Expensive Calculations

```python
class OptimizedPlugin(SignalPlugin):
    def __init__(self):
        super().__init__("optimized", "1.0.0", {})
        self._cache = {}
    
    def generate(self, context):
        # Cache results per index
        if context.current_index in self._cache:
            return self._cache[context.current_index]
        
        signal = self._compute_signal(context)
        self._cache[context.current_index] = signal
        return signal
```

## References

- **API Documentation**: `docs/API.md`
- **Feature Guide**: `docs/FEATURES_GUIDE.md`
- **Signal Implementation**: `signals/base.py`, `signals/executor.py`
- **Plugin Examples**: `signals/plugins/`
- **Tests**: `tests/signals/`

