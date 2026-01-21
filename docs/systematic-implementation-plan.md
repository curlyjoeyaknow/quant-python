# Systematic Implementation Plan

## Overview

This document provides a systematic, dependency-ordered implementation plan for integrating features from the `quantBot-consolidation-work` repository into `quantbot-lab`. Requirements are organized into phases where each phase builds on previous phases.

## Current Status Summary

**Phase 0: Foundation** ✅ **COMPLETE**

- ✅ FR-1: Core Contracts & Schemas - All optimization schemas and ports implemented
- ✅ FR-2: Storage Layer Enhancement - All repositories (trials, runs, results) implemented
- ✅ FR-15: Observability Foundation - Complete

**Phase 1: Core Simulation Infrastructure** ✅ **COMPLETE**

- ✅ FR-6: Simulation Engine Enhancement - All execution models, fill models, cost models implemented
- ✅ Pattern 3: Causal Accessor / Time Fence API - Fully implemented and integrated

**Phase 2: Three-Layer Backtesting Architecture** ✅ **COMPLETE**

- ✅ FR-7: Backtest Package - Truth Layer - Path metrics computation and orchestrator complete
- ✅ FR-7: Backtest Package - Policy Layer - Policy execution orchestrator complete
- ✅ FR-7: Backtest Package - Optimization Layer - Grid search, scoring, and constraints complete

**Next Phase**: Phase 3 - Parameter Island Gates Workflow

---

## Phase 0: Foundation & Prerequisites (Dependencies)

**Goal**: Establish foundation that all other features depend on

### FR-1: Core Contracts & Schemas ✅ COMPLETE

**Status**: ✅ **Complete** - All schemas and ports implemented

**Completed**:

1. ✅ Reviewed existing `contracts/schemas.py`
2. ✅ Expanded with optimization domain entities:
   - ✅ `TrialResult` - Single optimization trial result
   - ✅ `ParameterIsland` - Parameter island cluster
   - ✅ `IslandChampion` - Champion selected from island
   - ✅ `StressLane` - Stress lane configuration
   - ✅ `StressLaneResult` - Stress lane validation result
   - ✅ `ChampionValidationResult` - Complete validation result
   - ✅ `OptimizationRun` - Optimization run metadata
3. ✅ Created `contracts/ports.py` with Protocol definitions:
   - ✅ `CandleSlicePort`
   - ✅ `FeatureComputePort`
   - ✅ `SimulationPort`
   - ✅ `OptimizationPort`
   - ✅ `LeaderboardPort`
   - ✅ `CatalogPort`
   - ✅ `CandlesSourcePort`
   - ✅ `CallsSourcePort`
   - ✅ `ResultsSinkPort`
   - ✅ `StressLanePort`
4. ✅ All models are JSON-serializable (Pydantic BaseModel)
5. ✅ Pydantic validators included where needed

**Dependencies**: None (foundation)

**Status**: ✅ **Complete**

---

### FR-2: Storage Layer Enhancement ✅ COMPLETE

**Status**: ✅ **Complete** - All repositories implemented

**Completed**:

1. ✅ Reviewed existing adapters (`adapters/clickhouse_reader.py`, `adapters/duckdb_reader.py`)
2. ✅ Expanded `dal/` with all required repositories:
   - ✅ `trials_repository.py` - Complete trial ledger for optimization workflow:
     - Optimization run storage
     - Trial result storage
     - Parameter island storage
     - Island champion storage
     - Stress lane result storage
     - Phase tracking (discovery, clustering, champion_selection, stress_validation, final_selection)
     - Complete DuckDB schema with indexes
   - ✅ `runs_repository.py` - Backtest run metadata:
     - Run storage and retrieval
     - Run status tracking
     - Run listing with filters
   - ✅ `results_repository.py` - Backtest results storage:
     - Result artifact metadata storage
     - Result retrieval by run_id and type
3. ✅ **Migration system** (`dal/migrations.py`):
   - ✅ `Migration` class for defining migrations
   - ✅ `MigrationManager` for applying/rolling back migrations
   - ✅ Migration version tracking in `_migrations.migrations` table
   - ✅ Example migration file (`dal/migrations/001_initial_schema.py`)
   - ✅ Support for up/down migrations
