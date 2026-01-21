"""Example: Creating Custom Signal Plugins

This example demonstrates how to:
1. Create custom SignalPlugin classes
2. Implement multi-condition signal logic
3. Register plugins in the registry
4. Test signal generation
5. Combine multiple custom plugins
"""

import pandas as pd
import numpy as np
from datetime import datetime, timezone, timedelta
from typing import Optional

from signals.base import SignalPlugin, Signal, SignalType, SignalPluginRegistry
from features.time_fence import TimeFenceContext, TimeFenceError
from features.executor import FeaturePipelineExecutor
from features.plugins import SMA, EMA, RSI, MACD
from signals.executor import SignalPipelineExecutor


class MACDCrossover(SignalPlugin):
    """Custom plugin: MACD crossover signals.
    
    Generates:
    - ENTER when MACD crosses above signal line (bullish)
    - EXIT when MACD crosses below signal line (bearish)
    """
    
    def __init__(self):
        super().__init__(
            name="macd_crossover",
            version="1.0.0",
            params={}
        )
    
    def generate(self, context: TimeFenceContext) -> Optional[Signal]:
        """Generate signal on MACD crossover."""
        current = context.current_row
        
        # Check required columns
        if 'macd' not in current.index or 'macd_signal' not in current.index:
            return None
        
        # Need previous row for crossover detection
        if context.current_index == 0:
            return None
        
        prev_window = context.get_window(lookback=2)
        if len(prev_window) < 2:
            return None
        
        prev = prev_window.iloc[-2]
        
        # Bullish crossover: MACD crosses above signal
        if prev['macd'] <= prev['macd_signal'] and \
           current['macd'] > current['macd_signal']:
            return Signal(
                signal_type=SignalType.ENTER,
                timestamp=context.current_timestamp,
                params={
                    "reason": "macd_bullish_crossover",
                    "macd": float(current['macd']),
                    "signal": float(current['macd_signal']),
                    "histogram": float(current['macd_histogram'])
                }
            )
        
        # Bearish crossover: MACD crosses below signal
        if prev['macd'] >= prev['macd_signal'] and \
           current['macd'] < current['macd_signal']:
            return Signal(
                signal_type=SignalType.EXIT,
                timestamp=context.current_timestamp,
                params={
                    "reason": "macd_bearish_crossover",
                    "macd": float(current['macd']),
                    "signal": float(current['macd_signal']),
                    "histogram": float(current['macd_histogram'])
                }
            )
        
        return None


class GoldenDeathCross(SignalPlugin):
    """Custom plugin: Golden Cross / Death Cross signals.
    
    Generates:
    - ENTER on Golden Cross (fast MA crosses above slow MA)
    - EXIT on Death Cross (fast MA crosses below slow MA)
    """
    
    def __init__(self, fast_period: int = 20, slow_period: int = 50):
        super().__init__(
            name="golden_death_cross",
            version="1.0.0",
            params={"fast_period": fast_period, "slow_period": slow_period}
        )
        self.fast_col = f"sma_{fast_period}"
        self.slow_col = f"sma_{slow_period}"
    
    def generate(self, context: TimeFenceContext) -> Optional[Signal]:
        """Generate signal on MA crossover."""
        current = context.current_row
        
        # Check required columns
        if self.fast_col not in current.index or self.slow_col not in current.index:
            return None
        
        # Need previous row
        if context.current_index == 0:
            return None
        
        prev_window = context.get_window(lookback=2)
        if len(prev_window) < 2:
            return None
        
        prev = prev_window.iloc[-2]
        
        # Golden Cross: fast MA crosses above slow MA
        if prev[self.fast_col] <= prev[self.slow_col] and \
           current[self.fast_col] > current[self.slow_col]:
            return Signal(
                signal_type=SignalType.ENTER,
                timestamp=context.current_timestamp,
                params={
                    "reason": "golden_cross",
                    "fast_ma": float(current[self.fast_col]),
                    "slow_ma": float(current[self.slow_col])
                }
            )
        
        # Death Cross: fast MA crosses below slow MA
        if prev[self.fast_col] >= prev[self.slow_col] and \
           current[self.fast_col] < current[self.slow_col]:
            return Signal(
                signal_type=SignalType.EXIT,
                timestamp=context.current_timestamp,
                params={
                    "reason": "death_cross",
                    "fast_ma": float(current[self.fast_col]),
                    "slow_ma": float(current[self.slow_col])
                }
            )
        
        return None


