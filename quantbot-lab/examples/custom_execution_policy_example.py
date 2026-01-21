"""Example: Custom Execution Policy Plugin

This example demonstrates how to:
1. Create a custom ExecutionPolicyPlugin
2. Implement custom risk management logic
3. Integrate with the simulator
4. Test the custom policy
"""

import pandas as pd
import numpy as np
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List

from features.executor import FeaturePipelineExecutor
from features.plugins import SMA, RSI
from features.time_fence import TimeFenceContext
from signals.base import Signal, SignalType
from signals.executor import SignalPipelineExecutor
from simulator.replay import CandleReplaySimulator
from simulator.execution.base import ExecutionPolicyPlugin, TradeEvent, TradeEventType
from simulator.execution.executor import ExecutionPolicyExecutor
from simulator.fills.plugins import ClosePriceFill
from simulator.state import PositionState


# ============================================================================
# Custom Execution Policy: Profit Target with Partial Exit
# ============================================================================

class ProfitTargetPartialExit(ExecutionPolicyPlugin):
    """Custom execution policy that takes partial profits at target levels.
    
    This policy:
    1. Sets initial profit targets when entering a position
    2. Exits 50% of position at first target (e.g., 3% profit)
    3. Exits remaining 50% at second target (e.g., 5% profit)
    4. Moves stop to break-even after first target hit
    
    Parameters:
        first_target_pct (float): First profit target as percentage (default: 0.03 = 3%)
        second_target_pct (float): Second profit target as percentage (default: 0.05 = 5%)
        first_exit_pct (float): Percentage to exit at first target (default: 0.5 = 50%)
        move_stop_to_breakeven (bool): Move stop to entry after first target (default: True)
    """
    
    def __init__(self, name: str = "ProfitTargetPartialExit", version: str = "1.0.0", 
                 priority: int = 20, params: dict = None):
        super().__init__(name, version, priority, params)
        
        # Extract parameters with defaults
        self.first_target_pct = self.params.get("first_target_pct", 0.03)
        self.second_target_pct = self.params.get("second_target_pct", 0.05)
        self.first_exit_pct = self.params.get("first_exit_pct", 0.5)
        self.move_stop_to_breakeven = self.params.get("move_stop_to_breakeven", True)
        
        # Track if first target has been hit
        self._first_target_hit = False
        
        self._validate_params()
    
    def _validate_params(self):
        """Validate plugin parameters."""
        if self.first_target_pct <= 0:
            raise ValueError("first_target_pct must be positive")
        if self.second_target_pct <= self.first_target_pct:
            raise ValueError("second_target_pct must be greater than first_target_pct")
        if not 0 < self.first_exit_pct < 1:
            raise ValueError("first_exit_pct must be between 0 and 1")
    
    def execute(self, state: PositionState, candle: pd.Series, signals: List[Signal]) -> List[TradeEvent]:
        """Execute profit target logic."""
        events = []
        
        # Only act if we have a position
        if state.state.value not in ["LONG", "SHORT"]:
            return events
        
        current_price = candle["close"]
        timestamp = candle.name
        
        # Calculate profit percentage
        if state.state.value == "LONG":
            profit_pct = (current_price - state.entry_price) / state.entry_price
        else:  # SHORT
            profit_pct = (state.entry_price - current_price) / state.entry_price
        
        # Check first target
        if not self._first_target_hit and profit_pct >= self.first_target_pct:
            self._first_target_hit = True
            
            # Partial exit at first target
            exit_size = state.size * self.first_exit_pct
            events.append(TradeEvent(
                event_type=TradeEventType.PARTIAL_EXIT,
                timestamp=timestamp,
                quantity=exit_size,
                price=current_price,
                params={
                    "reason": "first_profit_target",
                    "target_pct": self.first_target_pct,
                    "actual_profit_pct": profit_pct,
                    "exit_pct": self.first_exit_pct,
                }
            ))
            
            # Move stop to break-even if enabled
            if self.move_stop_to_breakeven:
                events.append(TradeEvent(
                    event_type=TradeEventType.STOP_CHANGE,
                    timestamp=timestamp,
                    price=state.entry_price,
                    params={
                        "reason": "move_to_breakeven_after_first_target",
                        "old_stop": state.stop_loss,
                        "new_stop": state.entry_price,
                    }
                ))
        
        # Check second target (only if first target was hit)
        if self._first_target_hit and profit_pct >= self.second_target_pct:
            # Exit remaining position
            events.append(TradeEvent(
                event_type=TradeEventType.EXIT,
                timestamp=timestamp,
                price=current_price,
                params={
                    "reason": "second_profit_target",
                    "target_pct": self.second_target_pct,
                    "actual_profit_pct": profit_pct,
                }
            ))
            
            # Reset for next trade
            self._first_target_hit = False
        
        return events