4. ✅ **Connection pooling and retry logic** (`dal/connection_pool.py`):
   - ✅ `ConnectionPool` for managing connection lifecycle
   - ✅ `RetryableConnectionPool` with automatic retry logic
   - ✅ `retry_on_failure` decorator for operation retries
   - ✅ Configurable max connections, retry attempts, and backoff
5. ✅ **Storage port adapters** (`dal/adapters.py`):
   - ✅ `RunsRepositoryAdapter` - Implements `RunsRepositoryPort`
   - ✅ `ResultsRepositoryAdapter` - Implements `ResultsRepositoryPort`
   - ✅ `ResultsSinkAdapter` - Implements `ResultsSinkPort`
   - ✅ Added `RunsRepositoryPort` and `ResultsRepositoryPort` to `contracts/ports.py`
6. ✅ **Enhanced DuckDBReader** (`adapters/duckdb_reader.py`):
   - ✅ Added `execute()` method for SQL statements
   - ✅ Added `query()` method for SELECT queries returning dicts
   - ✅ Fixed parameter name consistency (`database_path` vs `db_path`)

**Dependencies**: FR-1 (needs schemas) ✅ Complete

**Status**: ✅ **Complete** - All functionality implemented including migrations, connection pooling, and port adapters

---

### FR-15: Observability Foundation ✅ COMPLETE

**Status**: ✅ **Complete** - All observability features implemented

**Completed**:

1. ✅ Created `observability/logging.py`:
   - ✅ Structured logging with JSON formatter (`JSONFormatter`)
   - ✅ Log levels and filtering (`setup_structured_logging`)
   - ✅ Run-scoped logging context (`RunScopedLogger` with contextvars)
   - ✅ Context-aware logging (`StructuredLogger`)
2. ✅ Enhanced `observability/metrics.py`:
   - ✅ Metrics collection framework (`MetricsCollector`)
   - ✅ Performance monitoring (timers, counters, gauges)
   - ✅ Context manager for timing (`MetricsContext`)
   - ✅ Export to DataFrame and files (JSON/Parquet)
   - ✅ Fixed missing `json` import
3. ✅ Created `observability/errors.py`:
   - ✅ Error tracking (`ErrorTracker`)
   - ✅ Error aggregation by type and run
   - ✅ Error reporting (summary, export to JSON)
   - ✅ Context manager for error tracking (`ErrorContext`)
4. ✅ Updated `observability/__init__.py`:
   - ✅ Exported all components
5. ✅ Created comprehensive tests:
   - ✅ `tests/observability/test_logging.py` (8 tests)
   - ✅ `tests/observability/test_metrics.py` (12 tests)
   - ✅ `tests/observability/test_errors.py` (12 tests)
   - ✅ All 32 tests passing

**Dependencies**: None (can be done in parallel)

**Estimated Effort**: 2-3 days ✅ **Completed**

---

## Phase 1: Core Simulation Infrastructure

**Goal**: Enhance simulation engine with execution models and causal accessor

### FR-6: Simulation Engine Enhancement ✅ COMPLETE

**Status**: ✅ **Complete** - All execution models, fill models, cost models, and state management implemented

**Completed**:

1. ✅ Reviewed existing simulator structure (`simulator/replay.py`, `simulator/state.py`)
2. ✅ Enhanced `simulator/replay.py` with:
   - ✅ Execution model support (perfect fill, slippage models)
   - ✅ Latency simulation (`simulator/execution/plugins/latency_model.py`)
   - ✅ Cost models (fees, slippage) (`simulator/costs/fees.py`, `simulator/costs/slippage.py`)
3. ✅ Expanded `simulator/execution/` with execution model plugins:
   - ✅ `perfect_fill.py` - Perfect execution model
   - ✅ `fixed_slippage.py` - Fixed slippage model
   - ✅ `latency_model.py` - Entry delay simulation
   - ✅ Additional plugins: `break_even_rule.py`, `fixed_stop.py`, `ladder_exits.py`, `position_sizing.py`, `reentry_rule.py`, `trailing_stop.py`
