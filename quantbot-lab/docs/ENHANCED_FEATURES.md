# Enhanced Features Guide

This document describes the enhanced features added to the simulator:
- Parallel execution for performance optimization
- Cost models (fees and slippage)
- Risk management and circuit breakers
- Enhanced fill models (TWAP slippage)
- Performance profiling

## Table of Contents

1. [Parallel Execution](#parallel-execution)
2. [Cost Models](#cost-models)
3. [Risk Management](#risk-management)
4. [Enhanced Fill Models](#enhanced-fill-models)
5. [Performance Profiling](#performance-profiling)

---

## Parallel Execution

The parallel execution system enables running multiple independent operations simultaneously to improve performance.

### Features

- **Multiple backtest runs**: Run different RunSpecs in parallel
- **Parallel metric computation**: Compute independent metrics simultaneously
- **Batch token processing**: Process multiple tokens concurrently
- **Grid search optimization**: Parallel parameter evaluation

### Usage

#### Parallel Backtest Runs

```python
from simulator.parallel import ParallelExecutor

executor = ParallelExecutor(max_workers=4)

# Define backtest configurations
configs = [
    {"run_id": "strategy_1", "param1": 0.1, "param2": 0.2},
    {"run_id": "strategy_2", "param1": 0.2, "param2": 0.3},
]

def simulator_factory(config):
    # Create and run simulator
    return create_and_run_simulator(config)

# Run in parallel
results = executor.run_parallel_simulations(
    simulation_configs=configs,
    simulator_factory=simulator_factory,
)
```

#### Parallel Metrics

```python
from simulator.parallel import ParallelExecutor

executor = ParallelExecutor()

# Define metric configurations
metric_configs = [
    {"plugin": "SharpeRatio", "params": {}},
    {"plugin": "SortinoRatio", "params": {}},
    {"plugin": "MaxDrawdown", "params": {}},
]

def metric_factory(name, params):
    return MetricPluginRegistry.create(name=name, version="1.0.0", params=params)

# Compute metrics in parallel
all_metrics = executor.run_parallel_metrics(
    trades_df=trades_df,
    events_df=events_df,
    metric_configs=metric_configs,
    metric_factory=metric_factory,
    initial_capital=10000.0,
)
```

#### Grid Search with Parallel Execution

```python
from simulator.optimization.grid_search import optimize_policy_from_files

# Enable parallel execution (default: True)
best_params, best_score, results_df = optimize_policy_from_files(
    alerts_file=alerts_file,
    candles_file=candles_file,
    truth_file=truth_file,
    base_runspec=runspec,
    param_space={
        "stop_loss_pct": [0.05, 0.10, 0.15],
        "take_profit_pct": [0.10, 0.20, 0.30],
    },
    output_dir=output_dir,
    enable_parallel=True,  # Enable parallel execution
    max_workers=4,  # Number of parallel workers
)
```

### Configuration

- **max_workers**: Maximum number of parallel workers (default: CPU count + 4)
- **use_processes**: Use process-based parallelism for CPU-bound tasks (default: False for threads)
- **enable_parallel**: Enable/disable parallel execution (default: True)

### Performance Considerations

- **I/O-bound tasks**: Use threads (default)
- **CPU-bound tasks**: Use processes
- **Worker count**: Optimal is typically `min(32, CPU_count + 4)`
- **Memory**: Each parallel worker requires separate memory

---

## Cost Models

The simulator now includes trading costs: fees and slippage.

### Trading Fees

Configurable maker/taker fees:

```python
from simulator.costs.fees import TradingFees

fees = TradingFees(
    maker_fee_pct=0.0002,  # 0.02% maker fee
    taker_fee_pct=0.0005,  # 0.05% taker fee
)

# Calculate fees
entry_fee = fees.calculate_entry_fee(10000.0, is_maker=False)
exit_fee = fees.calculate_exit_fee(10000.0, is_maker=True)
total_fees = entry_fee + exit_fee
```

### Market Impact (Slippage)

Models price impact based on order size:

```python
from simulator.costs.slippage import MarketImpactModel

model = MarketImpactModel(
    impact_coefficient=0.1,
    min_slippage_pct=0.0001,  # 0.01% minimum
    max_slippage_pct=0.05,     # 5% maximum
)

slippage = model.calculate_slippage(
    order_size=1000.0,
    candle_volume=10000.0,
    base_price=100.0,
)
```

### Using Costs in Simulator

```python
from simulator.replay import CandleReplaySimulator
from simulator.costs.fees import TradingFees
from simulator.costs.slippage import MarketImpactModel

simulator = CandleReplaySimulator(
    candles_df=candles_df,
    features_df=features_df,
    signal_executor=signal_executor,
    execution_executor=execution_executor,
    fill_model=fill_model,
    initial_capital=10000.0,
    trading_fees=TradingFees(),  # Enable fees
    market_impact_model=MarketImpactModel(),  # Enable slippage
    apply_costs=True,  # Apply costs to P&L
)

results = simulator.run()

# Results include cost metrics
print(f"Total fees: {results['total_fees']:.2f}")
print(f"Total slippage cost: {results['total_slippage_cost']:.2f}")
print(f"Net return: {results['net_return']:.2f}")
```

---

## Risk Management

Comprehensive risk management with limits and circuit breakers.

### Risk Limits

```python
from simulator.state import PositionState

state = PositionState(initial_capital=10000.0)

# Set risk limits
state.set_risk_limits(
    max_position_size=5000.0,      # Maximum position size
    max_drawdown_pct=0.20,         # Maximum drawdown (20%)
    max_loss_per_trade=500.0,      # Maximum loss per trade
    max_daily_loss=1000.0,         # Maximum daily loss
    max_leverage=2.0,              # Maximum leverage
    max_consecutive_losses=5,      # Circuit breaker threshold
)
```

### Circuit Breakers

Automatically triggered when limits are exceeded:

```python
# Circuit breakers activate on:
# - Maximum loss per trade exceeded
# - Maximum consecutive losses reached
# - Maximum daily loss exceeded
# - Maximum drawdown exceeded

# Check if circuit breaker is active
if state.circuit_breaker_active:
    print(f"Circuit breaker active: {state.circuit_breaker_reason}")
    
    # Reset circuit breaker
    state.reset_circuit_breaker("manual reset")
```

### Risk Validation

```python
# Check if position size violates limits
is_valid, error_msg = state.check_risk_limits(
    position_size=1000.0,
    price=100.0,
)

if not is_valid:
    print(f"Risk limit violation: {error_msg}")
```

---

## Enhanced Fill Models

### TWAP Slippage Fill

Time-Weighted Average Price (TWAP) fill model with sophisticated slippage:

```python
from simulator.fills.plugins.twap_slippage_fill import TWAPSlippageFill

fill_model = TWAPSlippageFill(
    params={
        "twap_window": 20,              # TWAP calculation window
        "base_slippage_pct": 0.001,     # Base slippage (0.1%)
        "market_impact_factor": 0.1,    # Market impact factor
        "execution_distribution": "uniform",  # Execution timing
    }
)
```

### Execution Distribution

- **uniform**: Distributed evenly across candle
- **start**: Execute at candle open
- **end**: Execute at candle close
- **middle**: Execute at midpoint

### Available Fill Models

1. **ClosePriceFill**: Execute at candle close (no slippage)
2. **FixedSlippageFill**: Fixed percentage slippage
3. **VolumeSlippageFill**: Volume-based slippage
4. **LatencyFill**: Execution delay simulation
5. **TWAPSlippageFill**: TWAP-based slippage (new)

---

## Performance Profiling

Profile simulation performance to identify bottlenecks.

### Basic Usage

```python
from simulator.profiling import PerformanceProfiler

profiler = PerformanceProfiler(enable_profiling=True)

# Profile an operation
with profiler.time_operation("feature_computation"):
    compute_features()

# Profile a function
@profiler.profile_function
def my_function():
    pass

# Get timing summary
summary = profiler.get_timing_summary()
print(f"Total time: {summary['total_time']:.4f}s")

# Save timing report
profiler.save_timing_report("timing_report.txt")
```

### Advanced Profiling

```python
# Profile with cProfile
with profiler.profile_block("simulation"):
    run_simulation()

# Print profile stats
profiler.print_profile_stats(sort_by="cumulative", limit=20)

# Save profile stats
profiler.save_profile_stats("profile.stats")
```

### Global Profiler

```python
from simulator.profiling import profile, profile_operation

# Use decorator
@profile
def my_function():
    pass

# Use context manager
with profile_operation("my_operation"):
    do_work()
```

### Timing Report Format

```
Performance Timing Report
================================================================================
Total Time: 123.4567s

Operations (sorted by time):
--------------------------------------------------------------------------------
Operation                                              Total        Calls          Avg      %
--------------------------------------------------------------------------------
simulator.replay.CandleReplaySimulator.run         45.1234s         1      45.1234s  36.5%
features.executor.FeaturePipelineExecutor.execute  30.4567s         1      30.4567s  24.7%
...
```

---

## Best Practices

### Parallel Execution

1. **Use for independent operations**: Only parallelize operations that don't depend on each other
2. **Choose appropriate workers**: Start with `CPU_count + 4` and adjust based on workload
3. **Monitor memory**: Each worker uses memory; don't exceed available RAM
4. **Handle errors**: Parallel execution should handle failures gracefully

### Cost Models

1. **Realistic fees**: Use market-appropriate fee rates
2. **Consider slippage**: Large orders should use volume-based or TWAP slippage
3. **Compare with/without costs**: Run backtests with and without costs to understand impact

### Risk Management

1. **Set appropriate limits**: Start conservative and adjust based on results
2. **Monitor circuit breakers**: Track when circuit breakers activate
3. **Validate before entry**: Always check risk limits before entering positions

### Performance Profiling

1. **Profile regularly**: Identify bottlenecks early
2. **Focus on hot paths**: Optimize operations that take most time
3. **Compare before/after**: Profile before and after optimizations

---

## Examples

See `examples/parallel_backtesting_example.py` for complete examples of:
- Parallel backtest execution
- Parallel metric computation
- Batch token processing

---

## References

- `simulator/parallel.py`: Parallel execution implementation
- `simulator/costs/`: Cost models (fees, slippage)
- `simulator/state.py`: Risk management implementation
- `simulator/fills/plugins/`: Fill model implementations
- `simulator/profiling.py`: Performance profiling utilities

