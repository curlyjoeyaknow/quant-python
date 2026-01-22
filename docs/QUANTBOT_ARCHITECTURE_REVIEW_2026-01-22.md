# Project Review — QuantBot Backtesting Lab (v0.1.0)

**Reviewer**: Senior Solutions Architect  
**Date**: January 22, 2026  
**Review Scope**: End-to-end architecture, determinism, data layer, simulation, optimization, and production readiness  
**Tone**: Direct, critical, constructive — optimized for correctness and long-term maintainability

---

## 1) Executive Summary

### Verdict: **🟡 YELLOW (Functional Foundation, Production-Hardening Required)**

This is a **backtesting research lab**, not a trading system. The goal is to rank alert callers and determine optimal trade management strategies through backtests and optimization runs.

### What's Working

1. ✅ **Excellent architectural foundation** - Clean layer separation (Adapters → Materializer → Features → Signals → Simulator → Metrics), port-and-adapter pattern, dependency injection
2. ✅ **Contract-first design** - RunSpec as pipeline graph, Parquet schemas, SHA256 fingerprints, artifacts.json manifest
3. ✅ **Plugin system** - 5 plugin types (Feature, Signal, ExecutionPolicy, FillModel, Metric) with clear interfaces
4. ✅ **Determinism infrastructure** - Seed control, Time Fence API, event ledger as source of truth
5. ✅ **Comprehensive feature set** - All 8 roadmap phases complete (27,300 LOC), optimization workflow, CLI, TUI dashboard
6. ✅ **Good documentation** - PRDs, roadmap, multiple guides, extensive inline documentation

### What's at Risk

1. 🔴 **Determinism not proven** - Gate 1-4 tests exist but incomplete, no proof of byte-identical reproducibility
2. 🔴 **Data layer confusion** - 4 separate storage systems (ClickHouse, DuckDB alerts, Parquet, optimization DB) create schema drift risk
3. 🔴 **Error handling is weak** - 149 bare `except Exception:` blocks silently swallow errors
4. 🔴 **Simulation realism assumptions undocumented** - Fill models, slippage, fees have magic numbers with no justification
5. 🟠 **Optimization can cheat** - Walk-forward validation exists but backtest interface allows future data leakage
6. 🟠 **No coverage validation** - System assumes OHLCV data exists for all alerts, no enforcement
7. 🟠 **Connection/resource leaks** - No connection pooling in practice, no timeouts, no health checks
8. 🟠 **No performance benchmarks** - Unknown: How long does 200 trials take? What's the memory footprint?

### Top 3 Priorities

1. **Prove determinism works** - Add end-to-end reproducibility tests (Gate 1-4) with real data, prove byte-identical results
2. **Harden error handling** - Replace bare exceptions, add input validation, fail fast with actionable errors
3. **Validate data layer contracts** - Prove schema consistency across all storage layers, add coverage checks, prevent drift

---

## 2) Goals & Scope

### Stated Goal

> "A deterministic research instrument for evaluating alert-driven crypto trading strategies using historical OHLCV and alert data. The platform lives or dies by its **contracts, not code**."

**Core Concept**: Rank alert callers and determine optimal trade management strategy configurations through backtests and optimization runs. Output strategy configuration files that can be used by a live trading system in a different environment.

**Assessment**: ✅ Goal is clear and well-articulated.

### Non-Goals / Boundaries

✅ **Correctly scoped**:

- **No live trading** - No wallet code, no signing, no transaction sending, no execution ports
- **No data ingestion** - Assumes data exists in ClickHouse/DuckDB
- **No real-time monitoring** - Batch backtesting only
- **Backtesting-only research lab**

⚠️ **Boundary violations found**:

- Optimization workflow stores trials to DuckDB (new persistence concern not in original PRD)
- TUI dashboard implies long-running processes (beyond "batch backtesting")
- Observability metrics collection suggests production deployment concerns

**Recommendation**: Either expand scope to include "optimization persistence" and "long-running monitoring" OR simplify to pure batch backtesting.

### Success Metrics

From PRD, the platform must pass **4 Gate Criteria**:

1. **Gate 1**: Byte-identical reproducibility (same RunSpec → same outputs)
2. **Gate 2**: Materialized input reuse (simulate without DB access)
3. **Gate 3**: Spec-based diffing (explain differences from spec changes)
4. **Gate 4**: Historical reproduction (reproduce 30-day-old runs)

**Assessment**:

- ✅ Gate criteria are excellent success metrics
- 🔴 **No evidence gates are passing** - Tests exist (`tests/gates/`) but appear minimal
- 🔴 **No CI/CD validation** - Gates not enforced automatically

---

## 3) System Map

### Data Flow