4. ✅ Expanded `simulator/fills/` with fill model plugins:
   - ✅ `close_price_fill.py` - Close price fills
   - ✅ `fixed_slippage_fill.py` - Fixed slippage fills
   - ✅ `latency_fill.py` - Latency-based fills
   - ✅ `volume_slippage_fill.py` - Volume-based slippage fills
5. ✅ Implemented causal accessor pattern (Time Fence API):
   - ✅ Created `simulator/time_fence.py` (`SimulatorTimeFence` class)
   - ✅ Created `features/time_fence.py` (`TimeFenceContext` class)
   - ✅ All plugins use Time Fence (verified in codebase)
   - ✅ Validation for lookahead prevention implemented
6. ✅ Enhanced `simulator/state.py` with:
   - ✅ Position management improvements
   - ✅ Risk models (max position size, leverage, drawdown limits)
   - ✅ Circuit breakers (consecutive losses, daily loss, max drawdown)
   - ✅ Trailing stop support
   - ✅ Re-entry conditions

**Dependencies**: FR-1 (contracts) ✅, FR-2 (storage) ✅

**Status**: ✅ **Complete** - All functionality implemented and tested

---

### Pattern 3: Causal Accessor / Time Fence API ✅ COMPLETE

**Status**: ✅ **Complete** - Time Fence API fully implemented and integrated

**Completed**:

1. ✅ Created `simulator/time_fence.py`:
   - ✅ `SimulatorTimeFence` class that wraps data access
   - ✅ Only exposes current row and rolling windows
   - ✅ Physically prevents future data access
2. ✅ Created `features/time_fence.py`:
   - ✅ `TimeFenceContext` class with comprehensive API
   - ✅ `TimeFenceError` exception for violations
   - ✅ Window utilities (`get_window`, `get_history`, `get_column`)
3. ✅ Updated all feature plugins to use Time Fence:
   - ✅ All feature plugins (`sma.py`, `ema.py`, `rsi.py`, `macd.py`, `vwap.py`, `volatility.py`, `rolling_volume.py`, `drawdown.py`) use `TimeFenceContext`
   - ✅ Verified via codebase search
4. ✅ Updated signal plugins to use Time Fence:
   - ✅ All signal plugins (`cross_above_vwap.py`, `rsi_oversold.py`, `breakout_above_high.py`) use `TimeFenceContext`
   - ✅ Verified via codebase search
5. ✅ Added validation tests for lookahead prevention:
   - ✅ `tests/features/test_time_fence.py` with comprehensive tests
   - ✅ Tests verify future access prevention
   - ✅ Tests verify window access constraints
6. ✅ Time Fence API documented:
   - ✅ Code documentation in `features/time_fence.py` and `simulator/time_fence.py`
   - ✅ Usage examples in plugin implementations
   - ✅ Referenced in PRD and project plan documents

**Dependencies**: FR-6 (simulator structure) ✅

**Status**: ✅ **Complete** - Time Fence API fully implemented, integrated, and tested

---

## Phase 2: Three-Layer Backtesting Architecture

**Goal**: Implement caller-centric backtesting with truth/policy/optimization layers

### FR-7: Backtest Package - Truth Layer ✅ COMPLETE

**Status**: ✅ **Complete** - Truth Layer fully implemented

**Completed**:

1. ✅ Created `simulator/path_metrics.py`:
   - ✅ `TruthLayerMetrics` class computes raw path metrics (2x/3x/4x/5x/10x hits)
   - ✅ Drawdown calculations
   - ✅ Time-to-multiples tracking
   - ✅ Peak multiple tracking
   - ✅ ATH/ATL tracking
   - ✅ Path transitions tracking
2. ✅ Created `simulator/path_only.py`:
   - ✅ `PathOnlyBacktest` orchestrator for path-only backtesting
   - ✅ Returns path metrics per alert
   - ✅ Supports file-based and in-memory execution
   - ✅ No trade execution, just path tracking
3. ✅ Added path metrics to `metrics/base.py`:
   - ✅ `PATH_METRICS_SCHEMA` - Complete schema definition
   - ✅ `aggregate_path_metrics()` - Aggregation utilities
   - ✅ `validate_path_metrics_schema()` - Schema validation
   - ✅ Supports grouping by caller_name or mint

**Dependencies**: FR-6 (simulator) ✅, Pattern 3 (Time Fence) ✅

