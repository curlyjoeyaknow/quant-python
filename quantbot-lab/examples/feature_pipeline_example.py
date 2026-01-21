"""Example: Feature Pipeline Execution

This example demonstrates how to:
1. Create sample OHLCV data
2. Configure feature plugins
3. Execute feature pipeline
4. Write features to Parquet
5. Compute path metrics
"""

import pandas as pd
from datetime import datetime, timezone, timedelta
from pathlib import Path

from features.executor import FeaturePipelineExecutor
from features.plugins import SMA, EMA, RSI, MACD, VWAP, RollingVolume
from features.paths import PathMetricsComputer


def create_sample_data(num_rows: int = 200) -> pd.DataFrame:
    """Create sample OHLCV data for demonstration."""
    import numpy as np
    
    # Generate timestamps
    start_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
    timestamps = [start_time + timedelta(minutes=5*i) for i in range(num_rows)]
    
    # Generate realistic price data with trend and noise
    base_price = 100.0
    trend = np.linspace(0, 20, num_rows)
    noise = np.random.normal(0, 2, num_rows)
    close_prices = base_price + trend + noise
    
    # Generate OHLC from close
    high_prices = close_prices + np.random.uniform(0.5, 2, num_rows)
    low_prices = close_prices - np.random.uniform(0.5, 2, num_rows)
    open_prices = np.roll(close_prices, 1)
    open_prices[0] = close_prices[0]
    
    # Generate volume
    volumes = np.random.uniform(1000, 5000, num_rows)
    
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
    """Run feature pipeline example."""
    print("=" * 60)
    print("Feature Pipeline Example")
    print("=" * 60)
    
    # Step 1: Create sample data
    print("\n[1] Creating sample OHLCV data...")
    candles_df = create_sample_data(num_rows=200)
    print(f"Created {len(candles_df)} candles")
    print(f"Date range: {candles_df['timestamp'].min()} to {candles_df['timestamp'].max()}")
    print(f"Price range: ${candles_df['close'].min():.2f} - ${candles_df['close'].max():.2f}")
    
    # Step 2: Configure feature plugins
    print("\n[2] Configuring feature plugins...")
    plugins = [
        SMA(window=20),
        SMA(window=50),
        EMA(window=12),
        EMA(window=26),
        RSI(window=14),
        MACD(fast=12, slow=26, signal=9),
        VWAP(),
        RollingVolume(window=20),
    ]
    print(f"Configured {len(plugins)} plugins:")
    for plugin in plugins:
        print(f"  - {plugin.name} v{plugin.version}")
        print(f"    Output columns: {plugin.get_output_columns()}")
    
    # Step 3: Execute feature pipeline
    print("\n[3] Executing feature pipeline...")
    executor = FeaturePipelineExecutor()
    executor._plugins = plugins
    
    features_df = executor.execute(
        candles_df=candles_df,
        validate_immutability=True
    )
    
    print(f"Features computed: {len(features_df)} rows")
    print(f"Total columns: {len(features_df.columns)}")
    print(f"New feature columns: {len(features_df.columns) - len(candles_df.columns)}")
    print("\nFeature columns:")
    for col in features_df.columns:
        if col not in candles_df.columns:
            print(f"  - {col}")
    
    # Step 4: Write features to Parquet
    print("\n[4] Writing features to Parquet...")
    output_dir = Path("examples/output")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    result = executor.write_features(
        features_df=features_df,
        output_file=output_dir / "features.parquet",
        schema_version="1.0"
    )
    
    print(f"Written to: {result['file_path']}")
    print(f"Fingerprint: {result['fingerprint'][:16]}...")
    print(f"Row count: {result['row_count']}")
    print(f"Schema version: {result['schema_version']}")
    
    # Step 5: Compute path metrics
    print("\n[5] Computing path metrics...")
    computer = PathMetricsComputer()
    
    paths_df = computer.compute_all_paths(
        df=features_df,
        price_column='close',
        volatility_window=20,
        mint_column='mint'
    )
    
    print(f"Path metrics computed: {len(paths_df)} rows")
    print(f"Path metric columns: {len(paths_df.columns)}")
    print("\nPath metric columns:")
    for col in paths_df.columns:
        print(f"  - {col}")
    
    # Step 6: Write path metrics to Parquet
    print("\n[6] Writing path metrics to Parquet...")
    path_result = computer.write_paths(
        paths_df=paths_df,
        output_file=output_dir / "paths.parquet",
        schema_version="1.0"
    )
    
    print(f"Written to: {path_result['file_path']}")
    print(f"Fingerprint: {path_result['fingerprint'][:16]}...")
    print(f"Row count: {path_result['row_count']}")
    
    # Step 7: Display sample results
    print("\n[7] Sample results:")
    print("\nLast 5 rows of features:")
    display_cols = ['timestamp', 'close', 'sma_20', 'ema_12', 'rsi_14', 'vwap']
    print(features_df[display_cols].tail())
    
    print("\nLast 5 rows of path metrics:")
    path_display_cols = ['timestamp', 'drawdown', 'volatility', 'returns', 'cumulative_returns']
    print(paths_df[path_display_cols].tail())
    
    # Step 8: Summary statistics
    print("\n[8] Summary statistics:")
    print(f"\nPrice statistics:")
    print(f"  Initial price: ${candles_df['close'].iloc[0]:.2f}")
    print(f"  Final price: ${candles_df['close'].iloc[-1]:.2f}")
    print(f"  Total return: {(candles_df['close'].iloc[-1] / candles_df['close'].iloc[0] - 1) * 100:.2f}%")
    
    print(f"\nFeature statistics:")
    print(f"  SMA 20 (last): ${features_df['sma_20'].iloc[-1]:.2f}")
    print(f"  RSI 14 (last): {features_df['rsi_14'].iloc[-1]:.2f}")
    print(f"  VWAP (last): ${features_df['vwap'].iloc[-1]:.2f}")
    
    print(f"\nPath metrics:")
    print(f"  Max drawdown: {paths_df['drawdown'].min() * 100:.2f}%")
    print(f"  Avg volatility: {paths_df['volatility'].mean() * 100:.2f}%")
    print(f"  Cumulative return: {paths_df['cumulative_returns'].iloc[-1] * 100:.2f}%")
    
    print("\n" + "=" * 60)
    print("Example completed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    main()