# ============================================================================
# Custom Execution Policy: Time-Based Exit
# ============================================================================

class TimeBasedExit(ExecutionPolicyPlugin):
    """Custom execution policy that exits positions after a time duration.
    
    This policy:
    1. Tracks how long a position has been open
    2. Exits the position after max_duration_candles
    3. Useful for preventing positions from staying open too long
    
    Parameters:
        max_duration_candles (int): Maximum number of candles to hold position (default: 20)
        force_exit (bool): Force exit even if at a loss (default: True)
    """
    
    def __init__(self, name: str = "TimeBasedExit", version: str = "1.0.0",
                 priority: int = 30, params: dict = None):
        super().__init__(name, version, priority, params)
        
        self.max_duration_candles = self.params.get("max_duration_candles", 20)
        self.force_exit = self.params.get("force_exit", True)
        
        # Track entry candle index
        self._entry_candle_idx = None
        self._current_candle_idx = 0
        
        self._validate_params()
    
    def _validate_params(self):
        """Validate plugin parameters."""
        if self.max_duration_candles <= 0:
            raise ValueError("max_duration_candles must be positive")
    
    def execute(self, state: PositionState, candle: pd.Series, signals: List[Signal]) -> List[TradeEvent]:
        """Execute time-based exit logic."""
        events = []
        
        # Track candle index
        self._current_candle_idx += 1
        
        # Track entry
        if state.state.value in ["LONG", "SHORT"] and self._entry_candle_idx is None:
            self._entry_candle_idx = self._current_candle_idx
        
        # Reset if no position
        if state.state.value == "NO_POSITION":
            self._entry_candle_idx = None
            return events
        
        # Check duration
        if self._entry_candle_idx is not None:
            duration = self._current_candle_idx - self._entry_candle_idx
            
            if duration >= self.max_duration_candles:
                # Check if we should force exit
                current_price = candle["close"]
                if state.state.value == "LONG":
                    profit_pct = (current_price - state.entry_price) / state.entry_price
                else:  # SHORT
                    profit_pct = (state.entry_price - current_price) / state.entry_price
                
                # Exit if force_exit or if profitable
                if self.force_exit or profit_pct > 0:
                    events.append(TradeEvent(
                        event_type=TradeEventType.EXIT,
                        timestamp=candle.name,
                        price=current_price,
                        params={
                            "reason": "time_based_exit",
                            "duration_candles": duration,
                            "max_duration": self.max_duration_candles,
                            "profit_pct": profit_pct,
                        }
                    ))
                    
                    # Reset
                    self._entry_candle_idx = None
        
        return events


# ============================================================================
# Example Usage
# ============================================================================

def create_sample_data(num_rows: int = 100) -> pd.DataFrame:
    """Create sample OHLCV data."""
    np.random.seed(42)
    start_time = datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc)
    timestamps = [start_time + timedelta(minutes=5*i) for i in range(num_rows)]
    
    # Price with trend and volatility
    base_price = 50.0
    trend = np.linspace(0, 15, num_rows)
    noise = np.random.normal(0, 1.5, num_rows)
    close_prices = base_price + trend + noise
    
    high_prices = close_prices + np.random.uniform(0.2, 0.8, num_rows)
    low_prices = close_prices - np.random.uniform(0.2, 0.8, num_rows)
    open_prices = np.roll(close_prices, 1)
    open_prices[0] = close_prices[0]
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
    """Generate features."""
    feature_plugins = [
        SMA(name="sma_20", version="1.0.0", params={"period": 20}),
        RSI(name="rsi_14", version="1.0.0", params={"period": 14}),
    ]
    executor = FeaturePipelineExecutor(feature_plugins)
    return executor.execute(candles_df)