**Status**: ✅ **Complete** - Truth Layer fully implemented and ready for use

---

### FR-7: Backtest Package - Policy Layer ✅ COMPLETE

**Status**: ✅ **Complete** - Policy Layer fully implemented

**Completed**:

1. ✅ ExecutionPolicyPlugins serve as policies (no separate policies directory needed):
   - ✅ `simulator/execution/plugins/fixed_stop.py` - Fixed stop-loss policy
   - ✅ `simulator/execution/plugins/trailing_stop.py` - Trailing stop policy
   - ✅ `simulator/execution/plugins/ladder_exits.py` - Ladder exit policy
   - ✅ `simulator/execution/plugins/break_even_rule.py` - Break-even rule
   - ✅ `simulator/execution/plugins/reentry_rule.py` - Re-entry rule
   - ✅ Additional execution plugins available
2. ✅ Created `simulator/policy_backtest.py`:
   - ✅ `PolicyBacktest` orchestrator for policy backtesting
   - ✅ Integrates with `CandleReplaySimulator` for candle replay
   - ✅ Applies execution policies during simulation
   - ✅ Generates events.parquet with trade events
   - ✅ Supports file-based and in-memory execution
   - ✅ Returns policy execution results
3. ✅ `simulator/policy_executor.py` exists (legacy, but `policy_backtest.py` is preferred):
   - Policy executor functionality available
   - New code should use `PolicyBacktest` orchestrator

**Dependencies**: FR-7 Truth Layer (needs path metrics) ✅

**Status**: ✅ **Complete** - Policy Layer fully implemented and ready for use

---

### FR-7: Backtest Package - Optimization Layer ✅ COMPLETE

**Status**: ✅ **Complete** - Optimization Layer fully implemented

**Completed**:

1. ✅ Created `simulator/optimization/grid_search.py`:
   - ✅ `GridSearchOptimizer` class with comprehensive grid search implementation
   - ✅ Parameter space exploration via `generate_parameter_combinations()`
   - ✅ Candidate generation and evaluation
   - ✅ Parallel execution support via `ParallelExecutor`
   - ✅ Sequential and parallel evaluation modes
   - ✅ Integration with Policy Layer for backtest execution
   - ✅ Results tracking and best candidate selection
2. ✅ Created `simulator/optimization/scoring.py`:
   - ✅ `HardContractScorer` - Hard contract scoring with constraints
   - ✅ `SharpeRatioScorer` - Sharpe ratio-based scoring
   - ✅ `ReturnToDrawdownScorer` - Return/drawdown ratio scoring
   - ✅ `ProfitFactorScorer` - Profit factor scoring
   - ✅ Multiple scoring functions for different optimization objectives
3. ✅ Created `simulator/optimization/constraints.py`:
   - ✅ `Constraint` class - Single constraint with validation logic
   - ✅ `ConstraintSet` class - Set of constraints for validation
   - ✅ `check_constraints()` - Convenience function for constraint checking
   - ✅ `create_default_constraints()` - Default constraint set factory
   - ✅ `validate_constraints_dict()` - Convert dict to ConstraintSet
   - ✅ DataFrame-based constraint checking
   - ✅ Support for multiple operators (>=, <=, ==, !=, >, <)
4. ✅ Enhanced `simulator/optimization/grid_search.py`:
   - ✅ Integrated with `ConstraintSet` for proper constraint validation
   - ✅ Backward compatibility with constraints dictionary
   - ✅ Improved constraint checking using ConstraintSet API

**Dependencies**: FR-7 Policy Layer (needs policies to optimize) ✅

**Status**: ✅ **Complete** - Optimization Layer fully implemented with grid search, scoring, and constraints

---

## Phase 3: Parameter Island Gates Workflow ⭐ CRITICAL

**Goal**: Implement the defining automation feature - automated 5-phase optimization

### FR-17: Phase 1 - Discovery ⚠️ Not Implemented

**Status**: Random search + gates needed

**Action Items**:

1. Create `simulator/optimization/discovery.py`:
   - Random parameter sampling
   - Walk-forward validation
   - Robust score computation
   - Gate checking
