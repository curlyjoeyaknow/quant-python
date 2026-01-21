"""Example: Signal Generation Pipeline

This example demonstrates how to:
1. Create feature-enhanced candles
2. Configure signal plugins
3. Execute signal pipeline
4. Analyze generated signals
5. Write signals to Parquet
"""

import pandas as pd
import numpy as np
from datetime import datetime, timezone, timedelta
from pathlib import Path
from collections import Counter

from features.executor import FeaturePipelineExecutor
from features.plugins import SMA, EMA, RSI, VWAP
from signals.executor import SignalPipelineExecutor
from signals.plugins import CrossAboveVWAP, RSIOversold, BreakoutAboveHigh
from signals.base import SignalType


def create_sample_data(num_rows: int = 300) -> pd.DataFrame:
    """Create sample OHLCV data with realistic price action."""
    start_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
    timestamps = [start_time + timedelta(minutes=5*i) for i in range(num_rows)]
    
    # Generate price data with trend, cycles, and noise
    base_price = 100.0
    trend = np.linspace(0, 15, num_rows)
    cycle = 5 * np.sin(np.linspace(0, 4*np.pi, num_rows))
    noise = np.random.normal(0, 1, num_rows)
    close_prices = base_price + trend + cycle + noise
    
    # Generate OHLC
    high_prices = close_prices + np.random.uniform(0.5, 1.5, num_rows)
    low_prices = close_prices - np.random.uniform(0.5, 1.5, num_rows)
    open_prices = np.roll(close_prices, 1)
    open_prices[0] = close_prices[0]
    
    # Generate volume with spikes
    base_volume = 2000
    volume_noise = np.random.uniform(0.8, 1.2, num_rows)
    volumes = base_volume * volume_noise
    
    # Add volume spikes at trend changes
    for i in range(20, num_rows, 50):
        volumes[i:i+3] *= 2.0
    
    return pd.DataFrame({
        'timestamp': timestamps,
        'open': open_prices,
        'high': high_prices,
        'low': low_prices,
        'close': close_prices,
        'volume': volumes,
        'mint': 'EXAMPLE_TOKEN',
    })