class VolumeBreakout(SignalPlugin):
    """Custom plugin: Volume breakout signals.
    
    Generates ENTER when:
    - Price makes new high
    - Volume is significantly above average
    """
    
    def __init__(self, lookback: int = 20, volume_multiplier: float = 2.0):
        super().__init__(
            name="volume_breakout",
            version="1.0.0",
            params={
                "lookback": lookback,
                "volume_multiplier": volume_multiplier
            }
        )
        self.lookback = lookback
        self.volume_multiplier = volume_multiplier
    
    def generate(self, context: TimeFenceContext) -> Optional[Signal]:
        """Generate signal on volume breakout."""
        current = context.current_row
        
        # Check required columns
        if 'close' not in current.index or 'volume' not in current.index:
            return None
        
        # Need enough history
        window = context.get_window(lookback=self.lookback)
        if len(window) < self.lookback:
            return None
        
        # Check for price breakout (new high)
        prior_high = window['close'].iloc[:-1].max()  # Exclude current
        current_close = current['close']
        price_breakout = current_close > prior_high
        
        # Check for volume spike
        avg_volume = window['volume'].iloc[:-1].mean()  # Exclude current
        current_volume = current['volume']
        volume_spike = current_volume > (avg_volume * self.volume_multiplier)
        
        # Generate signal if both conditions met
        if price_breakout and volume_spike:
            return Signal(
                signal_type=SignalType.ENTER,
                timestamp=context.current_timestamp,
                params={
                    "reason": "volume_breakout",
                    "current_price": float(current_close),
                    "prior_high": float(prior_high),
                    "current_volume": float(current_volume),
                    "avg_volume": float(avg_volume),
                    "volume_ratio": float(current_volume / avg_volume)
                }
            )
        
        return None


class RSIDivergence(SignalPlugin):
    """Custom plugin: RSI divergence signals.
    
    Generates:
    - REENTER_ARM on bullish divergence (price lower low, RSI higher low)
    - TAKE_PROFIT on bearish divergence (price higher high, RSI lower high)
    """
    
    def __init__(self, lookback: int = 10):
        super().__init__(
            name="rsi_divergence",
            version="1.0.0",
            params={"lookback": lookback}
        )
        self.lookback = lookback
    
    def generate(self, context: TimeFenceContext) -> Optional[Signal]:
        """Generate signal on RSI divergence."""
        current = context.current_row
        
        # Check required columns
        if 'close' not in current.index or 'rsi_14' not in current.index:
            return None
        
        # Need enough history
        window = context.get_window(lookback=self.lookback)
        if len(window) < self.lookback:
            return None
        
        # Find recent low and high points
        prices = window['close'].values
        rsi_values = window['rsi_14'].values
        
        # Simple divergence detection (last vs previous extremes)
        current_price = prices[-1]
        current_rsi = rsi_values[-1]
        
        # Find previous low (simplified)
        prev_low_idx = prices[:-1].argmin()
        prev_low_price = prices[prev_low_idx]
        prev_low_rsi = rsi_values[prev_low_idx]
        
        # Bullish divergence: price makes lower low, RSI makes higher low
        if current_price < prev_low_price and current_rsi > prev_low_rsi:
            return Signal(
                signal_type=SignalType.REENTER_ARM,
                timestamp=context.current_timestamp,
                params={
                    "reason": "rsi_bullish_divergence",
                    "current_price": float(current_price),
                    "prev_low_price": float(prev_low_price),
                    "current_rsi": float(current_rsi),
                    "prev_low_rsi": float(prev_low_rsi)
                }
            )
        
        # Find previous high (simplified)
        prev_high_idx = prices[:-1].argmax()
        prev_high_price = prices[prev_high_idx]
        prev_high_rsi = rsi_values[prev_high_idx]
        
        # Bearish divergence: price makes higher high, RSI makes lower high
        if current_price > prev_high_price and current_rsi < prev_high_rsi:
            return Signal(
                signal_type=SignalType.TAKE_PROFIT,
                timestamp=context.current_timestamp,
                params={
                    "reason": "rsi_bearish_divergence",
                    "current_price": float(current_price),
                    "prev_high_price": float(prev_high_price),
                    "current_rsi": float(current_rsi),
                    "prev_high_rsi": float(prev_high_rsi)
                }
            )
        
        return None


