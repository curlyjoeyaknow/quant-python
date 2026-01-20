# PRD Compliance Checklist

## Core Contracts (Non-Negotiables)

### ✅/❌ Simulation-Only Boundary
- [ ] No wallet primitives (wallet, signing, key management)
- [ ] No live trading execution dependencies
- [ ] No network calls to trading APIs
- [ ] All execution is simulation-only

### ✅/❌ Determinism Contract
- [ ] Same RunSpec + same engine_version → same outputs (byte-for-byte)
- [ ] Seed stored in RunSpec and used for all randomness
- [ ] No non-deterministic operations (dict iteration, random without seed, time-dependent)
- [ ] Floating point operations have explicit rounding rules
- [ ] All sorting is stable and explicit

### ✅/❌ Idempotency
- [ ] Events have primary keys (signal_key or equivalent)
- [ ] Duplicates are deduplicated by key
- [ ] Same inputs produce same outputs regardless of duplicate presence

### ✅/❌ Append-Only
- [ ] No mutation of Parquet files
- [ ] No UPDATE operations on events
- [ ] All "updates" are new rows with later timestamps
- [ ] Parquet files are immutable after creation

## Input Contracts

### ✅/❌ alerts.parquet
- [ ] Explicit schema definition (PyArrow)
- [ ] Schema versioning (v1.0)
- [ ] SHA256 fingerprint stored in artifacts.json
- [ ] Schema validation on read
- [ ] Fingerprint validation on use
- [ ] File is read-only after materialization

### ✅/❌ ohlcv.parquet
- [ ] Explicit schema definition (PyArrow)
- [ ] Schema versioning (v1.0)
- [ ] SHA256 fingerprint stored in artifacts.json
- [ ] Schema validation on read
- [ ] Fingerprint validation on use
- [ ] File is read-only after materialization

## RunSpec Contract

### ✅/❌ RunSpec Structure
- [ ] run_meta (run_id, created_at, engine_version, seed)
- [ ] universe (chains, mints, callers)
- [ ] time_range (start_ts, end_ts)
- [ ] data (candle_interval, lookback_windows)
- [ ] feature_pipeline (ordered list of FeaturePlugin + params)
- [ ] signal_pipeline (ordered list of SignalPlugin + params)
- [ ] execution_policy (ordered list with priority)
- [ ] fill_model (FillModelPlugin + params)
- [ ] constraints (max_concurrent_trades, max_drawdown, capital_model)
- [ ] artifact_plan (write flags)

### ✅/❌ RunSpec Validation
- [ ] Pydantic validation before any work
- [ ] Plugin references validated (exist and loadable)
- [ ] Parameter validation
- [ ] Completeness checks

### ✅/❌ RunSpec Storage
- [ ] Stored as JSON (`run_spec.json`)
- [ ] Spec hash stored (`spec_hash.txt`)
- [ ] RunSpec ID (UUID or content hash)
- [ ] Immutable once created

## Output Contracts

### ✅/❌ events.parquet (Truth Source)
- [ ] Contains all events: fills, stops, position updates, signals
- [ ] Explicit schema definition
- [ ] SHA256 fingerprint
- [ ] Immutable after creation
- [ ] All other outputs derivable from events.parquet

### ✅/❌ trades.parquet
- [ ] Derived from events.parquet (not source of truth)
- [ ] Explicit schema definition
- [ ] SHA256 fingerprint
- [ ] Entry/exit pairs
- [ ] Trade-by-trade P&L

### ✅/❌ metrics.parquet
- [ ] Derived from events.parquet or trades.parquet
- [ ] Explicit schema definition
- [ ] SHA256 fingerprint
- [ ] Standard metrics included

### ✅/❌ summary.json
- [ ] Key metrics
- [ ] RunSpec reference
- [ ] Execution metadata
- [ ] SHA256 fingerprint
- [ ] Valid JSON

### ✅/❌ artifacts.json
- [ ] Manifest of all artifacts
- [ ] Input schemas and fingerprints
- [ ] Output schemas and fingerprints
- [ ] RunSpec reference
- [ ] Metadata (row_count, min_ts, max_ts, schema_version)
- [ ] SHA256 fingerprint

## Layer Architecture

### ✅/❌ Adapters Layer (Read-Only)
- [ ] ClickHouseReader: SELECT only, no INSERT/UPDATE/DELETE
- [ ] DuckDBReader: SELECT only, no INSERT/UPDATE/DELETE
- [ ] Connection pooling
- [ ] Error handling with retries

### ✅/❌ Materializer Layer
- [ ] Materializes alerts.parquet with schema + fingerprint
- [ ] Materializes ohlcv.parquet with schema + fingerprint
- [ ] Generates artifacts.json with metadata
- [ ] Validates data quality (coverage, gaps)
- [ ] Immutable Parquet files

