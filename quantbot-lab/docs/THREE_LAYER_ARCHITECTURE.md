# Three-Layer Backtesting Architecture

**Version**: 1.0  
**Last Updated**: January 20, 2026  
**Status**: Implemented

---

## Overview

The three-layer backtesting architecture separates concerns into three distinct layers:

1. **Truth Layer**: What actually happened in the market (objective reality)
2. **Policy Layer**: What we would have done with a trading policy (strategy execution)
3. **Optimization Layer**: What parameters are optimal (parameter tuning)

This separation enables:
- **Objective Analysis**: Truth Layer provides unbiased market metrics
- **Strategy Testing**: Policy Layer tests different strategies on same truth
- **Parameter Tuning**: Optimization Layer finds best parameters systematically

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                      Truth Layer                             │
│  (What Happened - Objective Reality)                         │
│                                                               │
│  Input: alerts.parquet + candles.parquet                     │
│  Process: Compute path metrics without policy                │
│  Output: truth_layer.parquet                                 │
│                                                               │
│  Metrics:                                                     │
│  • 2x/3x/4x/5x/10x hits                                      │
│  • ATH/ATL (All-Time High/Low)                               │
│  • Time-to-multiples                                         │
│  • Drawdowns                                                  │
│  • Transitions (2x→3x, 3x→4x, etc.)                          │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│                      Policy Layer                            │
│  (What We Would Do - Strategy Execution)                     │
│                                                               │
│  Input: truth_layer.parquet + policy configuration           │
│  Process: Replay candles with trading policy                 │
│  Output: events.parquet → trades.parquet → metrics           │
│                                                               │
│  Policies:                                                    │
│  • FixedStop (fixed stop loss/take profit)                   │
│  • TrailingStop (trailing stop loss)                         │
│  • LadderExits (partial exits at levels)                     │
│  • BreakEvenRule (move stop to break-even)                   │
│  • ReEntryRule (re-entry logic)                              │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│                   Optimization Layer                         │
│  (What's Optimal - Parameter Tuning)                         │
│                                                               │
│  Input: truth_layer.parquet + parameter space                │
│  Process: Grid search over parameters                        │
│  Output: optimization_results.parquet + best parameters      │
│                                                               │
│  Features:                                                    │
│  • Grid search over parameter space                          │
│  • Constraint-based filtering                                │
│  • Multiple scoring functions                                │
│  • Parallel evaluation (future)                              │
└─────────────────────────────────────────────────────────────┘
```

---

## Layer 1: Truth Layer

### Purpose

Compute objective market metrics for each alert without applying any trading policy. This provides the "ground truth" of what happened in the market.

### Implementation

**Module**: `simulator/path_metrics.py`

**Key Class**: `TruthLayerMetrics`

### Metrics Computed

| Metric | Description | Type |
|--------|-------------|------|
| `entry_price` | Price at alert time | float |
| `ath` | All-time high reached | float |
| `atl` | All-time low reached | float |
| `max_multiple` | Maximum multiple reached (price / entry) | float |
| `min_multiple` | Minimum multiple reached | float |
| `hit_2x` | Whether 2x was hit | boolean |
| `hit_3x` | Whether 3x was hit | boolean |
| `hit_4x` | Whether 4x was hit | boolean |
| `hit_5x` | Whether 5x was hit | boolean |
| `hit_10x` | Whether 10x was hit | boolean |
| `time_to_2x` | Time to reach 2x (seconds) | float or null |
| `time_to_3x` | Time to reach 3x (seconds) | float or null |
| `time_to_4x` | Time to reach 4x (seconds) | float or null |
| `time_to_5x` | Time to reach 5x (seconds) | float or null |
| `time_to_10x` | Time to reach 10x (seconds) | float or null |
| `max_drawdown` | Maximum drawdown from entry | float |
| `transitions` | Transitions between multiples | string |
| `num_transitions` | Number of transitions | int |

### CLI Usage

```bash
# Run Truth Layer backtest
quantbot path-only --from 2024-01-01 --to 2024-01-31 --caller MyBot

# With lookforward window (analyze only first N days)
quantbot path-only --from 2024-01-01 --to 2024-01-31 --caller MyBot --lookforward-days 7
```

### Output

**File**: `truth_layer.parquet`

**Schema**:
```
alert_id: string
mint: string
caller_name: string
entry_time: timestamp
entry_price: float
ath: float
atl: float
ath_time: timestamp
atl_time: timestamp
max_multiple: float
min_multiple: float
hit_2x: boolean
hit_3x: boolean
hit_4x: boolean
hit_5x: boolean
hit_10x: boolean
time_to_2x: float (nullable)
time_to_3x: float (nullable)
time_to_4x: float (nullable)
time_to_5x: float (nullable)
time_to_10x: float (nullable)
max_drawdown: float
max_drawdown_time: timestamp
transitions: string
num_transitions: int
```

### Example Output

```
alert_id: "alert_001"
caller_name: "MyBot"
entry_price: 100.0
hit_2x: true
hit_3x: true
hit_4x: false
time_to_2x: 3600.0  # 1 hour
time_to_3x: 7200.0  # 2 hours
max_multiple: 3.5
transitions: "2.0x->3.0x"
```

---

## Layer 2: Policy Layer

### Purpose

Apply trading policies to historical data via candle replay. This simulates what we would have done with a specific trading strategy.

### Implementation

**Module**: `simulator/policy_executor.py`

**Key Class**: `PolicyLayerExecutor`

### Policies Available

| Policy | Description | Parameters |
|--------|-------------|------------|
| `FixedStop` | Fixed stop loss and take profit | `stop_loss_pct`, `take_profit_pct` |
| `TrailingStop` | Trailing stop loss | `distance`, `distance_type`, `activation_profit_pct` |
| `LadderExits` | Partial exits at price levels | `levels`, `quantities` |
| `BreakEvenRule` | Move stop to break-even | `profit_threshold` |
| `ReEntryRule` | Re-entry logic | `cooldown_candles` |
| `PositionSizing` | Position sizing logic | `risk_per_trade`, `max_position_size` |

### CLI Usage

```bash
# Run Policy Layer backtest with FixedStop
quantbot policy --from 2024-01-01 --to 2024-01-31 --caller MyBot \
  --policy FixedStop --stop-loss 0.05 --take-profit 0.10

# Run with TrailingStop
quantbot policy --from 2024-01-01 --to 2024-01-31 --caller MyBot \
  --policy TrailingStop
```

### Process Flow

1. Load materialized data (alerts.parquet, candles.parquet)
2. Compute Truth Layer metrics
3. For each alert:
   - Initialize position state
   - Replay candles chronologically
   - Apply policy at each candle
   - Generate trade events (entries, exits, stop changes)
4. Write events.parquet
5. Derive trades from events
6. Calculate metrics

### Output

**File**: `events.parquet`

**Schema**: Standard event ledger schema (see FR-10 in PRD)

---

## Layer 3: Optimization Layer

### Purpose

Search parameter space to find optimal policy parameters using grid search with constraints.

### Implementation

**Module**: `simulator/optimization/grid_search.py`

**Key Class**: `GridSearchOptimizer`

### Optimization Process

1. Define parameter space (e.g., stop_loss_pct: [0.03, 0.05, 0.07, 0.10])
2. Define constraints (e.g., min_trades: 10, max_drawdown: 0.20)
3. Define scoring function (e.g., Sharpe ratio, return/drawdown ratio)
4. Generate all parameter combinations
5. For each combination:
   - Run Policy Layer backtest
   - Calculate metrics
   - Check constraints
   - Calculate score
6. Return best parameters

### CLI Usage

```bash
# Run optimization for FixedStop policy
quantbot optimize --from 2024-01-01 --to 2024-01-31 --caller MyBot \
  --policy FixedStop --max-evals 20

# Optimization searches over default parameter space:
# stop_loss_pct: [0.03, 0.05, 0.07, 0.10]
# take_profit_pct: [0.10, 0.15, 0.20, 0.30]
# Total: 16 combinations
```

### Scoring Functions

| Scorer | Description | Formula |
|--------|-------------|---------|
| `HardContractScorer` | Risk-adjusted return with constraints | `return / drawdown` with min_trades, min_win_rate, max_drawdown |
| `SharpeRatioScorer` | Sharpe ratio | `(return - risk_free) / std_dev` |
| `ReturnToDrawdownScorer` | Return to drawdown ratio | `return / max_drawdown` |
| `ProfitFactorScorer` | Profit factor | `gross_profit / gross_loss` |

### Constraints

| Constraint | Description | Example |
|------------|-------------|---------|
| `min_trades` | Minimum number of trades | 10 |
| `min_win_rate` | Minimum win rate | 0.40 (40%) |
| `max_drawdown` | Maximum drawdown allowed | 0.30 (30%) |
| `min_sharpe` | Minimum Sharpe ratio | 1.0 |

### Output

**File**: `optimization_results.parquet`

**Schema**:
```
params: dict (parameter combination)
score: float
constraint_pass: boolean
num_trades: int
error: string (nullable)
```

---

## Workflow Examples

### Example 1: Full Three-Layer Workflow

```bash
# Step 1: Compute Truth Layer
quantbot path-only --from 2024-01-01 --to 2024-01-31 --caller MyBot
# Output: truth_layer.parquet with objective metrics

# Step 2: Test a specific policy
quantbot policy --from 2024-01-01 --to 2024-01-31 --caller MyBot \
  --policy FixedStop --stop-loss 0.05 --take-profit 0.10
# Output: events.parquet with policy execution results

# Step 3: Optimize policy parameters
quantbot optimize --from 2024-01-01 --to 2024-01-31 --caller MyBot \
  --policy FixedStop
# Output: optimization_results.parquet with best parameters
```

### Example 2: Caller Comparison

```bash
# Compute Truth Layer for all callers
quantbot path-only --from 2024-01-01 --to 2024-01-31

# Generate leaderboard
quantbot leaderboard runs/truth_abc123/truth_layer.parquet --top 10
# Output: Ranked list of callers by performance
```

### Example 3: Testing Different Execution Models

```bash
# Test with perfect fill (no slippage)
quantbot policy --from 2024-01-01 --to 2024-01-31 --caller MyBot \
  --policy FixedStop --fill-model ClosePriceFill

# Test with fixed slippage
quantbot policy --from 2024-01-01 --to 2024-01-31 --caller MyBot \
  --policy FixedStop --fill-model FixedSlippageFill

# Test with volume-based slippage
quantbot policy --from 2024-01-01 --to 2024-01-31 --caller MyBot \
  --policy FixedStop --fill-model VolumeSlippageFill

# Test with latency
quantbot policy --from 2024-01-01 --to 2024-01-31 --caller MyBot \
  --policy FixedStop --fill-model LatencyFill
```

---

## Design Principles

### 1. Separation of Concerns

Each layer has a single responsibility:
- Truth Layer: Measure market reality
- Policy Layer: Execute strategy
- Optimization Layer: Find best parameters

### 2. Reusability

Truth Layer results can be reused for multiple policy tests without recomputation.

### 3. Composability

Policies, execution models, and scoring functions are composable plugins.

### 4. Reproducibility

All layers produce immutable Parquet files with fingerprints for reproducibility.

### 5. Determinism

All computations are deterministic (seed-controlled randomness only).

---

## API Reference

### Truth Layer API

```python
from simulator.path_metrics import TruthLayerMetrics, compute_truth_layer_from_files

# Compute from DataFrames
computer = TruthLayerMetrics()
truth_df = computer.compute_truth_layer(alerts_df, candles_df)

# Compute from files
truth_result = compute_truth_layer_from_files(
    alerts_file=Path("alerts.parquet"),
    candles_file=Path("candles.parquet"),
    output_file=Path("truth_layer.parquet"),
    lookforward_window=timedelta(days=7),  # Optional
)
```

### Policy Layer API

```python
from simulator.policy_executor import PolicyLayerExecutor, execute_policy_from_files

# Execute from DataFrames
executor = PolicyLayerExecutor()
result = executor.execute_policy_backtest(
    alerts_df=alerts_df,
    candles_df=candles_df,
    truth_df=truth_df,
    execution_policies=[policy1, policy2],
    fill_model=fill_model,
    output_dir=Path("results"),
)

# Execute from files
policy_result = execute_policy_from_files(
    alerts_file=Path("alerts.parquet"),
    candles_file=Path("candles.parquet"),
    truth_file=Path("truth_layer.parquet"),
    runspec=runspec,
    output_dir=Path("results"),
)
```

### Optimization Layer API

```python
from simulator.optimization.grid_search import GridSearchOptimizer, optimize_policy_from_files

# Define parameter space
param_space = {
    "stop_loss_pct": [0.03, 0.05, 0.07, 0.10],
    "take_profit_pct": [0.10, 0.15, 0.20, 0.30],
}

# Define constraints
constraints = {
    "min_trades": 10,
    "max_drawdown": 0.20,
}

# Run optimization
best_params, best_score, results_df = optimize_policy_from_files(
    alerts_file=Path("alerts.parquet"),
    candles_file=Path("candles.parquet"),
    truth_file=Path("truth_layer.parquet"),
    base_runspec=runspec,
    param_space=param_space,
    output_dir=Path("optimization"),
    policy_plugin_name="FixedStop",
    constraints=constraints,
)
```

---

## Performance Considerations

### Truth Layer

- **Computation Time**: O(n * m) where n = alerts, m = candles per alert
- **Memory**: Processes alerts sequentially, memory-efficient
- **Parallelization**: Can parallelize across alerts (future enhancement)

### Policy Layer

- **Computation Time**: O(n * m * p) where p = policy complexity
- **Memory**: Maintains position state per alert
- **Parallelization**: Can parallelize across alerts (future enhancement)

### Optimization Layer

- **Computation Time**: O(c * n * m * p) where c = combinations
- **Memory**: Runs evaluations sequentially
- **Parallelization**: Can parallelize evaluations (future enhancement)

**Recommendations**:
- Use lookforward windows to limit analysis period
- Filter alerts to specific callers/tokens
- Limit parameter space size for faster optimization
- Use max_evaluations to cap computation time

---

## Best Practices

### 1. Start with Truth Layer

Always compute Truth Layer first to understand market reality:
```bash
quantbot path-only --from 2024-01-01 --to 2024-01-31 --caller MyBot
```

### 2. Test Policies Individually

Test each policy on same Truth Layer data:
```bash
quantbot policy --from 2024-01-01 --to 2024-01-31 --caller MyBot --policy FixedStop
quantbot policy --from 2024-01-01 --to 2024-01-31 --caller MyBot --policy TrailingStop
```

### 3. Optimize After Manual Testing

Only optimize after understanding which policies work:
```bash
quantbot optimize --from 2024-01-01 --to 2024-01-31 --caller MyBot --policy FixedStop
```

### 4. Use Leaderboard for Caller Selection

Identify best callers before deep analysis:
```bash
quantbot leaderboard runs/truth_abc/truth_layer.parquet --top 10
```

### 5. Validate Results

Always validate run folders after execution:
```bash
quantbot validate runs/truth_abc
quantbot validate runs/policy_def
```

---

## Integration with Existing Features

### With Materializer

Truth Layer uses materialized inputs:
- `alerts.parquet` (from DuckDB)
- `candles.parquet` (from ClickHouse)

### With Simulator

Policy Layer uses existing simulator:
- `CandleReplaySimulator`
- `ExecutionPolicyPlugins`
- `FillModelPlugins`

### With Metrics

Policy Layer generates standard outputs:
- `events.parquet` (event ledger)
- `trades.parquet` (derived trades)
- `metrics.parquet` (performance metrics)

### With Reports

All layers integrate with reporting:
- Truth Layer → Caller analytics
- Policy Layer → Standard metrics
- Optimization Layer → Optimization reports

---

## Future Enhancements

### Short-term

- [ ] Parallel evaluation in Optimization Layer
- [ ] Additional scoring functions (Kelly criterion, etc.)
- [ ] Bayesian optimization
- [ ] Random search optimization

### Medium-term

- [ ] Multi-objective optimization (Pareto frontier)
- [ ] Adaptive parameter spaces
- [ ] Early stopping for optimization
- [ ] Visualization of optimization results

### Long-term

- [ ] Distributed optimization (Ray, Dask)
- [ ] Online optimization (continuous parameter tuning)
- [ ] Meta-learning for parameter initialization
- [ ] Ensemble strategies

---

## References

- **PRD**: `tasks/prd-backtesting-platform.md`
- **Consolidation Review**: `docs/quantbot-consolidation-review.md`
- **Implementation Summary**: `IMPLEMENTATION_SUMMARY.md`
- **Original Concept**: QuantBot consolidation work (`@quantbot/backtest`, `@quantbot/lab`)

---

## Conclusion

The three-layer backtesting architecture provides a powerful framework for:
1. Understanding market reality (Truth Layer)
2. Testing trading strategies (Policy Layer)
3. Finding optimal parameters (Optimization Layer)

This separation of concerns enables systematic strategy development and evaluation with full reproducibility and auditability.

**Status**: ✅ **Fully Implemented**  
**Last Updated**: January 20, 2026

