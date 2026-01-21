"""Example: Simulator Execution

This example demonstrates how to:
1. Create sample OHLCV data
2. Generate features
3. Configure signal plugins
4. Configure execution policy plugins
5. Run simulation
6. Save events to Parquet
7. Analyze results
"""

import pandas as pd
import numpy as np
from datetime import datetime, timezone, timedelta
from pathlib import Path

from features.executor import FeaturePipelineExecutor
from features.plugins import SMA, EMA, VWAP
from signals.executor import SignalPipelineExecutor
from signals.plugins import CrossAboveVWAP
from simulator.replay import CandleReplaySimulator
from simulator.execution.executor import ExecutionPolicyExecutor
from simulator.execution.plugins import TrailingStop, PositionSizing
from simulator.fills.plugins import ClosePriceFill


def create_sample_data(num_rows: int = 100) -> pd.DataFrame:
    """Create sample OHLCV data for demonstration."""
    # Generate timestamps
    start_time = datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc)
    timestamps = [start_time + timedelta(minutes=5*i) for i in range(num_rows)]
    
    # Generate realistic price data with trend and noise
    np.random.seed(42)  # For reproducibility
    base_price = 50.0
    trend = np.linspace(0, 10, num_rows)  # Upward trend
    noise = np.random.normal(0, 1, num_rows)
    close_prices = base_price + trend + noise
    
    # Generate OHLC from close
    high_prices = close_prices + np.random.uniform(0.2, 0.8, num_rows)
    low_prices = close_prices - np.random.uniform(0.2, 0.8, num_rows)
    open_prices = np.roll(close_prices, 1)
    open_prices[0] = close_prices[0]
    
    # Generate volume
    volumes = np.random.uniform(1000, 5000, num_rows)
    
    df = pd.DataFrame({
        'open': open_prices,
        'high': high_prices,
        'low': low_prices,
        'close': close_prices,
        'volume': volumes,
    })
    df.index = pd.DatetimeIndex(timestamps)
    
    return df


def generate_features(candles_df: pd.DataFrame) -> pd.DataFrame:
    """Generate features from candle data."""
    print("Generating features...")
    
    # Configure feature plugins
    feature_plugins = [
        SMA(name="sma_20", version="1.0.0", params={"period": 20}),
        EMA(name="ema_20", version="1.0.0", params={"period": 20}),
        VWAP(name="vwap_20", version="1.0.0", params={"period": 20}),
    ]
    
    # Create executor
    executor = FeaturePipelineExecutor(feature_plugins)
    
    # Execute pipeline
    features_df = executor.execute(candles_df)
    
    print(f"Generated {len(features_df.columns)} features")
    return features_df


def run_simulation(candles_df: pd.DataFrame, features_df: pd.DataFrame) -> dict:
    """Run backtesting simulation."""
    print("\nRunning simulation...")
    
    # Configure signal plugins
    signal_plugins = [
        CrossAboveVWAP(
            name="vwap_cross",
            version="1.0.0",
            params={"vwap_column": "vwap_20"}
        ),
    ]
    signal_executor = SignalPipelineExecutor(signal_plugins)
    
    # Configure execution policy plugins
    execution_plugins = [
        PositionSizing(
            params={
                "risk_per_trade_pct": 0.02,  # Risk 2% per trade
                "max_position_pct": 0.25,     # Max 25% of capital
                "sizing_method": "risk_based",
            }
        ),
        TrailingStop(
            params={
                "distance": 0.02,              # 2% trailing distance
                "distance_type": "percentage",
                "activation_profit_pct": 0.01, # Activate after 1% profit
            }
        ),
    ]
    execution_executor = ExecutionPolicyExecutor(execution_plugins)
    
    # Configure fill model
    fill_model = ClosePriceFill()
    
    # Create simulator
    simulator = CandleReplaySimulator(
        candles_df=candles_df,
        features_df=features_df,
        signal_executor=signal_executor,
        execution_executor=execution_executor,
        fill_model=fill_model,
        initial_capital=10000.0,
        seed=42,  # For deterministic results
    )
    
    # Run simulation
    results = simulator.run()
    
    # Save events
    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)
    events_path = output_dir / "events.parquet"
    fingerprint = simulator.save_events(events_path)
    
    print(f"\nEvents saved to: {events_path}")
    print(f"Fingerprint: {fingerprint[:16]}...")
    
    return results, simulator


def analyze_results(results: dict, simulator: CandleReplaySimulator):
    """Analyze and display simulation results."""
    print("\n" + "="*60)
    print("SIMULATION RESULTS")
    print("="*60)
    
    print(f"\nCapital:")
    print(f"  Initial: ${results['initial_capital']:,.2f}")
    print(f"  Final:   ${results['final_capital']:,.2f}")
    print(f"  Return:  {results['total_return_pct']:.2%}")
    
    print(f"\nTrades:")
    print(f"  Total:     {results['trade_count']}")
    print(f"  Wins:      {results['wins']}")
    print(f"  Losses:    {results['losses']}")
    print(f"  Win Rate:  {results['win_rate']:.2%}")
    
    print(f"\nEvents:")
    print(f"  Total Events: {results['event_count']}")
    
    # Get event breakdown
    events_df = simulator.get_events_df()
    if len(events_df) > 0:
        print(f"\nEvent Types:")
        event_counts = events_df['event_type'].value_counts()
        for event_type, count in event_counts.items():
            print(f"  {event_type}: {count}")
    
    print("\n" + "="*60)


def main():
    """Main execution function."""
    print("Simulator Example")
    print("="*60)
    
    # Step 1: Create sample data
    print("\n1. Creating sample data...")
    candles_df = create_sample_data(num_rows=100)
    print(f"   Created {len(candles_df)} candles")
    print(f"   Date range: {candles_df.index[0]} to {candles_df.index[-1]}")
    print(f"   Price range: ${candles_df['close'].min():.2f} to ${candles_df['close'].max():.2f}")
    
    # Step 2: Generate features
    print("\n2. Generating features...")
    features_df = generate_features(candles_df)
    print(f"   Generated {len(features_df.columns)} features")
    
    # Step 3: Run simulation
    print("\n3. Running simulation...")
    results, simulator = run_simulation(candles_df, features_df)
    
    # Step 4: Analyze results
    print("\n4. Analyzing results...")
    analyze_results(results, simulator)
    
    print("\n✅ Simulation complete!")
    print("\nNext steps:")
    print("  - Review events in output/events.parquet")
    print("  - Adjust signal parameters")
    print("  - Try different execution policies")
    print("  - Run with different seeds for robustness testing")


if __name__ == "__main__":
    main()