```
┌─────────────────────────────────────────────────────────────────┐
│ USER (CLI/TUI)                                                  │
│   quantbot run/optimize/path-only/compare-runs                  │
└────────────────┬────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────┐
│ RUNSPEC VALIDATION (Pydantic schemas)                           │
│   - Validate params, plugin refs, time ranges                   │
│   - Generate run_id, spec_hash                                  │
└────────────────┬────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────┐
│ ADAPTERS (Read-Only)                                            │
│   ClickHouseReader ──► OHLCV candles                            │
│   DuckDBReader     ──► Alerts (optional)                        │
└────────────────┬────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────┐
│ MATERIALIZER                                                    │
│   - Write alerts.parquet, ohlcv.parquet (immutable)            │
│   - Calculate SHA256 fingerprints                               │
│   - Generate artifacts.json manifest                            │
└────────────────┬────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────┐
│ FEATURE BUILDER (FeaturePlugins)                                │
│   - Execute feature_pipeline from RunSpec                       │
│   - Time Fence API prevents future access                       │
│   - Write derived/features.parquet, paths.parquet               │
└────────────────┬────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────┐
│ SIGNAL GENERATOR (SignalPlugins)                                │
│   - Execute signal_pipeline from RunSpec                        │
│   - Generate discrete signals (ENTER, EXIT, SET_STOP, etc.)    │
│   - Write derived/signals.parquet                               │
└────────────────┬────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────┐
│ SIMULATOR (Candle Replay Loop)                                  │
│   - Chronological iteration through candles                     │
│   - Execute ExecutionPolicyPlugins (priority-ordered)           │
│   - Apply FillModelPlugin for execution prices                  │
│   - Update PositionState                                        │
│   - Write results/events.parquet (TRUTH SOURCE)                 │
└────────────────┬────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────┐
│ METRICS/REPORTS                                                 │
│   - Derive results/trades.parquet from events.parquet          │
│   - Execute MetricPlugins                                       │
│   - Write results/metrics.parquet                               │
│   - Generate summary.json, update artifacts.json                │
└────────────────┬────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────┐
│ RUN FOLDER (Self-Contained Truth Capsule)                      │
│   runs/<run_id>/                                                │
│     run_spec.json, spec_hash.txt                                │
│     inputs/  → alerts.parquet, ohlcv.parquet                    │
│     derived/ → features, paths, signals                         │
│     results/ → events, trades, metrics                          │
│     summary.json, artifacts.json                                │
└─────────────────────────────────────────────────────────────────┘
```

**CRITICAL: Parallel Data Flow for Optimization** (not in original PRD):

```
OPTIMIZATION WORKFLOW:
  DiscoveryPhase → ClusteringPhase → ChampionSelection 
    → StressValidation → FinalSelection
    ↓
  Stores to: DuckDB (optimization.duckdb)
    - optimizer.trials
    - optimizer.runs
    - optimizer.islands
    - optimizer.champions
    - optimizer.stress_lane_results
    - optimizer.phases
```

⚠️ **Risk**: Optimization DB is a **separate source of truth** from run folders, creating potential inconsistency.

### Core Modules

| Module | Lines | Status | Notes |
|--------|-------|--------|-------|
| `adapters/` | ~1,500 | ✅ Complete | ClickHouse + DuckDB readers |
| `materializer/` | ~1,200 | ✅ Complete | Parquet materialization |
| `features/` | ~2,000 | ✅ Complete | FeaturePlugins + Time Fence |
| `signals/` | ~800 | ✅ Complete | SignalPlugins |
| `simulator/` | ~8,000 | ✅ Complete | Replay loop, policies, fills, costs |
| `simulator/optimization/` | ~4,000 | ✅ Complete | 5-phase workflow |
| `metrics/` | ~1,500 | ✅ Complete | Trade derivation, metrics |
| `reports/` | ~500 | ✅ Complete | Summary, artifacts |
| `contracts/` | ~2,000 | ✅ Complete | Schemas, validation, reproduction |
| `dal/` | ~1,800 | ✅ Complete | Repositories, migrations, pooling |
| `cli/` | ~3,000 | ✅ Complete | CLI + TUI (Textual) |
| `observability/` | ~1,000 | ⚠️ Incomplete | Logging/metrics exist but not integrated |
| **Total** | **~27,300** | | Python-only |

### External Dependencies

**Data Sources**:

- ClickHouse (OHLCV candles) - external, assumed reliable
- DuckDB (alerts) - local file, optional

**Storage**:

- Parquet files (via pyarrow) - canonical artifact format
- DuckDB (optimization.duckdb) - trial persistence

**Key Libraries**:

- pandas, pyarrow - data manipulation
- pydantic - schema validation
- typer, rich, textual - CLI/TUI
- scikit-learn - clustering (K-means)
- clickhouse-connect, duckdb - adapters

⚠️ **Risk**: No version pinning for critical dependencies (pandas 2.0+ has breaking changes).

