# QuantBot Backtesting Lab - Project Plan

**Version**: 1.0  
**Status**: Planning  
**Last Updated**: 2024

## Overview

This document provides a structured project plan with decomposed tasks and TODO items for tracking implementation progress. Each phase from the roadmap is broken down into actionable tasks that can be assigned and tracked by agents.

**Reference**: See `roadmap.md` for detailed phase descriptions and `prd-backtesting-platform.md` for requirements.

---

## Plan Structure

- **Phases**: High-level implementation phases (0-9)
- **Tasks**: Specific deliverables within each phase (T{phase}.{number})
- **TODOs**: Actionable items within each task
- **Dependencies**: Clear dependency chain between tasks

---

## Phase 0: Foundation & Setup

**Status**: ⬜ Not Started  
**Duration**: 1-2 weeks  
**Dependencies**: None

### T0.1: Initialize Python Project Structure

**Status**: ⬜ Not Started  
**Dependencies**: None

**TODOs**:

- [ ] Create root project directory structure
- [ ] Create `pyproject.toml` with project metadata
- [ ] Set up package structure: `adapters/`, `materializer/`, `features/`, `signals/`, `simulator/`, `metrics/`, `reports/`, `cli/`, `contracts/`, `artifacts/`
- [ ] Create `__init__.py` files for all packages
- [ ] Set up development dependencies in `pyproject.toml` (pytest, black, mypy, ruff)
- [ ] Create `.gitignore` for Python project
- [ ] Create `README.md` with project overview
- [ ] Verify project can be installed with `pip install -e .`

**Reference**: PRD Architecture Principles, Roadmap Phase 0

---

### T0.2: Install and Configure Core Dependencies

**Status**: ⬜ Not Started  
**Dependencies**: T0.1

**TODOs**:

- [ ] Add `pandas` dependency (data manipulation)
- [ ] Add `pyarrow` dependency (Parquet I/O)
- [ ] Add `clickhouse-connect` dependency (ClickHouse client)
- [ ] Add `duckdb` dependency (DuckDB bindings)
- [ ] Add `typer` dependency (CLI framework)
- [ ] Add `rich` dependency (CLI formatting)
- [ ] Add `pydantic` dependency (schema validation)
- [ ] Add `pytest` for testing
- [ ] Add `black` for code formatting
- [ ] Add `mypy` for type checking
- [ ] Add `ruff` for linting
- [ ] Create `requirements.txt` or lock dependencies
- [ ] Verify all dependencies install correctly

**Reference**: PRD Technical Considerations, Roadmap Phase 0

---

### T0.3: Define Core Domain Types

**Status**: ⬜ Not Started  
**Dependencies**: T0.2

**TODOs**:

- [ ] Create `contracts/schemas.py` module
- [ ] Define `Alert` Pydantic model (caller, mint, timestamp, side, payload)
- [ ] Define `Candle` Pydantic model (timestamp, open, high, low, close, volume, interval)
- [ ] Define `RunSpec` base structure (run_meta, universe, time_range, data)
- [ ] Define `Event` base type and subclasses:
  - [ ] `FillEvent` (fill price, quantity, timestamp)
  - [ ] `StopChangeEvent` (stop price, timestamp)
  - [ ] `PositionUpdateEvent` (position state, timestamp)
  - [ ] `SignalFireEvent` (signal type, timestamp)
- [ ] Define `CoverageReport` type for data quality
- [ ] Add Pydantic validation to all types
- [ ] Create unit tests for all type definitions
- [ ] Document type definitions

**Reference**: PRD Glossary, Roadmap Phase 0

---

### T0.4: Create Contract Schema Definitions

**Status**: ⬜ Not Started  
**Dependencies**: T0.3

**TODOs**:

- [ ] Define Parquet schema for `alerts.parquet`:
  - [ ] Schema fields (caller, mint, timestamp, side, payload)
  - [ ] Data types and nullability
  - [ ] Schema version (v1.0)
- [ ] Define Parquet schema for `ohlcv.parquet`:
  - [ ] Schema fields (timestamp, open, high, low, close, volume, interval, mint)
  - [ ] Data types and nullability
  - [ ] Schema version (v1.0)
- [ ] Implement schema versioning strategy
- [ ] Create schema validation functions
- [ ] Create schema migration utilities (for future versions)
- [ ] Add schema tests
- [ ] Document schema definitions

**Reference**: FR-4 (Schema and Fingerprint Management), Roadmap Phase 0

---

### T0.5: Set Up Logging and Configuration System

**Status**: ⬜ Not Started  
**Dependencies**: T0.2

**TODOs**:

- [ ] Create `config/` module for configuration
- [ ] Define configuration schema with Pydantic
- [ ] Implement environment-based configuration (dev/prod)
- [ ] Set up structured logging with Python logging module
- [ ] Configure log levels (DEBUG, INFO, WARNING, ERROR)
- [ ] Create log formatters (structured JSON for production)
- [ ] Add configuration file support (YAML/TOML)
- [ ] Create configuration validation
- [ ] Add configuration tests
- [ ] Document configuration system

**Reference**: PRD Deployment Considerations, Roadmap Phase 0

---

## Phase 1: Adapters Layer

**Status**: ⬜ Not Started  
**Duration**: 1-2 weeks  
**Dependencies**: Phase 0

### T1.1: Implement ClickHouseReader

**Status**: ⬜ Not Started  
**Dependencies**: T0.2, T0.3

**TODOs**:

- [ ] Create `adapters/clickhouse_reader.py` module
- [ ] Implement `ClickHouseReader` class
- [ ] Implement `get_candles(token, from_time, to_time, interval)` method:
  - [ ] Build SELECT query with parameters
  - [ ] Execute query with connection pooling
  - [ ] Convert results to pandas DataFrame
  - [ ] Validate data format
  - [ ] Handle errors with retries
- [ ] Implement `get_candle_range(tokens, from_time, to_time, interval)` method:
  - [ ] Query multiple tokens in parallel
  - [ ] Return Dict[str, DataFrame]
  - [ ] Handle partial failures
- [ ] Implement `check_data_coverage(tokens, from_time, to_time)` method:
  - [ ] Check for gaps in data
  - [ ] Calculate coverage percentage
  - [ ] Return CoverageReport
- [ ] Add connection pooling
- [ ] Add query optimization
- [ ] Add error handling and retries
- [ ] Add unit tests
- [ ] Add integration tests with test ClickHouse instance
- [ ] Document ClickHouseReader API

**Reference**: FR-1 (ClickHouseReader), Roadmap Phase 1

---

### T1.2: Implement DuckDBReader

**Status**: ⬜ Not Started  
**Dependencies**: T0.2, T0.3

**TODOs**:

- [ ] Create `adapters/duckdb_reader.py` module
- [ ] Implement `DuckDBReader` class
- [ ] Implement `get_alerts(filters)` method:
  - [ ] Build SELECT query with filters (date range, caller, token)
  - [ ] Execute query on DuckDB file
  - [ ] Convert results to pandas DataFrame
  - [ ] Validate Alert schema
  - [ ] Handle missing data gracefully
- [ ] Implement `query_alerts(query)` method:
  - [ ] Execute custom SQL query
  - [ ] Validate query is SELECT only (read-only enforcement)
  - [ ] Return DataFrame
- [ ] Add read-only access enforcement
- [ ] Add local file-based query optimization
- [ ] Add error handling
- [ ] Add unit tests
- [ ] Add integration tests with test DuckDB file
- [ ] Document DuckDBReader API

**Reference**: FR-2 (DuckDBReader), Roadmap Phase 1

---

### T1.3: Create Adapter Interface/Base Classes

**Status**: ⬜ Not Started  
**Dependencies**: T1.1, T1.2

**TODOs**:

- [ ] Create `adapters/base.py` module
- [ ] Define abstract base class `Reader`:
  - [ ] Abstract methods for common interface
  - [ ] Common error handling patterns
  - [ ] Connection management utilities
- [ ] Implement common utilities:
  - [ ] Connection pooling base class
  - [ ] Query retry logic
  - [ ] Error handling decorators
- [ ] Make ClickHouseReader and DuckDBReader inherit from base
- [ ] Add adapter registry (for future extensibility)
- [ ] Add adapter tests
- [ ] Document adapter interface

**Reference**: Roadmap Phase 1

---

### T1.4: Add Adapter Tests

**Status**: ⬜ Not Started  
**Dependencies**: T1.1, T1.2, T1.3

**TODOs**:

- [ ] Create `tests/adapters/` directory
- [ ] Create mock database connections for unit tests
- [ ] Write unit tests for ClickHouseReader:
  - [ ] Test `get_candles` method
  - [ ] Test `get_candle_range` method
  - [ ] Test `check_data_coverage` method
  - [ ] Test error handling
  - [ ] Test connection pooling
- [ ] Write unit tests for DuckDBReader:
  - [ ] Test `get_alerts` method
  - [ ] Test `query_alerts` method
  - [ ] Test read-only enforcement
  - [ ] Test error handling
- [ ] Write integration tests:
  - [ ] Test with test ClickHouse instance
  - [ ] Test with test DuckDB file
- [ ] Achieve >80% test coverage
- [ ] Document test setup

**Reference**: PRD Testing Requirements, Roadmap Phase 1

---

## Phase 2: Materializer Layer

**Status**: ⬜ Not Started  
**Duration**: 2-3 weeks  
**Dependencies**: Phase 0, Phase 1

### T2.1: Implement Data Materialization Process

**Status**: ⬜ Not Started  
**Dependencies**: T1.1, T1.2, T0.3, T0.4

**TODOs**:

- [ ] Create `materializer/materializer.py` module
- [ ] Implement `Materializer` class
- [ ] Implement materialization workflow:
  - [ ] Load alerts from DuckDBReader (filtered by RunSpec)
  - [ ] Extract token addresses from alerts
  - [ ] Load OHLCV from ClickHouseReader for tokens/time range
  - [ ] Validate data quality (coverage, gaps)
  - [ ] Write alerts to `alerts.parquet` with schema validation
  - [ ] Write OHLCV to `ohlcv.parquet` with schema validation
- [ ] Add data quality validation:
  - [ ] Date range validation
  - [ ] Data coverage checks
  - [ ] Gap detection
  - [ ] Duplicate detection
- [ ] Add logging for materialization progress
- [ ] Add error handling and recovery
- [ ] Add unit tests
- [ ] Add integration tests
- [ ] Document materialization process

**Reference**: FR-3 (Data Materialization), Roadmap Phase 2

---

### T2.2: Implement Fingerprint Generation

**Status**: ⬜ Not Started  
**Dependencies**: T2.1

**TODOs**:

- [ ] Create `materializer/fingerprints.py` module
- [ ] Implement SHA256 hash calculation for Parquet files:
  - [ ] Read Parquet file
  - [ ] Calculate SHA256 hash
  - [ ] Return hex digest
- [ ] Implement fingerprint storage in artifacts.json
- [ ] Implement fingerprint validation:
  - [ ] Compare fingerprints on re-materialization
  - [ ] Detect fingerprint mismatches
  - [ ] Report mismatches with clear errors
- [ ] Add fingerprint tests
- [ ] Document fingerprint system

**Reference**: FR-4 (Schema and Fingerprint Management), Roadmap Phase 2

---

### T2.3: Implement Schema Management

**Status**: ⬜ Not Started  
**Dependencies**: T0.4, T2.1

**TODOs**:

- [ ] Create `materializer/schemas.py` module
- [ ] Implement explicit schema definitions:
  - [ ] alerts.parquet schema
  - [ ] ohlcv.parquet schema
- [ ] Implement schema versioning:
  - [ ] Schema version tracking
  - [ ] Version comparison utilities
  - [ ] Backward compatibility checks
- [ ] Implement schema validation on write:
  - [ ] Validate DataFrame matches schema
  - [ ] Validate data types
  - [ ] Validate nullability
- [ ] Implement schema migration utilities (for future)
- [ ] Add schema tests
- [ ] Document schema management

**Reference**: FR-4 (Schema and Fingerprint Management), Roadmap Phase 2

---

### T2.4: Create artifacts.json Generator

**Status**: ⬜ Not Started  
**Dependencies**: T2.1, T2.2, T2.3

**TODOs**:

- [ ] Create `materializer/artifacts.py` module
- [ ] Implement artifacts.json structure:
  - [ ] Artifact metadata (name, path, type)
  - [ ] Schema information (schema_version)
  - [ ] Data statistics (row_count, min_ts, max_ts)
  - [ ] Fingerprints (SHA256)
  - [ ] Run metadata (spec_hash, engine_version)
- [ ] Implement artifacts.json generation:
  - [ ] Collect artifact metadata
  - [ ] Generate JSON structure
  - [ ] Write to artifacts.json file
- [ ] Implement artifacts.json updates:
  - [ ] Add new artifacts
  - [ ] Update existing artifacts
  - [ ] Maintain manifest integrity
- [ ] Add artifacts.json validation
- [ ] Add artifacts.json tests
- [ ] Document artifacts.json format

**Reference**: FR-13 (Report Generation), Roadmap Phase 2

---

### T2.5: Implement Data Quality Validation

**Status**: ⬜ Not Started  
**Dependencies**: T2.1

**TODOs**:

- [ ] Create `materializer/quality.py` module
- [ ] Implement date range validation:
  - [ ] Validate start_ts < end_ts
  - [ ] Validate timestamps are UTC
  - [ ] Validate date range is reasonable
- [ ] Implement data coverage checks:
  - [ ] Check for gaps in time series
  - [ ] Calculate coverage percentage
  - [ ] Detect duplicates per (mint, interval, ts)
  - [ ] Validate monotonic time per series
- [ ] Implement data quality metrics logging:
  - [ ] Log coverage percentage
  - [ ] Log gap locations
  - [ ] Log outlier detection
- [ ] Implement coverage threshold enforcement:
  - [ ] Configurable threshold (default >95%)
  - [ ] Fail or warn based on threshold
- [ ] Add data quality tests
- [ ] Document data quality validation

**Reference**: FR-3 (Data Materialization), Roadmap Phase 2

---

### T2.6: Add Materialization Tests

**Status**: ⬜ Not Started  
**Dependencies**: T2.1, T2.2, T2.3, T2.4, T2.5

**TODOs**:

- [ ] Create `tests/materializer/` directory
- [ ] Write unit tests for materialization process
- [ ] Write unit tests for fingerprint generation
- [ ] Write unit tests for schema validation
- [ ] Write unit tests for data quality validation
- [ ] Write integration tests:
  - [ ] Test full materialization workflow
  - [ ] Test with test data
  - [ ] Test error scenarios
- [ ] Achieve >80% test coverage
- [ ] Document test setup

**Reference**: PRD Testing Requirements, Roadmap Phase 2

---

## Phase 3: Feature/Path Builder Layer

**Status**: ⬜ Not Started  
**Duration**: 2-3 weeks  
**Dependencies**: Phase 0, Phase 2

### T3.1: Define FeaturePlugin Interface

**Status**: ⬜ Not Started  
**Dependencies**: T0.3, T2.1

**TODOs**:

- [ ] Create `features/base.py` module
- [ ] Define abstract base class `FeaturePlugin`:
  - [ ] Abstract method `compute(context)` → DataFrame with new columns
  - [ ] Plugin metadata (name, version, description)
  - [ ] Parameter validation