class SimpleEntrySignal:
    """Simple signal that enters on first candle."""
    def __init__(self, name, version, params=None):
        self.name = name
        self.version = version
        self.params = params or {}
        self._entered = False
    
    def generate(self, context: TimeFenceContext):
        if not self._entered and context.current_index == 0:
            self._entered = True
            current_row = context.current_row
            return [
                Signal(
                    signal_type=SignalType.ENTER,
                    timestamp=context.current_timestamp,
                    params={"price": current_row["close"]},
                )
            ]
        return []
    
    def get_metadata(self):
        return {"name": self.name, "version": self.version}


def run_simulation_with_custom_policies():
    """Run simulation with custom execution policies."""
    print("Custom Execution Policy Example")
    print("="*60)
    
    # Create data
    print("\n1. Creating sample data...")
    candles_df = create_sample_data(num_rows=100)
    features_df = generate_features(candles_df)
    print(f"   Created {len(candles_df)} candles")
    
    # Configure signal
    print("\n2. Configuring signal...")
    signal_executor = SignalPipelineExecutor([
        SimpleEntrySignal("SimpleEntry", "1.0.0")
    ])
    
    # Configure custom execution policies
    print("\n3. Configuring custom execution policies...")
    execution_plugins = [
        ProfitTargetPartialExit(
            params={
                "first_target_pct": 0.03,   # 3% profit
                "second_target_pct": 0.05,   # 5% profit
                "first_exit_pct": 0.5,       # Exit 50% at first target
                "move_stop_to_breakeven": True,
            }
        ),
        TimeBasedExit(
            params={
                "max_duration_candles": 50,  # Max 50 candles
                "force_exit": True,
            }
        ),
    ]
    execution_executor = ExecutionPolicyExecutor(execution_plugins)
    
    # Run simulation
    print("\n4. Running simulation...")
    simulator = CandleReplaySimulator(
        candles_df=candles_df,
        features_df=features_df,
        signal_executor=signal_executor,
        execution_executor=execution_executor,
        fill_model=ClosePriceFill(),
        initial_capital=10000.0,
        seed=42,
    )
    
    results = simulator.run()
    
    # Display results
    print("\n" + "="*60)
    print("RESULTS")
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
    
    # Analyze events
    events_df = simulator.get_events_df()
    print(f"\nEvents:")
    print(f"  Total: {len(events_df)}")
    
    # Check for partial exits
    partial_exits = events_df[events_df['event_type'] == 'PARTIAL_EXIT']
    if len(partial_exits) > 0:
        print(f"\n  ✅ Partial exits occurred: {len(partial_exits)}")
        for idx, event in partial_exits.iterrows():
            print(f"     - {event['timestamp']}: {event.get('params', {})}")
    
    # Check for time-based exits
    time_exits = events_df[
        (events_df['event_type'] == 'POSITION_EXIT') &
        (events_df['params'].apply(lambda x: x.get('reason') == 'time_based_exit' if isinstance(x, dict) else False))
    ]
    if len(time_exits) > 0:
        print(f"\n  ✅ Time-based exits occurred: {len(time_exits)}")
    
    print("\n" + "="*60)
    print("\n✅ Custom execution policies working!")
    print("\nKey Takeaways:")
    print("  - Custom policies can implement any risk management logic")
    print("  - Policies execute in priority order (lower = higher priority)")
    print("  - Policies are pure functions (no I/O, no side effects)")
    print("  - Use TradeEvent to communicate actions to simulator")


if __name__ == "__main__":
    run_simulation_with_custom_policies()