---

## 4) Architecture Findings

### 4.1 Strengths

#### 1. **Contract-First Design** ✅

The RunSpec + fingerprints + artifacts.json approach is **exactly right** for a research lab. This is the foundation of reproducibility.

**Evidence**:

- `run_spec.json` includes everything: params, plugins, seeds, time ranges
- SHA256 fingerprints for all Parquet files
- `spec_hash.txt` for RunSpec validation
- `artifacts.json` as complete manifest

**Assessment**: This is production-grade design. Keep it.

#### 2. **Layer Separation** ✅

Clear unidirectional dependency flow: CLI → Materializer → Features → Signals → Simulator → Metrics. No layer reaches "up" the stack.

**Evidence**:

- Adapters are read-only (SELECT queries only)
- Materializer writes immutable Parquet (no mutations)
- Simulator doesn't depend on CLI or metrics layer

**Assessment**: Excellent separation. No violations found.

#### 3. **Time Fence API** ✅

The `TimeFenceContext` that prevents plugins from accessing future data is **critical** for correctness.

**Evidence**:

```python
# features/time_fence.py
class TimeFenceContext:
    def get_current_row(self, idx: int) -> pd.Series: ...
    def get_rolling_window(self, idx: int, window: int) -> pd.DataFrame: ...
    # No method to access future rows
```

**Assessment**: This is the right pattern. Prevents lookahead bias at the API level.

#### 4. **Plugin System** ✅

Five plugin types with clear interfaces:

- `FeaturePlugin` - compute indicators
- `SignalPlugin` - generate trading signals
- `ExecutionPolicyPlugin` - position management
- `FillModelPlugin` - execution simulation
- `MetricPlugin` - custom metrics

**Assessment**: Well-designed extension points. Separation between signal generation and execution policy is correct.

#### 5. **Event Ledger as Truth Source** ✅

`results/events.parquet` is the immutable truth log. All trades/metrics can be recomputed from it.

**Assessment**: This is the correct design. Never delete events.parquet.

---

### 4.2 Weaknesses / Risks (Ranked)

#### **RISK 1: Determinism Not Proven** 🔴 CRITICAL

**Impact**: 10/10 (Core requirement)  
**Likelihood**: 8/10 (Very likely there are issues)  

**Evidence**:

- Gate 1-4 tests exist but are minimal
- No end-to-end test that runs same RunSpec twice and compares outputs
- Floating-point tolerance is mentioned but not enforced
- No CI/CD validation of gates

**Why This Matters**:

- Floating-point operations in pandas/numpy may not be deterministic
- Random number generation in plugins may not respect seed
- Parallel execution (if added) would break determinism
- External library updates (pandas 2.0 → 2.1) could change behavior

**Fix** (1 week):

1. Add comprehensive end-to-end reproducibility test
2. Run on CI for every PR
3. Document floating-point tolerance thresholds (currently "1e-9" mentioned in PRD but not enforced)
4. Test across Python versions (3.9, 3.10, 3.11, 3.12)

```python
# tests/gates/test_gate1_reproducibility.py
def test_complete_backtest_reproducibility():
    """Run same RunSpec twice, compare ALL outputs."""
    run1_folder = run_backtest(runspec, seed=42)
    run2_folder = run_backtest(runspec, seed=42)
    
    # Compare fingerprints
    assert run1_folder / "summary.json" == run2_folder / "summary.json"
    assert same_fingerprints(run1_folder, run2_folder)
```

---

#### **RISK 2: Data Layer Schema Drift** 🔴 CRITICAL

**Impact**: 9/10 (Breaks reproducibility)  
**Likelihood**: 7/10 (Already has 4 storage systems)  

**Problem**: You have **4 separate data stores** with no schema consistency validation:

1. **ClickHouse** - OHLCV candles (external, schema unknown)
2. **DuckDB alerts** - alerts.parquet (optional, schema in `contracts/schemas.py`)
3. **Materialized Parquet** - alerts.parquet, ohlcv.parquet (schemas in `materializer/schemas.py`)
4. **Optimization DuckDB** - trials, runs, results tables (schema in `dal/migrations/`)

**Evidence of Risk**:

```python
# materializer/schemas.py defines alert schema
ALERT_SCHEMA = pa.schema([...])

# But dal/migrations/ defines DIFFERENT schema:
CREATE TABLE IF NOT EXISTS optimizer.trials (
    trial_id TEXT,
    run_id TEXT,
    ...
)

# And adapters/clickhouse_reader.py has THIRD schema:
SELECT timestamp, mint, open, high, low, close, volume, interval FROM ...
```

**Why This Matters**:

- If ClickHouse schema changes (e.g., adds `quote_volume` column), materialization breaks
- If optimization.duckdb schema evolves, old runs can't be reproduced
- No single source of truth for "what is a Candle?"