def create_sample_data(num_rows: int = 200) -> pd.DataFrame:
    """Create sample OHLCV data with various patterns."""
    start_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
    timestamps = [start_time + timedelta(minutes=5*i) for i in range(num_rows)]
    
    # Generate price with trend and reversals
    base_price = 100.0
    trend = np.concatenate([
        np.linspace(0, 10, 50),      # Uptrend
        np.linspace(10, 5, 30),      # Pullback
        np.linspace(5, 20, 70),      # Strong uptrend
        np.linspace(20, 15, 50),     # Correction
    ])
    noise = np.random.normal(0, 0.5, num_rows)
    close_prices = base_price + trend + noise
    
    # Generate volume with spikes at trend changes
    volumes = np.random.uniform(1500, 2500, num_rows)
    volumes[50:55] *= 2.5  # Volume spike at pullback
    volumes[80:85] *= 3.0  # Volume spike at breakout
    volumes[150:155] *= 2.0  # Volume spike at correction
    
    return pd.DataFrame({
        'timestamp': timestamps,
        'open': close_prices,
        'high': close_prices + np.random.uniform(0.5, 1, num_rows),
        'low': close_prices - np.random.uniform(0.5, 1, num_rows),
        'close': close_prices,
        'volume': volumes,
    })


def test_time_fence_enforcement():
    """Test that custom plugins respect time fence."""
    print("\n[Test] Time Fence Enforcement for Custom Plugins")
    print("-" * 60)
    
    # Create test data
    test_df = pd.DataFrame({
        'close': range(100),
        'macd': np.sin(np.linspace(0, 4*np.pi, 100)),
        'macd_signal': np.sin(np.linspace(0, 4*np.pi, 100) - 0.5),
        'macd_histogram': np.random.normal(0, 0.1, 100),
    })
    
    plugin = MACDCrossover()
    
    # Test at various indices
    test_indices = [0, 10, 50, 99]
    for idx in test_indices:
        context = TimeFenceContext(test_df, current_index=idx)
        try:
            signal = plugin.generate(context)
            print(f"✓ Index {idx}: Signal generation successful (signal={signal is not None})")
        except TimeFenceError as e:
            print(f"✗ Index {idx}: Time fence violation: {e}")
        except Exception as e:
            print(f"✗ Index {idx}: Unexpected error: {e}")
    
    print("-" * 60)