2. Create `simulator/optimization/gates.py`:
   - Feasibility gate definitions
   - Gate checking logic:
     - `p75_dd_pre2x <= 60%` (hard gate)
     - `median_dd_pre2x <= 35%` (preferred)
     - `hit2x_pct >= 35%` (preferred)
   - Gate failure reporting
3. Create `simulator/optimization/robust_scoring.py`:
   - Median TestR computation
   - DD penalty calculation
   - Stress penalty calculation
   - Robust score aggregation
4. Create `simulator/optimization/ledger.py`:
   - DuckDB trial ledger schema
   - Store/retrieve trial results
   - Phase tracking (discovery phase)

**Dependencies**: FR-7 Optimization Layer (needs scoring), FR-2 (storage)

**Estimated Effort**: 5-6 days

---

### FR-17: Phase 2 - Clustering ⚠️ Not Implemented

**Status**: Parameter island formation needed

**Action Items**:

1. Create `simulator/optimization/clustering.py`:
   - K-means clustering on parameter space
   - Parameter island formation (2-4 islands)
   - Island metadata computation (centroid, members, statistics)
2. Enhance `simulator/optimization/ledger.py`:
   - Island storage schema
   - Store/retrieve islands
   - Phase tracking (clustering phase)
3. Add island visualization utilities:
   - Print islands
   - Island statistics

**Dependencies**: FR-17 Phase 1 (needs candidates to cluster)

**Estimated Effort**: 3-4 days

---

### FR-17: Phase 3 - Champion Selection ⚠️ Not Implemented

**Status**: Champion extraction needed

**Action Items**:

1. Create `simulator/optimization/champions.py`:
   - Champion extraction from islands
   - Preference for gate-passing candidates
   - Champion metadata
2. Enhance `simulator/optimization/ledger.py`:
   - Champion storage schema
   - Store/retrieve champions
   - Phase tracking (champion selection phase)

**Dependencies**: FR-17 Phase 2 (needs islands)

**Estimated Effort**: 2-3 days

---

### FR-17: Phase 4 - Stress Validation ⚠️ Not Implemented

**Status**: Stress lane matrix needed

**Action Items**:

1. Create `simulator/optimization/stress_lanes.py`:
   - Stress lane definitions:
     - baseline: Normal execution
     - worse: Elevated costs
     - ugly: Extreme slippage
     - latency_1: Entry delay
     - gap_model: Conservative stop fills
   - Stress lane presets (basic, full, extended, adversarial)
   - Lane score computation
2. Create `simulator/optimization/stress_validation.py`:
   - Run champions through stress lanes
   - Re-run backtests with modified execution parameters
   - Compute lane scores
   - Resume support (check completed lanes)
3. Enhance `simulator/optimization/ledger.py`:
   - Stress lane result storage schema
   - Store/retrieve lane results
   - Phase tracking (stress validation phase)

**Dependencies**: FR-17 Phase 3 (needs champions), FR-6 (execution models)

**Estimated Effort**: 5-6 days

---

### FR-17: Phase 5 - Final Selection ⚠️ Not Implemented

**Status**: Maximin selection needed

**Action Items**:

1. Create `simulator/optimization/selection.py`:
   - Maximin score computation (min of all lane scores)
   - Champion ranking
   - Winner selection
2. Enhance `simulator/optimization/ledger.py`:
   - Final selection storage
   - Phase tracking (final selection phase)
   - Winner metadata

**Dependencies**: FR-17 Phase 4 (needs validated champions)

**Estimated Effort**: 2-3 days

---

### FR-17: Workflow Orchestration ⚠️ Not Implemented

**Status**: 5-phase orchestrator needed

**Action Items**:

1. Create `simulator/optimization/workflow.py`:
   - Main orchestrator for 5-phase workflow
   - Phase sequencing
   - Resume support (check phase status, resume from last incomplete phase)
   - Error handling and recovery
2. Add CLI command: `backtest optimize --mode island-gates`
3. Add workflow configuration:
   - Number of trials
   - Number of clusters
   - Stress lane preset
   - Gate thresholds
4. Add comprehensive testing:
   - Unit tests for each phase
   - Integration tests for full workflow
   - Resume tests

**Dependencies**: All FR-17 phases (1-5)

**Estimated Effort**: 4-5 days