- [ ] Define plugin interface contract:
  - [ ] Input: Candles table (+ optional prior features)
  - [ ] Output: Candles table with new feature columns
  - [ ] Rules: pure functions, no I/O, no globals, no column mutations
- [ ] Implement plugin validation:
  - [ ] Check plugin implements interface
  - [ ] Validate plugin is pure (no I/O, no globals)
  - [ ] Validate plugin doesn't mutate existing columns
- [ ] Create plugin registry system
- [ ] Add plugin interface tests
- [ ] Document FeaturePlugin interface

**Reference**: FR-5 (Feature Engineering via FeaturePlugin System), Roadmap Phase 3

---

### T3.2: Implement Time Fence API

**Status**: ⬜ Not Started  
**Dependencies**: T3.1

**TODOs**:

- [ ] Create `features/time_fence.py` module
- [ ] Implement `TimeFenceContext` class:
  - [ ] Expose current row (candle at time t)
  - [ ] Expose rolling windows ending at current index
  - [ ] Expose precomputed feature columns up to current index
  - [ ] Prevent access to future rows
  - [ ] Prevent access to raw dataframes
- [ ] Implement time bounds checking:
  - [ ] Validate no future data access
  - [ ] Validate no lookahead violations
  - [ ] Raise errors on violations
- [ ] Implement rolling window utilities:
  - [ ] Window calculation utilities
  - [ ] Efficient window access
- [ ] Add Time Fence API tests:
  - [ ] Test context exposes correct data
  - [ ] Test future access prevention
  - [ ] Test rolling windows
- [ ] Document Time Fence API

**Reference**: FR-5 (Time Fence API), FR-17 (Time Fence API), Roadmap Phase 3

---

### T3.3: Implement Feature Pipeline Executor

**Status**: ⬜ Not Started  
**Dependencies**: T3.1, T3.2

**TODOs**:

- [ ] Create `features/executor.py` module
- [ ] Implement `FeaturePipelineExecutor` class
- [ ] Implement ordered execution:
  - [ ] Load plugins from RunSpec feature_pipeline
  - [ ] Execute plugins in order
  - [ ] Accumulate feature columns
- [ ] Implement immutability enforcement:
  - [ ] Check no column mutations
  - [ ] Validate new columns only
- [ ] Implement causal constraint validation:
  - [ ] Use Time Fence API
  - [ ] Validate no future data access
- [ ] Add feature computation logging
- [ ] Add error handling
- [ ] Add pipeline executor tests
- [ ] Document feature pipeline execution

**Reference**: FR-5 (Feature Engineering), Roadmap Phase 3

---

### T3.4: Create Example FeaturePlugins

**Status**: ⬜ Not Started  
**Dependencies**: T3.1, T3.2, T3.3

**TODOs**:

- [ ] Create `features/plugins/` directory
- [ ] Implement `SMA` plugin (Simple Moving Average):
  - [ ] Configurable window size
  - [ ] Use Time Fence API
  - [ ] Add tests
- [ ] Implement `EMA` plugin (Exponential Moving Average):
  - [ ] Configurable window and alpha
  - [ ] Use Time Fence API
  - [ ] Add tests
- [ ] Implement `RSI` plugin (Relative Strength Index):
  - [ ] Configurable window (default 14)
  - [ ] Use Time Fence API
  - [ ] Add tests
- [ ] Implement `MACD` plugin:
  - [ ] Configurable parameters
  - [ ] Use Time Fence API
  - [ ] Add tests
- [ ] Implement `VWAP` plugin:
  - [ ] Volume-weighted average price
  - [ ] Use Time Fence API
  - [ ] Add tests
- [ ] Implement rolling volume plugin
- [ ] Implement drawdown-from-peak plugin
- [ ] Implement volatility indicators
- [ ] Document example plugins

**Reference**: FR-5 (FeaturePlugin Examples), Roadmap Phase 3

---

### T3.5: Implement Path Metrics Computation

**Status**: ⬜ Not Started  
**Dependencies**: T3.3

**TODOs**:

- [ ] Create `features/paths.py` module
- [ ] Implement drawdown paths calculation:
  - [ ] Calculate peak-to-trough drawdowns
  - [ ] Track drawdown duration
  - [ ] Calculate recovery paths
- [ ] Implement volatility paths:
  - [ ] Rolling volatility calculations
  - [ ] Volatility regimes
- [ ] Implement price path metrics:
  - [ ] Price change paths
  - [ ] Return paths
- [ ] Write path metrics to `derived/paths.parquet`
- [ ] Add path metrics tests
- [ ] Document path metrics

**Reference**: FR-5 (Path metrics), Roadmap Phase 3

---

### T3.6: Add Feature Builder Tests

**Status**: ⬜ Not Started  
**Dependencies**: T3.1, T3.2, T3.3, T3.4, T3.5

**TODOs**:

- [ ] Create `tests/features/` directory
- [ ] Write unit tests for FeaturePlugin interface
- [ ] Write unit tests for Time Fence API:
  - [ ] Test future access prevention
  - [ ] Test rolling windows
  - [ ] Test context data exposure
- [ ] Write unit tests for feature pipeline executor
- [ ] Write unit tests for example plugins
- [ ] Write causal constraint validation tests
- [ ] Write integration tests:
  - [ ] Test full feature pipeline
  - [ ] Test with test data
- [ ] Achieve >80% test coverage
- [ ] Document test setup

**Reference**: PRD Testing Requirements, Roadmap Phase 3

---

## Phase 4: Signal Generation Layer

**Status**: ⬜ Not Started  
**Duration**: 1-2 weeks  
**Dependencies**: Phase 0, Phase 3

### T4.1: Define SignalPlugin Interface

**Status**: ⬜ Not Started  
**Dependencies**: T0.3, T3.1

**TODOs**:

- [ ] Create `signals/base.py` module
- [ ] Define abstract base class `SignalPlugin`:
  - [ ] Abstract method `generate(context)` → List[Signal]
  - [ ] Plugin metadata (name, version, description)
  - [ ] Parameter validation
- [ ] Define signal types enum:
  - [ ] ENTER, EXIT, SET_STOP, TRAIL_UPDATE, REENTER_ARM, etc.
- [ ] Define Signal data structure:
  - [ ] Signal type
  - [ ] Timestamp
  - [ ] Parameters (price, quantity, etc.)
- [ ] Define plugin interface contract:
  - [ ] Input: Candles+features at current timestamp
  - [ ] Output: Discrete signals/events
  - [ ] Rules: pure functions, derivable from current time, no future access
- [ ] Implement plugin validation
- [ ] Create plugin registry system
- [ ] Add plugin interface tests
- [ ] Document SignalPlugin interface

**Reference**: FR-6 (Signal Generation via SignalPlugin System), Roadmap Phase 4

---

### T4.2: Implement Signal Pipeline Executor

**Status**: ⬜ Not Started  
**Dependencies**: T4.1, T3.2

**TODOs**:

- [ ] Create `signals/executor.py` module
- [ ] Implement `SignalPipelineExecutor` class
- [ ] Implement ordered execution:
  - [ ] Load plugins from RunSpec signal_pipeline
  - [ ] Execute plugins in order at each timestamp
  - [ ] Collect signals from all plugins
- [ ] Integrate with Time Fence API:
  - [ ] Pass TimeFenceContext to plugins
  - [ ] Validate no future data access
- [ ] Implement signal event generation:
  - [ ] Convert plugin outputs to signal events
  - [ ] Add timestamps
  - [ ] Validate signal format
- [ ] Add error handling
- [ ] Add pipeline executor tests
- [ ] Document signal pipeline execution

**Reference**: FR-6 (Signal Generation), Roadmap Phase 4