def main():
    """Run custom signal plugin example."""
    print("=" * 60)
    print("Custom Signal Plugin Example")
    print("=" * 60)
    
    # Step 1: Register custom plugins
    print("\n[1] Registering custom plugins...")
    SignalPluginRegistry.register("MACDCrossover", MACDCrossover)
    SignalPluginRegistry.register("GoldenDeathCross", GoldenDeathCross)
    SignalPluginRegistry.register("VolumeBreakout", VolumeBreakout)
    SignalPluginRegistry.register("RSIDivergence", RSIDivergence)
    
    print(f"Registered plugins: {SignalPluginRegistry.list_plugins()}")
    
    # Step 2: Create sample data
    print("\n[2] Creating sample data...")
    candles_df = create_sample_data(num_rows=200)
    print(f"Created {len(candles_df)} candles")
    
    # Step 3: Generate required features
    print("\n[3] Generating features...")
    feature_plugins = [
        SMA(window=20),
        SMA(window=50),
        EMA(window=12),
        EMA(window=26),
        RSI(window=14),
        MACD(fast=12, slow=26, signal=9),
    ]
    
    feature_executor = FeaturePipelineExecutor()
    feature_executor._plugins = feature_plugins
    features_df = feature_executor.execute(candles_df)
    print(f"Features generated: {len(features_df)} rows")
    
    # Step 4: Create custom signal plugin instances
    print("\n[4] Creating custom signal plugin instances...")
    signal_plugins = [
        MACDCrossover(),
        GoldenDeathCross(fast_period=20, slow_period=50),
        VolumeBreakout(lookback=20, volume_multiplier=2.0),
        RSIDivergence(lookback=10),
    ]
    
    for plugin in signal_plugins:
        print(f"  - {plugin.name} v{plugin.version}")
        print(f"    Params: {plugin.params}")
    
    # Step 5: Execute signal pipeline
    print("\n[5] Executing signal pipeline...")
    signal_executor = SignalPipelineExecutor()
    signal_executor._plugins = signal_plugins
    
    signals = signal_executor.execute(features_df, features_df)
    
    print(f"Signals generated: {len(signals)}")
    
    # Step 6: Analyze signals by plugin
    print("\n[6] Signals by plugin:")
    from collections import Counter
    
    signal_reasons = Counter(s.params.get('reason', 'unknown') for s in signals)
    for reason, count in signal_reasons.items():
        print(f"  {reason}: {count}")
    
    # Step 7: Analyze signals by type
    print("\n[7] Signals by type:")
    signal_types = Counter(s.signal_type for s in signals)
    for signal_type, count in signal_types.items():
        print(f"  {signal_type.name}: {count}")
    
    # Step 8: Display sample signals
    print("\n[8] Sample signals (first 10):")
    for i, signal in enumerate(signals[:10]):
        print(f"\n  Signal {i+1}:")
        print(f"    Type: {signal.signal_type.name}")
        print(f"    Time: {signal.timestamp}")
        print(f"    Reason: {signal.params.get('reason', 'N/A')}")
        
        # Display relevant params based on signal type
        if 'macd' in signal.params:
            print(f"    MACD: {signal.params['macd']:.4f}")
            print(f"    Signal: {signal.params['signal']:.4f}")
        elif 'fast_ma' in signal.params:
            print(f"    Fast MA: {signal.params['fast_ma']:.2f}")
            print(f"    Slow MA: {signal.params['slow_ma']:.2f}")
        elif 'volume_ratio' in signal.params:
            print(f"    Volume Ratio: {signal.params['volume_ratio']:.2f}x")
    
    # Step 9: Test time fence enforcement
    test_time_fence_enforcement()
    
    # Step 10: Signal quality analysis
    print("\n[10] Signal quality analysis:")
    
    if signals:
        # Analyze signal spacing
        signal_times = [s.timestamp for s in signals]
        time_diffs = [(signal_times[i+1] - signal_times[i]).total_seconds() / 60 
                     for i in range(len(signal_times)-1)]
        
        if time_diffs:
            print(f"  Avg time between signals: {np.mean(time_diffs):.1f} minutes")
            print(f"  Min time between signals: {np.min(time_diffs):.1f} minutes")
            print(f"  Max time between signals: {np.max(time_diffs):.1f} minutes")
        
        # Analyze entry/exit balance
        enter_count = sum(1 for s in signals if s.signal_type == SignalType.ENTER)
        exit_count = sum(1 for s in signals if s.signal_type == SignalType.EXIT)
        print(f"\n  Entry/Exit balance:")
        print(f"    ENTER signals: {enter_count}")
        print(f"    EXIT signals: {exit_count}")
        print(f"    Ratio: {enter_count/exit_count if exit_count > 0 else 'N/A':.2f}")
    
    print("\n" + "=" * 60)
    print("Example completed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    main()