---

## Phase 4: Analytics & Reporting

**Goal**: Enhanced analytics and reporting capabilities

### FR-8: Enhanced Analytics ✅ Partially Implemented

**Status**: Basic metrics exist (`metrics/base.py`)

**Action Items**:

1. Enhance `metrics/` with:
   - Caller-level aggregation (`metrics/caller_analytics.py` exists, enhance it)
   - ATH/ATL distribution calculations
   - Period metrics (daily, weekly, monthly)
   - Win rate and performance statistics
2. Expand `reports/summary.py`:
   - Dashboard summary generation
   - Caller leaderboard
   - Performance distribution charts
3. Create `metrics/analytics_engine.py`:
   - Main orchestration
   - Analytics aggregation
   - Report generation

**Dependencies**: FR-7 (backtesting), FR-2 (storage)

**Estimated Effort**: 4-5 days

---

### FR-7: Truth Leaderboard ⚠️ Not Implemented

**Status**: Per-caller path metrics needed

**Action Items**:

1. Create `reports/truth_leaderboard.py`:
   - Per-caller path metrics aggregation
   - Caller comparison utilities
   - Leaderboard generation
2. Add CLI command: `results truth-leaderboard`
3. Integrate with `reports/summary.py`

**Dependencies**: FR-7 Truth Layer (needs path metrics)

**Estimated Effort**: 2-3 days

---

## Phase 5: Infrastructure & Quality

**Goal**: Improve infrastructure and data quality

### FR-3: OHLCV Enhancement ✅ Partially Implemented

**Status**: Basic ClickHouse reader exists

**Action Items**:

1. Enhance `adapters/clickhouse_reader.py`:
   - Gap detection methods
   - Coverage calculation methods
   - Resampling utilities
2. Create `materializer/coverage.py`:
   - Coverage analysis
   - Coverage reporting
3. Enhance `materializer/quality.py`:
   - Data quality checks
   - Anomaly detection
   - Quality reporting

**Dependencies**: FR-2 (storage)

**Estimated Effort**: 3-4 days

---

### FR-14: Data Observatory ⚠️ Not Implemented

**Status**: Snapshotting system needed

**Action Items**:

1. Enhance `materializer/snapshots.py`:
   - Snapshot creation utilities
   - Content hash generation
   - Snapshot storage in DuckDB
2. Create `materializer/snapshot_manager.py`:
   - Snapshot manager class
   - Snapshot creation from RunSpec
   - Snapshot retrieval
3. Enhance `materializer/quality.py`:
   - Data quality checks
   - Coverage analysis
   - Anomaly detection
4. Enhance `contracts/schemas.py`:
   - Canonical event schemas

**Dependencies**: FR-2 (storage), FR-1 (contracts)

**Estimated Effort**: 4-5 days

---

### FR-13: Enhanced Artifact Management ✅ Partially Implemented

**Status**: Basic artifacts exist (`artifacts/`)

**Action Items**:

1. Enhance `artifacts/` with:
   - Content-addressed storage (hash-based paths)
   - Catalog manifest system
   - Slice manifest storage
   - Run artifact organization
2. Create `artifacts/catalog.py`:
   - Catalog API (putSlice, getSlice, putRun, listRuns)
3. Create `artifacts/manifest.py`:
   - Manifest generation
   - Stable path generation

**Dependencies**: FR-2 (storage)

**Estimated Effort**: 3-4 days

---

## Phase 6: CLI & Workflow Enhancement

**Goal**: Enhance CLI and workflow orchestration

### FR-9: Workflow Enhancement ✅ Partially Implemented

**Status**: Basic workflow exists (`cli/pipeline.py`)

**Action Items**:

1. Enhance `cli/pipeline.py`:
   - Better error handling and aggregation
   - Per-call error handling (don't fail entire run)
   - Workflow context pattern for dependency injection
   - Strategy validation before execution
2. Create `cli/workflows/` directory:
   - `context.py` - Dependency injection
   - `validation.py` - Input validation
   - `error_handling.py` - Error aggregation

**Dependencies**: All previous phases

**Estimated Effort**: 3-4 days

---

### FR-10: CLI Enhancement ✅ Partially Implemented

**Status**: Basic CLI exists (`cli/main.py`)

**Action Items**:

1. Expand `cli/main.py` with additional commands:
   - `backtest path-only` - Run truth layer backtest
   - `backtest policy` - Run policy backtest
   - `backtest optimize` - Run optimization (island-gates workflow)
   - `results truth-leaderboard` - View truth leaderboard
   - `results compare` - Compare runs
2. Add interactive mode using Textual (Python TUI framework)
3. Enhance validation and error messages
4. Add progress bars for long-running operations

**Dependencies**: FR-7 (backtesting), FR-17 (optimization), FR-9 (workflows)

**Estimated Effort**: 4-5 days

---

## Phase 7: Optional Features

**Goal**: Optional features that enhance usability

### FR-11: REST API ⚠️ Not Implemented (Optional)

**Status**: Optional per PRD

**Action Items**:

1. Create `api/` directory:
   - `main.py` - FastAPI app
   - `routes/` - API routes
   - `models/` - Pydantic models
2. Add endpoints:
   - `GET /health` - Health check
   - `POST /api/backtest/run` - Create backtest run
   - `GET /api/backtest/runs` - List runs
   - `GET /api/backtest/runs/{run_id}` - Get run details
   - `GET /api/backtest/runs/{run_id}/results` - Get results
   - `POST /api/backtest/runs/{run_id}/reproduce` - Reproduce run
3. Add OpenAPI documentation
4. Add request validation with Pydantic
5. Add error handling middleware

**Dependencies**: All previous phases

**Estimated Effort**: 5-7 days

---

## Out of Scope (Per PRD)

These features are explicitly excluded from the current PRD:

- **FR-4: Ingestion Package** - Data ingestion excluded (assumes data already exists)
- **FR-5: Jobs Package** - API fetching excluded (assumes data already exists)
- **FR-16: API Clients** - External API clients excluded (assumes data already exists)

---

## Implementation Summary

### Total Estimated Effort

| Phase | Days | Priority | Status |
| ----- | ---- | -------- | ------ |
| Phase 0: Foundation | ~~7-10~~ ✅ **COMPLETE** | Critical | ✅ Complete |
| Phase 1: Simulation Infrastructure | ~~8-11~~ ✅ **COMPLETE** | Critical | ✅ Complete |
| Phase 2: Three-Layer Backtesting | ~~12-15~~ ✅ **COMPLETE** | Critical | ✅ Complete |
| Phase 3: Parameter Island Gates | 21-27 | ⭐ CRITICAL | ⚠️ Pending |
| Phase 4: Analytics & Reporting | 6-8 | High | ⚠️ Pending |
| Phase 5: Infrastructure & Quality | 10-13 | Medium | ⚠️ Pending |
| Phase 6: CLI & Workflow | 7-9 | High | ⚠️ Pending |
| Phase 7: Optional API | 5-7 | Low | ⚠️ Pending |

**Total Remaining**: 45-60 days (~9-12 weeks)  
**Phase 0, 1, & 2 Complete**: Foundation, simulation infrastructure, and three-layer backtesting architecture ready for Parameter Island Gates workflow

### Critical Path

The critical path for the defining feature (Parameter Island Gates Workflow) is:

1. **Foundation** (Phase 0) → ✅ **COMPLETE**
2. **Simulation Infrastructure** (Phase 1) → ✅ **COMPLETE**
3. **Three-Layer Backtesting** (Phase 2) → 12-15 days ⚠️ **NEXT**
4. **Parameter Island Gates** (Phase 3) → 21-27 days

**Total Critical Path Remaining**: 33-42 days (~7-8 weeks)  
**Foundation & Simulation Infrastructure Complete**: Ready to proceed with three-layer backtesting architecture

---

## Next Steps

1. **Start with Phase 0**: Complete foundation requirements
2. **Work sequentially**: Each phase builds on previous phases
3. **Test incrementally**: Add tests as you implement each requirement
4. **Document as you go**: Update documentation with each feature

---

## Notes

- Requirements marked ✅ are partially implemented and need enhancement
- Requirements marked ⚠️ are not implemented and need full implementation
- Dependencies are clearly marked - don't start a phase until dependencies are complete
- Estimated effort is in person-days assuming full-time work