---

### T4.3: Create Example SignalPlugins

**Status**: ⬜ Not Started  
**Dependencies**: T4.1, T4.2

**TODOs**:

- [ ] Create `signals/plugins/` directory
- [ ] Implement `CrossAboveVWAP` plugin:
  - [ ] Detect price crossing above VWAP
  - [ ] Generate ENTER signal
  - [ ] Add tests
- [ ] Implement `RSIOversold` plugin:
  - [ ] Detect RSI oversold condition
  - [ ] Generate REENTER_ARM signal
  - [ ] Add tests
- [ ] Implement `BreakoutAboveHigh` plugin:
  - [ ] Detect breakout above prior high
  - [ ] Generate ENTER signal
  - [ ] Add tests
- [ ] Document example plugins

**Reference**: FR-6 (SignalPlugin Examples), Roadmap Phase 4

---

### T4.4: Implement Signal Output to Parquet

**Status**: ⬜ Not Started  
**Dependencies**: T4.2

**TODOs**:

- [ ] Define signal Parquet schema:
  - [ ] Signal type, timestamp, parameters
  - [ ] Schema version
- [ ] Implement signal serialization:
  - [ ] Convert signal events to DataFrame
  - [ ] Validate schema
- [ ] Write signals to `derived/signals.parquet`:
  - [ ] Use schema validation
  - [ ] Add fingerprint
- [ ] Add signal output tests
- [ ] Document signal output format

**Reference**: FR-6 (Signal Outputs), Roadmap Phase 4

---

### T4.5: Add Signal Generation Tests

**Status**: ⬜ Not Started  
**Dependencies**: T4.1, T4.2, T4.3, T4.4

**TODOs**:

- [ ] Create `tests/signals/` directory
- [ ] Write unit tests for SignalPlugin interface
- [ ] Write unit tests for signal pipeline executor
- [ ] Write unit tests for example plugins
- [ ] Write causal constraint validation tests
- [ ] Write integration tests:
  - [ ] Test full signal pipeline
  - [ ] Test with test data
- [ ] Achieve >80% test coverage
- [ ] Document test setup

**Reference**: PRD Testing Requirements, Roadmap Phase 4

---

## Phase 5: Simulator Layer

**Status**: ⬜ Not Started  
**Duration**: 3-4 weeks  
**Dependencies**: Phase 0, Phase 3, Phase 4

### T5.1: Implement Deterministic Candle Replay Loop

**Status**: ⬜ Not Started  
**Dependencies**: T3.3, T4.2, T0.3

**TODOs**:

- [ ] Create `simulator/replay.py` module
- [ ] Implement `CandleReplayLoop` class
- [ ] Implement chronological iteration:
  - [ ] Load candles in chronological order
  - [ ] Iterate through each candle t
- [ ] Implement game engine style loop:
  - [ ] Gather candle row (O/H/L/C/V)
  - [ ] Fetch features at t (precomputed)
  - [ ] Run signal plugins at t → signals
  - [ ] Run execution policy → trade events
  - [ ] Update position state
  - [ ] Record events to events.parquet
- [ ] Ensure determinism:
  - [ ] Seed-controlled randomness only
  - [ ] Single-threaded execution
  - [ ] Explicit ordering
- [ ] Add guard rails for future data access
- [ ] Add replay loop tests
- [ ] Document replay loop

**Reference**: FR-7 (Deterministic Candle Replay Loop), Roadmap Phase 5

---

### T5.2: Implement Position State Machine

**Status**: ⬜ Not Started  
**Dependencies**: T0.3

**TODOs**:

- [ ] Create `simulator/state.py` module
- [ ] Define position states enum:
  - [ ] NO_POSITION, LONG, SHORT, etc.
- [ ] Implement `PositionState` class:
  - [ ] Current position state
  - [ ] Position size
  - [ ] Entry price
  - [ ] Active stops (stop loss, take profit)
  - [ ] Trailing stops
  - [ ] Re-entry arms
  - [ ] Capital allocation
- [ ] Implement state transitions:
  - [ ] Enter position
  - [ ] Exit position
  - [ ] Update stops
  - [ ] Update trailing stops
  - [ ] Arm re-entry
- [ ] Add state machine tests
- [ ] Document position state machine

**Reference**: FR-7 (State Management), Roadmap Phase 5

---

### T5.3: Define ExecutionPolicyPlugin Interface

**Status**: ⬜ Not Started  
**Dependencies**: T0.3, T5.2

**TODOs**:

- [ ] Create `simulator/execution/base.py` module
- [ ] Define abstract base class `ExecutionPolicyPlugin`:
  - [ ] Abstract method `execute(state, candle, signals)` → List[TradeEvent]
  - [ ] Plugin metadata (name, version, priority)
  - [ ] Parameter validation
- [ ] Define plugin interface contract:
  - [ ] Input: Current position state + candle + active signals
  - [ ] Output: Trade events (fills, stop changes, partial exits)
  - [ ] Rules: deterministic, pure functions, well-defined ordering
- [ ] Implement priority-based ordering:
  - [ ] Priority field in plugin config
  - [ ] Sort plugins by priority
- [ ] Implement plugin validation
- [ ] Create plugin registry system
- [ ] Add plugin interface tests
- [ ] Document ExecutionPolicyPlugin interface

**Reference**: FR-8 (Execution Policy via ExecutionPolicyPlugin System), Roadmap Phase 5

---

### T5.4: Implement Execution Policy Executor

**Status**: ⬜ Not Started  
**Dependencies**: T5.3, T5.2

**TODOs**:

- [ ] Create `simulator/execution/executor.py` module
- [ ] Implement `ExecutionPolicyExecutor` class
- [ ] Implement priority-based execution:
  - [ ] Load plugins from RunSpec execution_policy
  - [ ] Sort by priority
  - [ ] Execute in priority order
- [ ] Implement well-defined ordering:
  - [ ] Handle multiple signals
  - [ ] Apply plugins in sequence
  - [ ] Accumulate trade events
- [ ] Integrate with position state:
  - [ ] Pass current state to plugins
  - [ ] Update state after execution
- [ ] Add error handling
- [ ] Add executor tests
- [ ] Document execution policy execution

**Reference**: FR-8 (Execution Policy), Roadmap Phase 5

---

### T5.5: Create Example ExecutionPolicyPlugins

**Status**: ⬜ Not Started  
**Dependencies**: T5.3, T5.4

**TODOs**:

- [ ] Create `simulator/execution/plugins/` directory
- [ ] Implement `TrailingStop` plugin:
  - [ ] Update trailing stop based on price movement
  - [ ] Generate stop change events
  - [ ] Add tests
- [ ] Implement `LadderExits` plugin:
  - [ ] Partial exits at price levels
  - [ ] Generate fill events for partial exits
  - [ ] Add tests
- [ ] Implement `BreakEvenRule` plugin:
  - [ ] Move stop to break-even after profit threshold
  - [ ] Generate stop change events
  - [ ] Add tests
- [ ] Implement `ReEntryRule` plugin:
  - [ ] Execute re-entry when armed
  - [ ] Generate fill events
  - [ ] Add tests
- [ ] Implement `PositionSizing` plugin:
  - [ ] Calculate position size based on rules
  - [ ] Generate position size events
  - [ ] Add tests
- [ ] Document example plugins

**Reference**: FR-8 (ExecutionPolicyPlugin Examples), Roadmap Phase 5

---

### T5.6: Define FillModelPlugin Interface

**Status**: ⬜ Not Started  
**Dependencies**: T0.3

**TODOs**:

- [ ] Create `simulator/fills/base.py` module
- [ ] Define abstract base class `FillModelPlugin`:
  - [ ] Abstract method `fill(order_intent, candle)` → FillEvent
  - [ ] Plugin metadata (name, version)
  - [ ] Parameter validation