### ✅/❌ Feature Builder Layer
- [ ] FeaturePlugin interface defined
- [ ] Time Fence API prevents future data access
- [ ] Pure functions (no I/O, no globals)
- [ ] No column mutations
- [ ] Ordered execution

### ✅/❌ Signal Generation Layer
- [ ] SignalPlugin interface defined
- [ ] Time Fence API integration
- [ ] Pure functions
- [ ] Discrete signals (ENTER, EXIT, SET_STOP, etc.)
- [ ] Ordered execution

### ✅/❌ Simulator Layer
- [ ] Deterministic candle replay loop
- [ ] Chronological iteration
- [ ] Position state machine
- [ ] ExecutionPolicyPlugin interface
- [ ] FillModelPlugin interface
- [ ] Seed-controlled randomness
- [ ] Single-threaded execution

### ✅/❌ Metrics Layer
- [ ] Trade derivation from events.parquet
- [ ] MetricPlugin interface
- [ ] Standard metrics calculation
- [ ] Mathematical correctness

### ✅/❌ Reports Layer
- [ ] summary.json generation
- [ ] artifacts.json updates
- [ ] Fingerprint calculation for all outputs

## Run Folder Contract

### ✅/❌ Folder Structure
- [ ] `runs/<run_id>/` directory
- [ ] `run_spec.json` present
- [ ] `spec_hash.txt` present
- [ ] `artifacts.json` present
- [ ] `summary.json` present
- [ ] `inputs/alerts.parquet` present
- [ ] `inputs/ohlcv.parquet` present
- [ ] `derived/features.parquet` (if artifact_plan.write_features)
- [ ] `derived/signals.parquet` (if artifact_plan.write_signals)
- [ ] `results/events.parquet` present
- [ ] `results/trades.parquet` present
- [ ] `results/metrics.parquet` present
- [ ] `logs/run.log` present

## Gate Criteria

### ✅/❌ Gate 1: Byte-Identical Reproducibility
- [ ] Same RunSpec twice → byte-identical summary.json (within tolerance)
- [ ] Fingerprint matching logic
- [ ] Tolerance for floating-point differences (1e-9 default)

### ✅/❌ Gate 2: Materialized Input Reuse
- [ ] Can rerun simulation without database access
- [ ] Uses materialized Parquet files only
- [ ] Validates fingerprints match

### ✅/❌ Gate 3: Spec-Based Diffing
- [ ] Can diff two RunSpecs
- [ ] Can explain result differences from spec changes
- [ ] Comparison utilities

### ✅/❌ Gate 4: Historical Reproduction
- [ ] Can reproduce 30-day-old run with zero guesswork
- [ ] RunSpec contains all needed information
- [ ] Materialized inputs reusable

## Time Handling

### ✅/❌ UTC Consistency
- [ ] All timestamps stored as UTC
- [ ] All datetime operations use UTC
- [ ] No locale-dependent operations
- [ ] Explicit UTC conversion on input

## Event Schemas

### ✅/❌ Schema Versioning
- [ ] Event schemas are versioned
- [ ] Schema validation at boundaries
- [ ] Version stored in metadata

### ✅/❌ Schema Validation
- [ ] Pydantic validation for domain types
- [ ] PyArrow validation for Parquet schemas
- [ ] Runtime validation at API boundaries

## Sorting and Ordering

### ✅/❌ Deterministic Ordering
- [ ] All dict iterations are sorted
- [ ] All list operations preserve order
- [ ] Explicit ordering keys for all sorts
- [ ] Stable sort algorithms

## Randomization

### ✅/❌ Seed Control
- [ ] All randomness uses RunSpec seed
- [ ] Seed stored in run metadata
- [ ] No random operations without seed
- [ ] Deterministic random number generation

## Error Handling

### ✅/❌ Contract Violations
- [ ] Fail fast on schema mismatches
- [ ] Fail fast on fingerprint mismatches
- [ ] Clear error messages with context
- [ ] No silent failures

## Testing

### ✅/❌ Test Coverage
- [ ] >80% unit test coverage
- [ ] Integration tests for full workflow
- [ ] Gate criteria tests
- [ ] Regression tests for determinism
- [ ] Edge case tests (empty inputs, duplicates, out-of-order, corrupt data)

## Performance

### ✅/❌ Performance Requirements
- [ ] Materialization < 2 minutes (1000 alerts, 1 month)
- [ ] Backtest execution < 5 minutes (using materialized inputs)
- [ ] Parquet I/O < 10 seconds (100K rows)
- [ ] Memory usage < 2GB (standard dataset)