**Fix** (2 weeks):

1. **Create canonical schema definitions** in `contracts/schemas.py` for EVERYTHING
2. **Validate adapters against canonical schemas**
3. **Add schema migration tests**
4. **Document schema versioning strategy**

---

#### **RISK 3: Optimizer Can Cheat** 🟠 HIGH

**Impact**: 8/10 (Invalidates optimization results)  
**Likelihood**: 6/10 (Interface allows it)  

**Problem**: The `backtest_fn` interface in optimization workflow is:

```python
backtest_fn(params: Dict, alerts_df: pd.DataFrame, stress_config: Optional[Dict]) -> Dict
```

**Issues**:

1. **No time-range enforcement** - backtest_fn receives FULL alerts_df, including "future" data for validation fold
2. **No validation that backtest respects walk-forward splits** - optimizer assumes backtest_fn is honest
3. **Stress config is untyped** - no schema, can pass anything

**How Cheating Happens**:

```python
# Malicious backtest_fn could:
def cheat_backtest(params, alerts_df, stress_config):
    # Look at ALL data (including test fold)
    future_max_price = alerts_df['price'].max()
    
    # Optimize for known future
    if params['stop_loss'] < future_max_price * 0.95:
        return {'total_return': 100.0}  # Fake great result
    return {'total_return': -10.0}
```

**Fix** (1 week):

1. **Type the backtest function** using Protocol
2. **Enforce time-range splits in orchestrator**
3. **Validate backtest_fn doesn't access future data**

---

#### **RISK 4: Error Handling is Weak** 🟠 HIGH

**Impact**: 7/10 (Silent failures, difficult debugging)  
**Likelihood**: 10/10 (Already present in code)  

**Evidence**: **149 instances** of bare `except Exception:` across the codebase.

**Problems**:

1. Catches `KeyboardInterrupt`, `SystemExit` (user can't cancel)
2. Swallows `MemoryError`, `RecursionError` (hides bugs)
3. No structured error tracking (errors are lost)
4. Makes debugging impossible (no stack traces)

**Fix** (1 week):

```python
# Define expected exceptions
class TrialExecutionError(Exception):
    """Raised when trial execution fails."""
    pass

# Be specific
for trial_idx in range(self.n_trials):
    try:
        result = self._run_trial(params, alerts_df)
    except (ValueError, RuntimeError, ConnectionError) as e:
        logger.error(f"Trial {trial_idx} failed: {e}", exc_info=True)
        error_tracker.add_error(ErrorContext(
            component="discovery",
            operation="run_trial",
            error=e,
            context={"trial_idx": trial_idx, "params": params}
        ))
        continue  # Only if failures are expected
    except Exception as e:
        # Unexpected error - FAIL FAST
        logger.critical(f"Unexpected error in trial {trial_idx}", exc_info=True)
        raise  # Don't continue
```

---

#### **RISK 5: No Coverage Validation** 🟠 HIGH

**Impact**: 7/10 (Garbage in, garbage out)  
**Likelihood**: 8/10 (No evidence of checks)  

**Problem**: System assumes OHLCV data exists for all alerts, but there's no enforcement.

**Example scenario**:

```
Alert 1: SOL, 2024-01-15 10:00:00
Alert 2: WIF, 2024-01-15 10:05:00

ClickHouse has:
  SOL: Full data ✅
  WIF: Missing 10:00-10:30 ❌ (outage)

Backtest for WIF alert:
  - No candles available
  - Simulation silently does nothing
  - Result: 0 trades (looks like bad strategy)
```

**Fix** (1 week):

1. **Enforce coverage thresholds** (min 95%)
2. **Add to RunSpec**
3. **Fail materialization if coverage too low**

---

#### **RISK 6: Connection/Resource Leaks** 🟠 MEDIUM-HIGH

**Impact**: 6/10 (Performance degradation, crashes)  
**Likelihood**: 7/10 (No evidence of cleanup)  

**Evidence**:

```python
# dal/trials_repository.py
class TrialsRepository:
    def __init__(self, timeout: float = 30.0):
        self._client: Optional[DuckDBWriter] = None
        # No context manager support
```

**Problem**: Long-running optimization (200 trials × 10 min = 33 hours) could:

- Exhaust connection pool
- Leak file handles
- Run out of memory from unclosed cursors

**Fix** (3 days):

1. **Make repositories context managers**
2. **Add connection health checks**
3. **Add connection leak tests**

---

#### **RISK 7: Fill Model Realism** 🟡 MEDIUM

**Impact**: 6/10 (Overly optimistic results)  
**Likelihood**: 5/10 (Configurable, but defaults matter)  

**Problem**: Default fill model is `ClosePriceFill` with **zero slippage, zero fees**. This is unrealistic.

**Reality**:

- Crypto exchanges charge 0.05-0.10% fees
- Market orders have slippage (especially on low-liquidity tokens)
- Large orders get partial fills
- Front-running exists (especially for alert-driven strategies)

**Fix** (1 week):

1. **Change default to realistic model**
2. **Document fill model assumptions in artifacts.json**
3. **Add sensitivity analysis**

---

#### **RISK 8: Magic Numbers Everywhere** 🟡 MEDIUM

**Impact**: 5/10 (Unclear intent, hard to tune)  
**Likelihood**: 10/10 (Present throughout)  

**Examples**:

```python
# simulator/optimization/robust_scoring.py
penalty = (dd_value / 1.0) ** 2  # Why 1.0? Why squared?
pessimistic_r = median_test_r * 0.8  # Why 80%?

# simulator/optimization/gates.py
lambda t: t.p75_dd_pre2x <= 0.60  # Why 60% drawdown threshold?

# features/plugins/sma.py
window = 20  # Why 20 periods?
```

**Fix** (3 days):

1. **Extract to config**
2. **Document rationale**

---

## 5) Contracts & Invariants

### Current Contract System: ✅ Excellent Foundation

**Canonical Schemas** (in `contracts/schemas.py`):

- `Alert`: Pydantic model
- `Candle`: Pydantic model  
- `RunSpec`: Pydantic model (pipeline graph)
- `TrialResult`: Pydantic model
- `OptimizationRun`: Pydantic model

**Assessment**: Pydantic schemas are correct choice. Keep them.

**Missing Contracts** 🔴:

1. **No explicit Parquet schema validation** - Schemas are defined but not enforced on write/read
2. **No schema migration strategy** - What happens when you add a field to `Alert`?
3. **No cross-layer schema consistency** - ClickHouse schema ≠ Parquet schema ≠ Pydantic schema

### Determinism Rules

**Required** (from PRD):

1. Same RunSpec → same outputs (byte-identical within tolerance)
2. Seed-controlled randomness only
3. No I/O in plugins (pure functions)
4. No global state mutation

**Missing Enforcement** 🔴:

```python
# Need runtime validation:
def validate_plugin_determinism(plugin: FeaturePlugin):
    """Ensure plugin is deterministic."""
    # Run plugin twice with same inputs
    result1 = plugin.compute(df, params)
    result2 = plugin.compute(df, params)
    
    if not np.allclose(result1, result2, atol=1e-9):
        raise NonDeterministicPluginError(f"{plugin} is not deterministic")
```

### Idempotency Rules

**Required**:

- Running same RunSpec twice should not create duplicate run folders
- Re-materialization with same params should reuse existing Parquet
- Re-running simulation with same inputs should produce same outputs

**Current Behavior** ❓:

- Unknown if system detects duplicate runs
- Unknown if materialization is idempotent
- Unknown if simulation is idempotent

**Fix**: Add idempotency tests.

### Versioning Strategy

**RunSpec versioning**: ✅ `spec_hash.txt` exists  
**Schema versioning**: ⚠️ Mentioned but not implemented  
**Engine versioning**: ✅ `engine_version` in RunMeta

**Missing** 🔴:

- No semantic versioning for schemas
- No backward compatibility tests
- No migration tooling

---

## 6) Data Layer Review

### Source of Truth

**Declared**: "events.parquet is the immutable truth source"

**Reality**: You have **3 sources of truth**:

1. `results/events.parquet` - Simulation events
2. `artifacts.json` - Run manifest
3. `optimization.duckdb` - Trial ledger

**Problem**: If events.parquet says "10 trades" but artifacts.json says "12 trades", which is correct?

**Recommendation**:

- events.parquet is truth for simulation
- optimization.duckdb is truth for optimization
- artifacts.json is INDEX, not truth (can be regenerated)

### Storage Tiers

**Current**:

```
Raw → ClickHouse (OHLCV), DuckDB (alerts)
Canonical → inputs/alerts.parquet, inputs/ohlcv.parquet
Derived → derived/features.parquet, derived/paths.parquet, derived/signals.parquet
Results → results/events.parquet, results/trades.parquet, results/metrics.parquet
```

**Assessment**: ✅ This is correct tiering.

**Missing** 🔴:

- No tier for "rejected data" (alerts with insufficient coverage)
- No tier for "intermediate checkpoints" (for long optimizations)

### Schema Migration Approach

**Current**: `dal/migrations/` exists with 1 migration

**Assessment**: ⚠️ Incomplete

- Only covers optimization DB schema
- No migrations for Parquet schemas
- No rollback strategy
- No migration testing

**Fix** (1 week): Add Parquet schema migrations, migration registry, validation on read.

### Coverage + Integrity Checks

**Current**:

- `check_data_coverage()` exists in ClickHouseReader
- `DataQualityReport` exists in materializer

**Missing** 🔴:

- Coverage checks not enforced (no threshold)
- No gap detection (missing candles within range)
- No outlier detection (prices jumping 1000x)
- No completeness checks (all required columns present)

---

## 7) Simulation / Logic Review

### Policy Definition Strategy

**Current**: ExecutionPolicyPlugin system with priority-based execution

**Assessment**: ✅ Good separation between signals and execution

**Example**:

```python
execution_policy: [
    {"plugin": "TrailingStop", "params": {"trail_pct": 0.05}, "priority": 1},
    {"plugin": "LadderExits", "params": {"levels": [0.5, 1.0, 2.0]}, "priority": 2},
]
```

**Strength**: Declarative, composable, testable

**Weakness** 🟡:

- Priority ordering is manual (user must ensure correct order)
- No validation that priorities don't conflict
- No documentation of "what priority should I use?"

### Path Metric Definitions

**Current**: `derived/paths.parquet` with drawdown paths, volatility paths

**Assessment**: ⚠️ Incomplete

- Path metrics exist but not well-defined
- No documentation of "what is a path metric?"
- No canonical list of available path metrics

**Recommendation**: Document path metrics in PRD or separate doc.

### Execution Realism Assumptions

**CRITICAL GAP** 🔴:

The simulation makes strong assumptions but they're **not documented**:

1. **Market orders fill at close price** - Assumes you can trade at close (not realistic for low-liquidity tokens)
2. **No partial fills** - Assumes you can always fill full size (not realistic for large orders)
3. **No front-running** - Assumes no one else sees your alert (not realistic for public alert channels)
4. **Infinite liquidity** - No volume checks before order execution
5. **Zero latency** - Alert arrives, you execute instantly (not realistic)

**Where Documented**: Nowhere ❌

**Fix** (3 days):

```python
# Add to RunSpec:
{
  "execution_assumptions": {
    "fill_latency_ms": 0,
    "market_impact": "none",
    "front_running_probability": 0.0,
    "partial_fills_enabled": false,
    "liquidity_checks": false
  }
}
```

### Edge Cases

**Tested** ✅:

- Empty alert DataFrame
- Missing token in OHLCV

**Not Tested** 🔴:

- Alert timestamp falls between candles (how to handle?)
- Multiple alerts for same token at same timestamp (which one to use?)
- Candle has `close > high` (data error, should reject?)
- Alert arrives after market close (can't execute, should skip?)
- Token gets delisted during backtest period (how to exit position?)

**Fix**: Add edge case tests.

---

## 8) Optimization Review

### Objective Function

**Current**: Robust score = `Median TestR - DD Penalty - Stress Penalty - Overfitting Penalty`

**Assessment**: ✅ This is good. Promotes conservative, robust strategies.

**Strengths**:

- Penalizes drawdowns (good for risk management)
- Uses median TestR (more robust than mean)
- Includes overfitting penalty (prevents "lucky" parameters)

**Weakness** 🟡:

- Overfitting penalty is simplistic: `abs(ln(TestR / TrainR))`
- Doesn't account for variance (two strategies with same median TestR but very different variance)

**Recommendation**:

- Add Sharpe ratio or Sortino ratio to objective
- Consider worst-case return (5th percentile) instead of median

### Constraints

**Hard Gates** (must pass):

- `p75_dd_pre2x <= 60%` - 75th percentile drawdown before 2x
- `median_test_r > 0` - Median test return must be positive
- `0.5 <= TestR/TrainR <= 2.0` - Overfitting check

**Preferred Gates** (nice to have):

- `median_dd_pre2x <= 35%`
- `hit2x_pct >= 35%`

**Assessment**: ✅ Reasonable gates. Could add more.

**Missing** 🟡:

- No gate for "minimum number of trades" (10 trades with 100% win rate is not robust)
- No gate for "maximum volatility" (volatile strategies are risky)
- No gate for "maximum consecutive losses" (drawdown psychology)

### Overfitting Protections

**Current**:

1. Walk-forward validation (5 folds)
2. Train/test splits
3. Overfitting penalty in scoring
4. Stress lane validation

**Assessment**: ✅ Excellent protections. This is better than most research labs.

**Weakness** 🟡:

- Walk-forward validation uses fixed fold size (could use expanding window)
- No "hold-out set" (all data is used in either train or test)
- No validation on "future unseen data"

**Recommendation**:

- Reserve 20% of data as hold-out set (never used in optimization)
- Run final champion on hold-out set as final validation

### Validation Protocol

**Current**:

1. Discovery: Random search with walk-forward validation (200 trials)
2. Clustering: K-means to form parameter islands (3 clusters)
3. Champion Selection: Best from each island
4. Stress Validation: Test across 6 stress lanes
5. Final Selection: Maximin winner (best worst-case)

**Assessment**: ✅ This is **production-grade** optimization workflow. Impressive.

**Weakness** 🟡:

- No validation that walk-forward folds are non-overlapping
- No validation that stress lanes are truly different
- No comparison to "baseline strategy" (buy and hold)

**Recommendation**:

- Add baseline comparison (is optimized strategy better than simple buy-and-hold?)
- Add "null hypothesis test" (is optimized strategy better than random trading?)

---

## 9) Testing & Observability

### Contract Tests

**Current**: `tests/contracts/` exists with 5 test files

**Assessment**: ⚠️ Incomplete

- Tests exist for schemas, validation, reproduction
- No tests for contract violations (what happens if fingerprint doesn't match?)
- No tests for schema evolution

**Recommendation**: Add negative tests (test that violations are caught).

### Regression Tests

**Current**: `tests/regression/` exists but is empty

**Assessment**: 🔴 **CRITICAL GAP**

**Missing**:

- No test that runs same RunSpec on different days and compares outputs
- No test that runs old RunSpec (from 30 days ago) and validates it still works
- No test that changes one parameter and validates outputs change as expected

### Performance Benchmarks

**Current**: `tests/performance/` exists but is empty

**Assessment**: 🔴 **CRITICAL GAP**

**Missing**:

- No benchmark for materialization time
- No benchmark for simulation time
- No benchmark for optimization time (200 trials)
- No memory profiling

**Unknown**:

- How long does 200-trial optimization take? (Estimate: 5-10 hours, but NOT MEASURED)
- What's the memory footprint? (Unknown)
- Can it handle 10,000 alerts? (Unknown)

### Run Manifest + Provenance

**Current**: `artifacts.json` includes:

- Schemas, fingerprints, row counts, timestamps
- RunSpec reference

**Assessment**: ✅ Good foundation

**Missing** 🟡:

- Git commit hash (what version of code was used?)
- Python version (reproducibility across Python versions?)
- Dependency versions (pandas 2.0.0 vs 2.1.0 could change results)
- System info (OS, CPU, RAM)

---

## 10) Roadmap (Phased)

### Phase A — Critical Fixes (Week 1-2)

**Goal**: Make system production-ready

**Tasks**:

1. ✅ Add end-to-end reproducibility tests (Gate 1-4)
2. ✅ Replace bare exception handling (149 instances)
3. ✅ Add connection leak prevention
4. ✅ Document execution realism assumptions

**Acceptance Criteria**:

- Gates 1-4 validated on CI
- No bare `except Exception:` in critical paths
- Connection leak tests pass

**Estimate**: 2 weeks

---

### Phase B — Data Layer Hardening (Week 3-4)

**Goal**: Prevent schema drift and coverage issues

**Tasks**:

1. ✅ Unify schemas across ClickHouse/DuckDB/Parquet/optimization DB
2. ✅ Add schema validation on all reads/writes
3. ✅ Implement schema migration system
4. ✅ Enforce coverage thresholds (min 95% coverage)
5. ✅ Add data quality checks (gaps, outliers, completeness)

**Acceptance Criteria**:

- Single source of truth for schemas
- Coverage failures caught early
- Schema migration tests pass

**Estimate**: 2 weeks

---

### Phase C — Optimization Hardening (Week 5-6)

**Goal**: Prevent optimizer cheating, add baseline comparisons

**Tasks**:

1. ✅ Type backtest_fn interface with Protocol
2. ✅ Enforce time-range splits in walk-forward validation
3. ✅ Add baseline strategy comparison (buy-and-hold)
4. ✅ Add hold-out set validation
5. ✅ Add "minimum trades" gate

**Acceptance Criteria**:

- Backtest function can't access future data
- Optimized strategy beats baseline
- Hold-out set validation passes

**Estimate**: 2 weeks

---

### Phase D — Performance & Monitoring (Week 7-8)

**Goal**: Understand performance characteristics, add observability

**Tasks**:

1. ✅ Add performance benchmarks (materialization, simulation, optimization)
2. ✅ Profile hot paths, optimize bottlenecks
3. ✅ Integrate observability (metrics, logging) into optimization workflow
4. ✅ Add resume/checkpoint support for long optimizations
5. ✅ Add progress bars for all long-running operations

**Acceptance Criteria**:

- 200 trials complete in < 10 hours
- Memory usage < 4GB for standard dataset
- Can resume failed optimization runs
- Observability metrics collected for all phases

**Estimate**: 2 weeks

---

### Phase E — Documentation & Polish (Week 9-10)

**Goal**: Production-ready documentation

**Tasks**:

1. ✅ Document all execution realism assumptions
2. ✅ Add "Quickstart in 5 minutes" guide
3. ✅ Document schema migration process
4. ✅ Add "How to add a custom plugin" guide
5. ✅ Add "Troubleshooting" guide
6. ✅ Add performance tuning guide

**Acceptance Criteria**:

- New user can run first backtest in < 10 min
- New developer can add custom plugin in < 1 hour
- All assumptions documented in artifacts.json

**Estimate**: 2 weeks

---

### Total Timeline: **10 weeks (2.5 months) to production-ready**

---

## 11) Appendix

### Assumptions

1. **ClickHouse is reliable** - Assumes OHLCV data in ClickHouse is correct, complete, and doesn't change
2. **Alerts are trustworthy** - Assumes alert timestamps are accurate (no backdating)
3. **Single-threaded execution** - Assumes no parallelization (for determinism)
4. **Python 3.9+ compatibility** - Assumes code works on Python 3.9, 3.10, 3.11, 3.12
5. **Small datasets** - Assumes backtests fit in memory (< 10M candles, < 100K alerts)
6. **Local execution** - Assumes running on single machine (not distributed)

**Recommendation**: Validate these assumptions, document them in README.

---

### Open Questions

1. **What happens when ClickHouse schema changes?**
   - Answer: Unknown. Need schema evolution strategy.

2. **Can optimization resume after crash?**
   - Answer: Partially. Trials stored in DB but workflow doesn't check for existing runs.

3. **How to handle token delistings mid-backtest?**
   - Answer: Unknown. Need policy for forced exits.

4. **Is system GDPR-compliant?**
   - Answer: Not applicable (no personal data). But if user IDs added, need compliance.

5. **Can system handle 24/7 live backtesting?**
   - Answer: Unknown. No long-running stability tests.

6. **What's the maximum dataset size?**
   - Answer: Unknown. No scalability tests.

7. **How to validate custom plugins are deterministic?**
   - Answer: Manual review. Need automated validation.

8. **What's the disaster recovery plan?**
   - Answer: Run folders are self-contained, so can be backed up. But no documented DR process.

---

### Suggested References / Comparable Systems

1. **Zipline** (Quantopian) - Open-source backtesting library
   - Similar: Pipeline system, deterministic execution
   - Different: More mature, integrated with data sources
   - Learn from: Their approach to slippage and transaction costs

2. **Backtrader** - Python backtesting framework
   - Similar: Event-driven architecture, plugin system
   - Different: More focused on retail traders
   - Learn from: Their approach to broker simulation

3. **QuantConnect LEAN** - Open-source algorithmic trading engine
   - Similar: Contract-based design, reproducibility
   - Different: Cloud-native, multi-asset
   - Learn from: Their approach to versioning and reproducibility

4. **Catalyst** (Enigma) - Crypto backtesting/live trading
   - Similar: Crypto-focused, OHLCV data
   - Different: Integrated with exchanges
   - Learn from: Their approach to crypto-specific challenges (delisting, liquidity)

5. **Research Platforms** - Jupyter-based research environments
   - Similar: Research-first approach, reproducibility focus
   - Different: Interactive vs batch
   - Learn from: How they enforce reproducibility in notebooks

---

## Final Recommendations Summary

### Do Immediately (This Week)

1. 🔴 **Add end-to-end Gate 1-4 tests** - Prove determinism works
2. 🔴 **Replace bare exception handling** - 149 instances
3. 🔴 **Document execution assumptions** - Zero slippage, zero latency, etc.

### Do Within 2 Weeks

1. 🟠 **Unify schemas** - Single source of truth for all data structures
2. 🟠 **Enforce coverage checks** - Fail if < 95% coverage
3. 🟠 **Fix connection leaks** - Add context managers, health checks

### Do Within 1 Month

1. 🟡 **Type backtest_fn interface** - Prevent optimizer cheating
2. 🟡 **Add performance benchmarks** - Know your limits
3. 🟡 **Add resume/checkpoint** - Don't lose 10 hours of optimization

### Do Within 2 Months

1. 🟢 **Add hold-out set validation** - Prevent overfitting
2. 🟢 **Add baseline comparisons** - Is optimized strategy better than buy-and-hold?
3. 🟢 **Polish documentation** - Quickstart, troubleshooting, performance tuning
4. 🟢 **Add provenance tracking** - Git commit, Python version, dependencies

---

## Grade: **B+ (Good, but needs hardening)**

**Strengths**:

- Excellent architecture (contract-first, layer separation, plugin system)
- Comprehensive features (all 8 phases complete, 27,300 LOC)
- Good documentation (PRDs, roadmap, guides)

**Critical Gaps**:

- Determinism not proven (Gate 1-4 tests incomplete)
- Data layer schema drift risk (4 storage systems)
- Weak error handling (149 bare exceptions)
- Simulation realism assumptions undocumented

**Recommendation**: **Do not deploy to production for 2-3 months.** Focus on critical fixes first.

With the fixes outlined above, this will be a **production-grade research platform**. The foundation is solid. It needs hardening, not redesign.

---

**End of Review**