- [ ] Define plugin interface contract:
  - [ ] Input: Order intent + candle (OHLC)
  - [ ] Output: Fill price/qty (deterministic)
  - [ ] Rules: no randomness unless seeded, deterministic
- [ ] Implement plugin validation
- [ ] Create plugin registry system
- [ ] Add plugin interface tests
- [ ] Document FillModelPlugin interface

**Reference**: FR-9 (Fill Model via FillModelPlugin System), Roadmap Phase 5

---

### T5.7: Implement Default FillModelPlugin

**Status**: ⬜ Not Started  
**Dependencies**: T5.6

**TODOs**:

- [ ] Create `simulator/fills/plugins/` directory
- [ ] Implement `ClosePriceFill` plugin:
  - [ ] Market orders execute at candle close price
  - [ ] No slippage
  - [ ] No partial fills
  - [ ] Deterministic execution
- [ ] Add fill model tests
- [ ] Document default fill model

**Reference**: FR-9 (Default Model), Roadmap Phase 5

---

### T5.8: Implement Event Ledger (events.parquet)

**Status**: ⬜ Not Started  
**Dependencies**: T0.3, T5.1

**TODOs**:

- [ ] Create `simulator/events.py` module
- [ ] Define event Parquet schema:
  - [ ] Event type, timestamp, prices, quantities, event types
  - [ ] Complete audit trail fields
  - [ ] Schema version
- [ ] Implement event serialization:
  - [ ] Convert trade events to DataFrame
  - [ ] Validate schema
- [ ] Implement event recording:
  - [ ] Record fills, stop changes, position updates, signal fires
  - [ ] Add timestamps
  - [ ] Maintain chronological order
- [ ] Write events to `results/events.parquet`:
  - [ ] Use schema validation
  - [ ] Add fingerprint
  - [ ] Ensure immutability
- [ ] Add event ledger tests
- [ ] Document event ledger format

**Reference**: FR-10 (Event Ledger), Roadmap Phase 5

---

### T5.9: Add Simulator Tests

**Status**: ⬜ Not Started  
**Dependencies**: T5.1, T5.2, T5.3, T5.4, T5.5, T5.6, T5.7, T5.8

**TODOs**:

- [ ] Create `tests/simulator/` directory
- [ ] Write unit tests for replay loop
- [ ] Write unit tests for position state machine
- [ ] Write unit tests for ExecutionPolicyPlugin interface
- [ ] Write unit tests for FillModelPlugin interface
- [ ] Write unit tests for example plugins
- [ ] Write determinism tests:
  - [ ] Same inputs → same outputs
  - [ ] Seed-controlled randomness
- [ ] Write integration tests:
  - [ ] Test full simulation workflow
  - [ ] Test with test data
- [ ] Achieve >80% test coverage
- [ ] Document test setup

**Reference**: PRD Testing Requirements, Roadmap Phase 5

---

## Phase 6: Metrics & Reports Layer

**Status**: ⬜ Not Started  
**Duration**: 2-3 weeks  
**Dependencies**: Phase 0, Phase 5

### T6.1: Implement Trade Derivation from Events

**Status**: ⬜ Not Started  
**Dependencies**: T5.8, T0.3

**TODOs**:

- [ ] Create `metrics/trades.py` module
- [ ] Implement event parsing:
  - [ ] Load events.parquet
  - [ ] Parse event types
- [ ] Implement trade derivation:
  - [ ] Match entry/exit pairs
  - [ ] Calculate position tracking (size, entry price, exit price, timestamps)
  - [ ] Calculate trade-by-trade P&L
- [ ] Implement trade validation:
  - [ ] Verify trades can be recomputed from events
  - [ ] Validate trade integrity
- [ ] Write trades to `results/trades.parquet`:
  - [ ] Define trade schema
  - [ ] Use schema validation
  - [ ] Add fingerprint
- [ ] Add trade derivation tests
- [ ] Document trade derivation

**Reference**: FR-11 (Trade Derivation), Roadmap Phase 6

---

### T6.2: Define MetricPlugin Interface

**Status**: ⬜ Not Started  
**Dependencies**: T0.3, T6.1

**TODOs**:

- [ ] Create `metrics/base.py` module
- [ ] Define abstract base class `MetricPlugin`:
  - [ ] Abstract method `calculate(trades, events, prices)` → Metrics
  - [ ] Plugin metadata (name, version)
  - [ ] Parameter validation
- [ ] Define plugin interface contract:
  - [ ] Input: Trades/events + prices
  - [ ] Output: Metrics tables
- [ ] Implement plugin validation
- [ ] Create plugin registry system
- [ ] Add plugin interface tests
- [ ] Document MetricPlugin interface

**Reference**: FR-12 (Metrics Calculation via MetricPlugin System), Roadmap Phase 6

---

### T6.3: Implement Standard Metrics Calculation

**Status**: ⬜ Not Started  
**Dependencies**: T6.1, T6.2

**TODOs**:

- [ ] Create `metrics/standard.py` module
- [ ] Implement total return calculation (absolute and percentage)
- [ ] Implement trade statistics:
  - [ ] Number of trades (wins, losses)
  - [ ] Win rate
  - [ ] Average win/loss
- [ ] Implement risk metrics:
  - [ ] Maximum drawdown
  - [ ] Sharpe ratio
  - [ ] Sortino ratio
  - [ ] Profit factor
- [ ] Implement return metrics:
  - [ ] Time-weighted returns
  - [ ] Return distributions
- [ ] Implement path capture stats:
  - [ ] 2x → 3x transitions
  - [ ] Conditional transitions
- [ ] Add mathematical validation
- [ ] Add standard metrics tests
- [ ] Document standard metrics

**Reference**: FR-12 (Standard Metrics), Roadmap Phase 6

---

### T6.4: Implement Metrics Output

**Status**: ⬜ Not Started  
**Dependencies**: T6.3

**TODOs**:

- [ ] Define metrics Parquet schema:
  - [ ] Metric name, value, type
  - [ ] Schema version
- [ ] Implement metrics serialization:
  - [ ] Convert metrics to DataFrame
  - [ ] Validate schema
- [ ] Write metrics to `results/metrics.parquet`:
  - [ ] Use schema validation
  - [ ] Add fingerprint
- [ ] Add metrics output tests
- [ ] Document metrics output format

**Reference**: FR-12 (Metrics Outputs), Roadmap Phase 6

---

### T6.5: Generate summary.json

**Status**: ⬜ Not Started  
**Dependencies**: T6.3, T7.1

**TODOs**:

- [ ] Create `reports/summary.py` module
- [ ] Implement summary structure:
  - [ ] Key metrics extraction
  - [ ] RunSpec reference
  - [ ] Execution metadata (start time, end time, duration)
  - [ ] Human-readable format
- [ ] Implement summary generation:
  - [ ] Collect metrics from metrics.parquet
  - [ ] Add RunSpec ID reference
  - [ ] Add execution metadata
  - [ ] Format as JSON
- [ ] Write summary.json:
  - [ ] Validate JSON format
  - [ ] Add fingerprint
- [ ] Add summary generation tests
- [ ] Document summary.json format

**Reference**: FR-13 (Report Generation), Roadmap Phase 6

---

### T6.6: Update artifacts.json Manifest

**Status**: ⬜ Not Started  
**Dependencies**: T2.4, T6.1, T6.4, T6.5

**TODOs**:

- [ ] Extend artifacts.json with output artifacts:
  - [ ] events.parquet metadata
  - [ ] trades.parquet metadata
  - [ ] metrics.parquet metadata
  - [ ] summary.json metadata