def main():
    """Run signal generation example."""
    print("=" * 60)
    print("Signal Generation Pipeline Example")
    print("=" * 60)
    
    # Step 1: Create sample data
    print("\n[1] Creating sample OHLCV data...")
    candles_df = create_sample_data(num_rows=300)
    print(f"Created {len(candles_df)} candles")
    print(f"Date range: {candles_df['timestamp'].min()} to {candles_df['timestamp'].max()}")
    print(f"Price range: ${candles_df['close'].min():.2f} - ${candles_df['close'].max():.2f}")
    
    # Step 2: Generate features (required for signal generation)
    print("\n[2] Generating features...")
    feature_plugins = [
        SMA(window=20),
        SMA(window=50),
        EMA(window=12),
        RSI(window=14),
        VWAP(),
    ]
    
    feature_executor = FeaturePipelineExecutor()
    feature_executor._plugins = feature_plugins
    features_df = feature_executor.execute(candles_df)
    
    print(f"Features generated: {len(features_df)} rows")
    print(f"Feature columns added: {[col for col in features_df.columns if col not in candles_df.columns]}")
    
    # Step 3: Configure signal plugins
    print("\n[3] Configuring signal plugins...")
    signal_plugins = [
        CrossAboveVWAP(),
        RSIOversold(threshold=30),
        BreakoutAboveHigh(lookback=20),
    ]
    
    print(f"Configured {len(signal_plugins)} signal plugins:")
    for plugin in signal_plugins:
        print(f"  - {plugin.name} v{plugin.version}")
    
    # Step 4: Execute signal pipeline
    print("\n[4] Executing signal pipeline...")
    signal_executor = SignalPipelineExecutor()
    signal_executor._plugins = signal_plugins
    
    signals = signal_executor.execute(
        candles_df=features_df,
        features_df=features_df
    )
    
    print(f"Signals generated: {len(signals)}")
    
    # Step 5: Analyze signals
    print("\n[5] Analyzing signals...")
    
    # Count by type
    signal_counts = Counter(s.signal_type for s in signals)
    print("\nSignal distribution:")
    for signal_type, count in signal_counts.items():
        print(f"  {signal_type.name}: {count}")
    
    # Analyze timing
    if signals:
        signal_df = pd.DataFrame([{
            'timestamp': s.timestamp,
            'type': s.signal_type.name,
            'params': s.params
        } for s in signals])
        
        print(f"\nSignal timing:")
        print(f"  First signal: {signal_df['timestamp'].min()}")
        print(f"  Last signal: {signal_df['timestamp'].max()}")
        print(f"  Signal frequency: {len(signals) / len(features_df) * 100:.2f}%")
        
        # Analyze by plugin
        print(f"\nSignals by reason:")
        reasons = [s.params.get('reason', 'unknown') for s in signals]
        for reason, count in Counter(reasons).items():
            print(f"  {reason}: {count}")
    
    # Step 6: Display sample signals
    print("\n[6] Sample signals (first 10):")
    for i, signal in enumerate(signals[:10]):
        print(f"\n  Signal {i+1}:")
        print(f"    Type: {signal.signal_type.name}")
        print(f"    Time: {signal.timestamp}")
        print(f"    Params: {signal.params}")
    
    # Step 7: Write signals to Parquet
    print("\n[7] Writing signals to Parquet...")
    output_dir = Path("examples/output")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    result = signal_executor.write_signals(
        signals=signals,
        output_file=output_dir / "signals.parquet",
        schema_version="1.0"
    )
    
    print(f"Written to: {result['file_path']}")
    print(f"Fingerprint: {result['fingerprint'][:16]}...")
    print(f"Row count: {result['row_count']}")
    
    # Step 8: Signal quality metrics
    print("\n[8] Signal quality metrics:")
    
    if signals:
        # Calculate signal density
        total_time = (features_df['timestamp'].max() - features_df['timestamp'].min()).total_seconds()
        signals_per_hour = len(signals) / (total_time / 3600)
        print(f"  Signals per hour: {signals_per_hour:.2f}")
        
        # Analyze ENTER signals
        enter_signals = [s for s in signals if s.signal_type == SignalType.ENTER]
        print(f"  Entry signals: {len(enter_signals)}")
        
        if enter_signals:
            # Time between entries
            entry_times = [s.timestamp for s in enter_signals]
            time_diffs = [(entry_times[i+1] - entry_times[i]).total_seconds() / 60 
                         for i in range(len(entry_times)-1)]
            if time_diffs:
                print(f"  Avg time between entries: {np.mean(time_diffs):.1f} minutes")
                print(f"  Min time between entries: {np.min(time_diffs):.1f} minutes")
                print(f"  Max time between entries: {np.max(time_diffs):.1f} minutes")
        
        # Analyze REENTER_ARM signals
        reenter_signals = [s for s in signals if s.signal_type == SignalType.REENTER_ARM]
        print(f"  Re-entry arm signals: {len(reenter_signals)}")
        
        if reenter_signals:
            # RSI values at re-entry arm
            rsi_values = [s.params.get('rsi_value', 0) for s in reenter_signals]
            if rsi_values:
                print(f"  Avg RSI at re-entry arm: {np.mean(rsi_values):.2f}")
    
    # Step 9: Visualize signal distribution over time
    print("\n[9] Signal distribution over time:")
    
    if signals:
        # Group signals by hour
        signal_df['hour'] = pd.to_datetime(signal_df['timestamp']).dt.hour
        hourly_counts = signal_df.groupby('hour').size()
        
        print("\n  Signals by hour of day:")
        for hour, count in hourly_counts.items():
            bar = '█' * int(count / max(hourly_counts) * 20)
            print(f"    {hour:02d}:00 | {bar} {count}")
    
    print("\n" + "=" * 60)
    print("Example completed successfully!")
    print("=" * 60)
    print(f"\nOutput files:")
    print(f"  - {output_dir}/signals.parquet")


if __name__ == "__main__":
    main()