- [ ] Add output fingerprints:
  - [ ] Calculate fingerprints for all outputs
  - [ ] Add to artifacts.json
- [ ] Add schema versions:
  - [ ] Include schema versions for all Parquet files
- [ ] Add row counts and timestamps:
  - [ ] min_ts, max_ts for time-series data
  - [ ] row_count for all artifacts
- [ ] Update artifacts.json generator
- [ ] Add artifacts.json update tests
- [ ] Document artifacts.json updates

**Reference**: FR-13 (artifacts.json), Roadmap Phase 6

---

### T6.7: Add Metrics and Reports Tests

**Status**: ⬜ Not Started  
**Dependencies**: T6.1, T6.2, T6.3, T6.4, T6.5, T6.6

**TODOs**:

- [ ] Create `tests/metrics/` directory
- [ ] Write unit tests for trade derivation
- [ ] Write unit tests for standard metrics calculation:
  - [ ] Test mathematical correctness
  - [ ] Test edge cases
- [ ] Write unit tests for MetricPlugin interface
- [ ] Write unit tests for report generation
- [ ] Write integration tests:
  - [ ] Test full metrics workflow
  - [ ] Test with test data
- [ ] Achieve >80% test coverage
- [ ] Document test setup

**Reference**: PRD Testing Requirements, Roadmap Phase 6

---

## Phase 7: RunSpec & Contracts

**Status**: ⬜ Not Started  
**Duration**: 2-3 weeks  
**Dependencies**: Phase 0, Phase 2, Phase 3, Phase 4, Phase 5, Phase 6

### T7.1: Define RunSpec Pydantic Schema

**Status**: ⬜ Not Started  
**Dependencies**: T0.3, T3.1, T4.1, T5.3, T5.6

**TODOs**:

- [ ] Create `contracts/run_spec.py` module
- [ ] Define `RunMeta` schema:
  - [ ] run_id (UUID)
  - [ ] created_at (timestamp)
  - [ ] engine_version (semver)
  - [ ] seed (int)
- [ ] Define `Universe` schema:
  - [ ] chains (List[str])
  - [ ] mints (List[str])
  - [ ] callers (List[str])
- [ ] Define `TimeRange` schema:
  - [ ] start_ts (timestamp)
  - [ ] end_ts (timestamp)
- [ ] Define `DataConfig` schema:
  - [ ] candle_interval (str)
  - [ ] lookback_windows (Dict)
- [ ] Define `FeaturePipeline` schema:
  - [ ] Ordered list of FeaturePlugin + params
- [ ] Define `SignalPipeline` schema:
  - [ ] Ordered list of SignalPlugin + params
- [ ] Define `ExecutionPolicy` schema:
  - [ ] Ordered list with priority
- [ ] Define `FillModel` schema:
  - [ ] FillModelPlugin + params
- [ ] Define `Constraints` schema:
  - [ ] max_concurrent_trades, max_drawdown, capital_model
- [ ] Define `ArtifactPlan` schema:
  - [ ] What to write flags
- [ ] Combine into `RunSpec` schema
- [ ] Add Pydantic validation
- [ ] Add RunSpec schema tests
- [ ] Document RunSpec schema

**Reference**: FR-14 (RunSpec Definition as Pipeline Graph), Roadmap Phase 7

---

### T7.2: Implement RunSpec Validation

**Status**: ⬜ Not Started  
**Dependencies**: T7.1

**TODOs**:

- [ ] Implement Pydantic validation:
  - [ ] Validate RunSpec before any work
  - [ ] Validate all required fields
  - [ ] Validate data types
- [ ] Implement plugin reference validation:
  - [ ] Verify all plugins exist
  - [ ] Verify plugins are loadable
  - [ ] Verify plugin parameters are valid
- [ ] Implement parameter validation:
  - [ ] Validate plugin parameters match schemas
  - [ ] Validate constraints are reasonable
- [ ] Implement completeness checks:
  - [ ] Verify RunSpec has all required sections
  - [ ] Verify pipelines are not empty (if required)
- [ ] Add validation error messages:
  - [ ] Clear, actionable error messages
- [ ] Add RunSpec validation tests
- [ ] Document RunSpec validation

**Reference**: FR-14 (RunSpec Validation), Roadmap Phase 7

---

### T7.3: Implement RunSpec Storage and Retrieval

**Status**: ⬜ Not Started  
**Dependencies**: T7.1, T7.2

**TODOs**:

- [ ] Implement RunSpec saving:
  - [ ] Serialize RunSpec to JSON
  - [ ] Write to `run_spec.json`
  - [ ] Validate JSON format
- [ ] Implement spec hash generation:
  - [ ] Calculate hash of RunSpec content
  - [ ] Write to `spec_hash.txt`
- [ ] Implement RunSpec loading:
  - [ ] Load RunSpec by ID (from run folder)
  - [ ] Parse JSON
  - [ ] Validate with Pydantic
- [ ] Implement RunSpec versioning:
  - [ ] Track RunSpec versions
  - [ ] Detect version changes
- [ ] Add RunSpec storage tests
- [ ] Document RunSpec storage

**Reference**: FR-14 (RunSpec Storage), Roadmap Phase 7

---

### T7.4: Implement Run Folder Contract Enforcement

**Status**: ⬜ Not Started  
**Dependencies**: T7.3, T2.4, T6.5, T6.6

**TODOs**:

- [ ] Create `artifacts/folder.py` module
- [ ] Implement run folder structure creation:
  - [ ] Create run folder with run_id
  - [ ] Create subdirectories: inputs/, derived/, results/, logs/
  - [ ] Create run_spec.json, spec_hash.txt
- [ ] Implement folder structure validation:
  - [ ] Verify all required files are present
  - [ ] Verify folder structure matches contract
  - [ ] Verify file permissions (read-only for Parquet)
- [ ] Implement contract enforcement:
  - [ ] Ensure immutability of Parquet files
  - [ ] Ensure all artifacts are in correct locations
- [ ] Add run folder contract tests
- [ ] Document run folder contract

**Reference**: FR-18 (Run Folder Structure), Roadmap Phase 7

---

### T7.5: Implement Contract Validation System

**Status**: ⬜ Not Started  
**Dependencies**: T2.2, T2.3, T7.1

**TODOs**:

- [ ] Create `contracts/validation.py` module
- [ ] Implement input contract validation:
  - [ ] Validate schemas match expected format
  - [ ] Validate fingerprints match RunSpec expectations
  - [ ] Validate on materialization and simulation start
- [ ] Implement output contract validation:
  - [ ] Validate output schemas
  - [ ] Calculate output fingerprints
  - [ ] Verify fingerprints are stored
- [ ] Implement fingerprint matching:
  - [ ] Compare fingerprints
  - [ ] Detect mismatches
  - [ ] Report mismatches with clear errors
- [ ] Implement schema version checking:
  - [ ] Check schema versions
  - [ ] Detect version mismatches
- [ ] Add contract validation tests
- [ ] Document contract validation

**Reference**: FR-19 (Input Contract Validation), FR-20 (Output Contract Validation), Roadmap Phase 7

---

### T7.6: Implement RunSpec Reproduction

**Status**: ⬜ Not Started  
**Dependencies**: T7.3, T7.5, T2.1, T5.1

**TODOs**:

- [ ] Create `artifacts/reproduction.py` module
- [ ] Implement RunSpec loading:
  - [ ] Load RunSpec by ID
- [ ] Implement input fingerprint validation:
  - [ ] Validate input fingerprints match materialized data
  - [ ] Detect mismatches
- [ ] Implement materialization check:
  - [ ] Check if materialized inputs exist
  - [ ] Use existing or re-materialize
- [ ] Implement simulation execution:
  - [ ] Execute simulation with RunSpec parameters
  - [ ] Use same seed for determinism
- [ ] Implement output fingerprint verification:
  - [ ] Compare output fingerprints with expected (if available)
  - [ ] Verify byte-identical results (within tolerance)
- [ ] Implement difference detection:
  - [ ] Detect and report any differences
  - [ ] Log reproduction success/failure
- [ ] Add reproduction tests
- [ ] Document RunSpec reproduction

**Reference**: FR-15 (RunSpec Reproduction), Roadmap Phase 7

---

### T7.7: Add RunSpec and Contract Tests

**Status**: ⬜ Not Started  
**Dependencies**: T7.1, T7.2, T7.3, T7.4, T7.5, T7.6

**TODOs**:

- [ ] Create `tests/contracts/` directory
- [ ] Write unit tests for RunSpec schema
- [ ] Write unit tests for RunSpec validation
- [ ] Write unit tests for RunSpec storage/retrieval
- [ ] Write unit tests for run folder contract
- [ ] Write unit tests for contract validation
- [ ] Write unit tests for RunSpec reproduction
- [ ] Write integration tests:
  - [ ] Test full RunSpec workflow
  - [ ] Test reproduction with test data
- [ ] Achieve >80% test coverage
- [ ] Document test setup

**Reference**: PRD Testing Requirements, Roadmap Phase 7

---

## Phase 8: CLI Interface

**Status**: ⬜ Not Started  
**Duration**: 2-3 weeks  
**Dependencies**: Phase 0, Phase 7

### T8.1: Set Up Typer CLI Framework

**Status**: ⬜ Not Started  
**Dependencies**: T0.2, T7.1

**TODOs**:

- [ ] Create `cli/main.py` module
- [ ] Set up Typer app:
  - [ ] Create main Typer app
  - [ ] Configure CLI entry point
- [ ] Set up Rich output formatting:
  - [ ] Configure Rich console
  - [ ] Set up output formatting
- [ ] Implement error handling:
  - [ ] Global error handler
  - [ ] User-friendly error messages
- [ ] Add CLI help system:
  - [ ] Command descriptions
  - [ ] Parameter help text
- [ ] Add CLI tests
- [ ] Document CLI setup

**Reference**: FR-21 (Backtest Command), Roadmap Phase 8

---

### T8.2: Implement `backtest run` Command

**Status**: ⬜ Not Started  
**Dependencies**: T8.1, T7.1, T2.1, T3.3, T4.2, T5.1, T6.5

**TODOs**:

- [ ] Create `cli/commands/run.py` module
- [ ] Implement command function:
  - [ ] Accept RunSpec parameters (--from, --to, filters, etc.)
  - [ ] Parse command-line arguments
  - [ ] Build RunSpec from arguments
- [ ] Implement full backtest workflow:
  - [ ] Materialize inputs
  - [ ] Run feature pipeline
  - [ ] Run signal pipeline
  - [ ] Run simulation
  - [ ] Calculate metrics
  - [ ] Generate reports
- [ ] Implement output display:
  - [ ] Display RunSpec ID
  - [ ] Display summary metrics
  - [ ] Display paths to results
  - [ ] Display fingerprints
- [ ] Add command tests
- [ ] Document run command

**Reference**: FR-21 (Backtest Command), Roadmap Phase 8

---

### T8.3: Implement `backtest materialize` Command

**Status**: ⬜ Not Started  
**Dependencies**: T8.1, T2.1

**TODOs**:

- [ ] Create `cli/commands/materialize.py` module
- [ ] Implement command function:
  - [ ] Accept materialization parameters
  - [ ] Parse command-line arguments
- [ ] Implement materialization workflow:
  - [ ] Materialize inputs only
  - [ ] Generate artifacts.json
  - [ ] Return materialization ID
- [ ] Implement output display:
  - [ ] Display materialization ID
  - [ ] Display paths to materialized files
  - [ ] Display fingerprints
- [ ] Add command tests
- [ ] Document materialize command

**Reference**: FR-23 (Materialize Command), Roadmap Phase 8

---

### T8.4: Implement `backtest results` Command

**Status**: ⬜ Not Started  
**Dependencies**: T8.1, T7.3

**TODOs**:

- [ ] Create `cli/commands/results.py` module
- [ ] Implement `list` subcommand:
  - [ ] List all backtest runs
  - [ ] Show RunSpec IDs and summaries
  - [ ] Format as table
- [ ] Implement `show <runspec-id>` subcommand:
  - [ ] Load RunSpec and results
  - [ ] Display detailed results
  - [ ] Format output (table, json, csv)
- [ ] Implement `export <runspec-id>` subcommand:
  - [ ] Export results to file
  - [ ] Support multiple formats
- [ ] Implement `reproduce <runspec-id>` subcommand:
  - [ ] Load RunSpec
  - [ ] Reproduce run
  - [ ] Display results
- [ ] Add command tests
- [ ] Document results command

**Reference**: FR-22 (Results Command), Roadmap Phase 8

---

### T8.5: Implement `backtest results compare` Command

**Status**: ⬜ Not Started  
**Dependencies**: T8.4, T7.1, T7.3

**TODOs**:

- [ ] Create `cli/commands/compare.py` module
- [ ] Implement comparison function:
  - [ ] Load two RunSpecs
  - [ ] Diff RunSpecs and identify differences
  - [ ] Load results for both runs
  - [ ] Compare results
- [ ] Implement difference explanation:
  - [ ] Explain result differences from RunSpec changes
  - [ ] Show which spec changes caused which metric changes
  - [ ] Format output clearly
- [ ] Add comparison tests
- [ ] Document compare command

**Reference**: FR-22 (Results Command), US-4 (Compare Backtest Runs), Roadmap Phase 8

---

### T8.6: Add CLI Tests

**Status**: ⬜ Not Started  
**Dependencies**: T8.1, T8.2, T8.3, T8.4, T8.5

**TODOs**:

- [ ] Create `tests/cli/` directory
- [ ] Write unit tests for CLI commands:
  - [ ] Test command execution
  - [ ] Test output formats
  - [ ] Test error handling
- [ ] Write integration tests:
  - [ ] Test full CLI workflows
  - [ ] Test with test data
- [ ] Achieve >80% test coverage
- [ ] Document test setup

**Reference**: PRD Testing Requirements, Roadmap Phase 8

---

## Phase 9: Testing & Validation

**Status**: ⬜ Not Started  
**Duration**: 3-4 weeks  
**Dependencies**: All previous phases

### T9.1: Complete Unit Test Coverage

**Status**: ⬜ Not Started  
**Dependencies**: All previous test tasks

**TODOs**:

- [ ] Review all unit test coverage:
  - [ ] Adapters (>80% coverage)
  - [ ] Materializer (>80% coverage)
  - [ ] Features (>80% coverage)
  - [ ] Signals (>80% coverage)
  - [ ] Simulator (>80% coverage)
  - [ ] Metrics (>80% coverage)
  - [ ] RunSpec/Contracts (>80% coverage)
  - [ ] CLI (>80% coverage)
- [ ] Fill coverage gaps:
  - [ ] Identify uncovered code
  - [ ] Write additional tests
- [ ] Verify coverage reports:
  - [ ] Generate coverage reports
  - [ ] Verify >80% coverage for all modules
- [ ] Document test coverage

**Reference**: PRD Testing Requirements, Roadmap Phase 9

---

### T9.2: Create Integration Tests

**Status**: ⬜ Not Started  
**Dependencies**: All previous phases

**TODOs**:

- [ ] Create `tests/integration/` directory
- [ ] Implement full backtest workflow test:
  - [ ] Materialization → Simulation → Metrics
  - [ ] End-to-end with test data
- [ ] Implement multiple RunSpec scenarios:
  - [ ] Different feature pipelines
  - [ ] Different signal pipelines
  - [ ] Different execution policies
- [ ] Implement test data generators:
  - [ ] Synthetic OHLCV data
  - [ ] Synthetic alert data
  - [ ] Test RunSpecs
- [ ] Add integration test fixtures
- [ ] Document integration tests

**Reference**: PRD Testing Requirements, Roadmap Phase 9

---

### T9.3: Implement Gate Criteria Tests

**Status**: ⬜ Not Started  
**Dependencies**: T7.6, T9.2

**TODOs**:

- [ ] Create `tests/gates/` directory
- [ ] Implement Gate 1 test (Byte-identical reproducibility):
  - [ ] Run same RunSpec twice
  - [ ] Compare summary.json fingerprints
  - [ ] Verify byte-identical (within tolerance)
- [ ] Implement Gate 2 test (Materialized input reuse):
  - [ ] Materialize inputs
  - [ ] Rerun simulation without database access
  - [ ] Verify simulation completes
- [ ] Implement Gate 3 test (Spec-based diffing):
  - [ ] Run two backtests with different RunSpecs
  - [ ] Compare results
  - [ ] Explain differences from RunSpec changes
- [ ] Implement Gate 4 test (Historical reproduction):
  - [ ] Create test run
  - [ ] Wait/simulate 30 days
  - [ ] Reproduce run with zero guesswork
  - [ ] Verify results match
- [ ] Add gate criteria test documentation

**Reference**: PRD Gate Criteria, Roadmap Phase 9

---

### T9.4: Create Regression Test Suite

**Status**: ⬜ Not Started  
**Dependencies**: T9.2

**TODOs**:

- [ ] Create `tests/regression/` directory
- [ ] Implement idempotency tests:
  - [ ] Same inputs → same outputs
  - [ ] Multiple runs produce identical results
- [ ] Implement determinism tests:
  - [ ] Seed-controlled randomness
  - [ ] Same seed → same results
- [ ] Implement contract compliance tests:
  - [ ] All contracts validated
  - [ ] All fingerprints match
- [ ] Create regression test data:
  - [ ] Known good RunSpecs
  - [ ] Expected outputs
- [ ] Add regression test documentation

**Reference**: PRD Testing Requirements, Roadmap Phase 9

---

### T9.5: Implement Performance Benchmarks

**Status**: ⬜ Not Started  
**Dependencies**: All previous phases

**TODOs**:

- [ ] Create `tests/performance/` directory
- [ ] Implement materialization benchmarks:
  - [ ] Benchmark materialization time
  - [ ] Test with standard dataset (1000 alerts, 1 month)
  - [ ] Verify < 2 minutes
- [ ] Implement simulation benchmarks:
  - [ ] Benchmark simulation time
  - [ ] Test with standard dataset
  - [ ] Verify < 5 minutes
- [ ] Implement Parquet I/O benchmarks:
  - [ ] Benchmark read/write times
  - [ ] Test with 100K rows
  - [ ] Verify < 10 seconds
- [ ] Implement memory benchmarks:
  - [ ] Benchmark peak memory usage
  - [ ] Test with standard dataset
  - [ ] Verify < 2GB
- [ ] Document performance benchmarks

**Reference**: PRD Performance Requirements, Roadmap Phase 9

---

### T9.6: Create Test Data and Fixtures

**Status**: ⬜ Not Started  
**Dependencies**: T0.3

**TODOs**:

- [ ] Create `tests/fixtures/` directory
- [ ] Implement synthetic OHLCV data generators:
  - [ ] Generate realistic OHLCV data
  - [ ] Configurable parameters
  - [ ] Deterministic generation
- [ ] Implement synthetic alert data generators:
  - [ ] Generate realistic alert data
  - [ ] Configurable parameters
  - [ ] Deterministic generation
- [ ] Create test RunSpecs:
  - [ ] Minimal RunSpecs for testing
  - [ ] Complex RunSpecs for integration tests
- [ ] Create test fixtures:
  - [ ] Fixtures for all layers
  - [ ] Reusable test data
- [ ] Document test data and fixtures

**Reference**: PRD Testing Requirements, Roadmap Phase 9

---

## Milestone Tracking

### Milestone 1: Core Data Pipeline

**Status**: ⬜ Not Started  
**Target**: Phases 0-3  
**Duration**: 6-9 weeks

**Phase Completion**:

- [ ] Phase 0: Foundation & Setup
- [ ] Phase 1: Adapters Layer
- [ ] Phase 2: Materializer Layer
- [ ] Phase 3: Feature/Path Builder Layer

**Success Criteria**:

- [ ] Can load data from ClickHouse and DuckDB
- [ ] Can materialize inputs to Parquet with fingerprints
- [ ] Can compute features using FeaturePlugins
- [ ] All data contracts are validated

---

### Milestone 2: Simulation Engine

**Status**: ⬜ Not Started  
**Target**: Phases 4-6  
**Duration**: 6-9 weeks

**Phase Completion**:

- [ ] Phase 4: Signal Generation Layer
- [ ] Phase 5: Simulator Layer
- [ ] Phase 6: Metrics & Reports Layer

**Success Criteria**:

- [ ] Can generate signals from features
- [ ] Can execute deterministic simulations
- [ ] Can derive trades from events
- [ ] Can calculate performance metrics
- [ ] Can generate summary.json and artifacts.json

---

### Milestone 3: Complete Platform

**Status**: ⬜ Not Started  
**Target**: Phases 7-8  
**Duration**: 4-6 weeks

**Phase Completion**:

- [ ] Phase 7: RunSpec & Contracts
- [ ] Phase 8: CLI Interface

**Success Criteria**:

- [ ] RunSpec schema is complete and validated
- [ ] Run folder contract is enforced
- [ ] CLI commands work end-to-end
- [ ] Can reproduce runs from RunSpecs
- [ ] Can compare runs and explain differences

---

### Milestone 4: Production Ready

**Status**: ⬜ Not Started  
**Target**: Phase 9  
**Duration**: 3-4 weeks

**Phase Completion**:

- [ ] Phase 9: Testing & Validation

**Success Criteria**:

- [ ] >80% unit test coverage
- [ ] All integration tests pass
- [ ] All 4 gate criteria pass
- [ ] Performance benchmarks meet requirements
- [ ] Regression tests ensure idempotency

---

## Progress Tracking

### Overall Progress

**Total Tasks**: 90+ tasks across 10 phases  
**Completed**: 0  
**In Progress**: 0  
**Not Started**: 90+

### Phase Status Summary

| Phase | Status | Tasks | Completed | In Progress |
|-------|--------|-------|-----------|-------------|
| Phase 0 | ⬜ Not Started | 5 | 0 | 0 |
| Phase 1 | ⬜ Not Started | 4 | 0 | 0 |
| Phase 2 | ⬜ Not Started | 6 | 0 | 0 |
| Phase 3 | ⬜ Not Started | 6 | 0 | 0 |
| Phase 4 | ⬜ Not Started | 5 | 0 | 0 |
| Phase 5 | ⬜ Not Started | 9 | 0 | 0 |
| Phase 6 | ⬜ Not Started | 7 | 0 | 0 |
| Phase 7 | ⬜ Not Started | 7 | 0 | 0 |
| Phase 8 | ⬜ Not Started | 6 | 0 | 0 |
| Phase 9 | ⬜ Not Started | 6 | 0 | 0 |

---

## Notes

- Each task should be assigned to an agent or developer
- Tasks can be worked on in parallel where dependencies allow
- Update task status as work progresses
- Reference PRD functional requirements (FR-X) for detailed specifications
- Reference roadmap.md for phase-level details

---

## Change Log

| Date | Version | Changes |
|------|---------|---------|
| 2024 | 1.0 | Initial project plan creation |
