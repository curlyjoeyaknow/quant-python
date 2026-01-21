# PRD Compliance Checklist

## Core Contracts (Non-Negotiables)

### ✅/❌ Simulation-Only Boundary
- [x] No wallet primitives (wallet, signing, key management) ✅ **COMPLIANT**: No wallet/trading API code found
- [x] No live trading execution dependencies ✅ **COMPLIANT**: All execution is simulation-only
- [x] No network calls to trading APIs ✅ **COMPLIANT**: No trading API dependencies
- [x] All execution is simulation-only ✅ **COMPLIANT**: Confirmed in simulator implementation

### ✅/❌ Determinism Contract
- [ ] Same RunSpec + same engine_version → same outputs (byte-for-byte) ⚠️ **PARTIAL**: Seed exists but full determinism needs verification
- [x] Seed stored in RunSpec and used for all randomness ✅ **COMPLIANT**: RunSpec.run_meta.seed exists, simulator accepts seed
- [ ] No non-deterministic operations (dict iteration, random without seed, time-dependent) ⚠️ **NEEDS REVIEW**: Some deterministic sorting found (sorted_tokens), but needs comprehensive audit
- [ ] Floating point operations have explicit rounding rules ❌ **NON-COMPLIANT**: No explicit rounding rules found
- [ ] All sorting is stable and explicit ⚠️ **PARTIAL**: Some sorting found (e.g., sorted_tokens in ClickHouseReader), but not comprehensive

### ✅/❌ Idempotency
- [ ] Events have primary keys (signal_key or equivalent) ❌ **NON-COMPLIANT**: Events use event_id, but no signal_key for deduplication
- [ ] Duplicates are deduplicated by key ❌ **NON-COMPLIANT**: No deduplication logic found in EventLedger
- [ ] Same inputs produce same outputs regardless of duplicate presence ❌ **NON-COMPLIANT**: Missing deduplication

### ✅/❌ Append-Only
- [x] No mutation of Parquet files ✅ **COMPLIANT**: Materializer only writes new files
- [x] No UPDATE operations on events ✅ **COMPLIANT**: EventLedger only appends events
- [x] All "updates" are new rows with later timestamps ✅ **COMPLIANT**: Events recorded chronologically
- [x] Parquet files are immutable after creation ✅ **COMPLIANT**: Files are read-only after materialization

## Input Contracts

### ✅/❌ alerts.parquet
- [x] Explicit schema definition (PyArrow) ✅ **COMPLIANT**: get_alerts_schema() in materializer/schemas.py
- [x] Schema versioning (v1.0) ✅ **COMPLIANT**: ALERTS_SCHEMA_VERSION = "1.0"
- [x] SHA256 fingerprint stored in artifacts.json ✅ **COMPLIANT**: Materializer calculates and stores fingerprints
- [x] Schema validation on read ✅ **COMPLIANT**: validate_parquet_schema() in contracts/validation.py
- [x] Fingerprint validation on use ✅ **COMPLIANT**: validate_fingerprint_match() in contracts/validation.py
- [x] File is read-only after materialization ✅ **COMPLIANT**: Immutable after creation

### ✅/❌ ohlcv.parquet
- [x] Explicit schema definition (PyArrow) ✅ **COMPLIANT**: get_ohlcv_schema() in materializer/schemas.py
- [x] Schema versioning (v1.0) ✅ **COMPLIANT**: OHLCV_SCHEMA_VERSION = "1.0"
- [x] SHA256 fingerprint stored in artifacts.json ✅ **COMPLIANT**: Materializer calculates and stores fingerprints
- [x] Schema validation on read ✅ **COMPLIANT**: validate_parquet_schema() supports "ohlcv"
- [x] Fingerprint validation on use ✅ **COMPLIANT**: validate_fingerprint_match() available
- [x] File is read-only after materialization ✅ **COMPLIANT**: Immutable after creation

## RunSpec Contract

### ✅/❌ RunSpec Structure
- [x] run_meta (run_id, created_at, engine_version, seed) ✅ **COMPLIANT**: All fields present in RunMeta
- [x] universe (chains, mints, callers) ✅ **COMPLIANT**: Universe model has all fields
- [x] time_range (start_ts, end_ts) ✅ **COMPLIANT**: TimeRange model present
- [x] data (candle_interval, lookback_windows) ✅ **COMPLIANT**: DataConfig model present
- [x] feature_pipeline (ordered list of FeaturePlugin + params) ✅ **COMPLIANT**: List[PluginConfig]
- [x] signal_pipeline (ordered list of SignalPlugin + params) ✅ **COMPLIANT**: List[PluginConfig]
- [x] execution_policy (ordered list with priority) ✅ **COMPLIANT**: List[ExecutionPolicyConfig] with priority
- [x] fill_model (FillModelPlugin + params) ✅ **COMPLIANT**: FillModelConfig present
- [x] constraints (max_concurrent_trades, max_drawdown, capital_model) ✅ **COMPLIANT**: Constraints model present
- [x] artifact_plan (write flags) ✅ **COMPLIANT**: ArtifactPlan model present

### ✅/❌ RunSpec Validation
- [x] Pydantic validation before any work ✅ **COMPLIANT**: RunSpec is Pydantic BaseModel
- [ ] Plugin references validated (exist and loadable) ⚠️ **NEEDS REVIEW**: Plugin registry exists but validation needs verification
- [x] Parameter validation ✅ **COMPLIANT**: Pydantic validates parameters
- [x] Completeness checks ✅ **COMPLIANT**: validate_runspec_completeness() in contracts/validation.py

### ✅/❌ RunSpec Storage
- [x] Stored as JSON (`run_spec.json`) ✅ **COMPLIANT**: create_runspec_json() in contracts/run_folder.py
- [ ] Spec hash stored (`spec_hash.txt`) ⚠️ **NEEDS REVIEW**: DAL stores spec_hash, but need to verify file creation
- [x] RunSpec ID (UUID or content hash) ✅ **COMPLIANT**: RunMeta.run_id is UUID
- [x] Immutable once created ✅ **COMPLIANT**: Files are write-once

## Output Contracts

### ✅/❌ events.parquet (Truth Source)
- [x] Contains all events: fills, stops, position updates, signals ✅ **COMPLIANT**: EventLedger records all event types
- [x] Explicit schema definition ✅ **COMPLIANT**: get_events_schema() in materializer/schemas.py
- [x] SHA256 fingerprint ✅ **COMPLIANT**: Fingerprints calculated for Parquet files
- [x] Immutable after creation ✅ **COMPLIANT**: Files are write-once
- [x] All other outputs derivable from events.parquet ✅ **COMPLIANT**: Trades derived from events

### ✅/❌ trades.parquet
- [x] Derived from events.parquet (not source of truth) ✅ **COMPLIANT**: TradeDeriver exists in metrics/trades.py
- [x] Explicit schema definition ✅ **COMPLIANT**: get_trades_schema() in materializer/schemas.py
- [x] SHA256 fingerprint ✅ **COMPLIANT**: Fingerprints calculated
- [x] Entry/exit pairs ✅ **COMPLIANT**: TradeDeriver matches entry/exit events
- [x] Trade-by-trade P&L ✅ **COMPLIANT**: P&L calculated per trade

### ✅/❌ metrics.parquet
- [x] Derived from events.parquet or trades.parquet ✅ **COMPLIANT**: Metrics computed from trades/events
- [x] Explicit schema definition ✅ **COMPLIANT**: Schema definitions exist
- [x] SHA256 fingerprint ✅ **COMPLIANT**: Fingerprints calculated
- [x] Standard metrics included ✅ **COMPLIANT**: MetricPluginRegistry with standard metrics

### ✅/❌ summary.json
- [x] Key metrics ✅ **COMPLIANT**: SummaryGenerator includes metrics
- [x] RunSpec reference ✅ **COMPLIANT**: summary includes run_metadata
- [x] Execution metadata ✅ **COMPLIANT**: Metadata included in summary
- [ ] SHA256 fingerprint ⚠️ **NEEDS REVIEW**: Need to verify fingerprint is calculated for summary.json
- [x] Valid JSON ✅ **COMPLIANT**: JSON serialization used

### ✅/❌ artifacts.json
- [x] Manifest of all artifacts ✅ **COMPLIANT**: ArtifactManifest tracks all artifacts
- [x] Input schemas and fingerprints ✅ **COMPLIANT**: add_input_artifact() stores schema and fingerprint
- [x] Output schemas and fingerprints ✅ **COMPLIANT**: add_output_artifact() stores schema and fingerprint
- [x] RunSpec reference ✅ **COMPLIANT**: Manifest includes run_id and engine_version
- [x] Metadata (row_count, min_ts, max_ts, schema_version) ✅ **COMPLIANT**: Metadata stored per artifact
- [x] SHA256 fingerprint ✅ **COMPLIANT**: Manifest fingerprint calculated

## Layer Architecture

### ✅/❌ Adapters Layer (Read-Only)
- [x] ClickHouseReader: SELECT only, no INSERT/UPDATE/DELETE ✅ **COMPLIANT**: Only SELECT queries in get_candles()
- [x] DuckDBReader: SELECT only, no INSERT/UPDATE/DELETE ✅ **COMPLIANT**: read_only=True, checks for dangerous keywords
- [x] Connection pooling ✅ **COMPLIANT**: Connection pooling in adapters/base.py
- [x] Error handling with retries ✅ **COMPLIANT**: @retry_on_error decorator used

### ✅/❌ Materializer Layer
- [x] Materializes alerts.parquet with schema + fingerprint ✅ **COMPLIANT**: materialize_alerts() uses schema and calculates fingerprint
- [x] Materializes ohlcv.parquet with schema + fingerprint ✅ **COMPLIANT**: materialize_ohlcv() uses schema and calculates fingerprint
- [x] Generates artifacts.json with metadata ✅ **COMPLIANT**: ArtifactManifest class exists
- [x] Validates data quality (coverage, gaps) ✅ **COMPLIANT**: DataQualityValidator exists
- [x] Immutable Parquet files ✅ **COMPLIANT**: Files are write-once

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
- [x] Deterministic candle replay loop ✅ **COMPLIANT**: CandleReplaySimulator iterates candles chronologically
- [x] Chronological iteration ✅ **COMPLIANT**: candles_df.sort_index() ensures chronological order
- [x] Position state machine ✅ **COMPLIANT**: PositionState class exists
- [x] ExecutionPolicyPlugin interface ✅ **COMPLIANT**: ExecutionPolicyPlugin base class exists
- [x] FillModelPlugin interface ✅ **COMPLIANT**: FillModelPlugin base class exists
- [x] Seed-controlled randomness ✅ **COMPLIANT**: seed parameter passed to simulator
- [x] Single-threaded execution ✅ **COMPLIANT**: Sequential candle processing (parallel only for independent ops)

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
- [x] All timestamps stored as UTC ✅ **COMPLIANT**: Schemas use pa.timestamp("us", tz="UTC")
- [x] All datetime operations use UTC ✅ **COMPLIANT**: timezone.utc used throughout codebase
- [x] No locale-dependent operations ✅ **COMPLIANT**: UTC explicitly used
- [x] Explicit UTC conversion on input ✅ **COMPLIANT**: UTC conversion in materializer

## Event Schemas

### ✅/❌ Schema Versioning
- [x] Event schemas are versioned ✅ **COMPLIANT**: EVENTS_SCHEMA_VERSION = "1.0" in schemas.py
- [x] Schema validation at boundaries ✅ **COMPLIANT**: validate_parquet_schema() at read/write boundaries
- [x] Version stored in metadata ✅ **COMPLIANT**: Schema metadata includes schema_version

### ✅/❌ Schema Validation
- [x] Pydantic validation for domain types ✅ **COMPLIANT**: All domain types use Pydantic BaseModel
- [x] PyArrow validation for Parquet schemas ✅ **COMPLIANT**: validate_parquet_schema() validates PyArrow schemas
- [x] Runtime validation at API boundaries ✅ **COMPLIANT**: Validation at materializer, simulator boundaries

## Sorting and Ordering

### ✅/❌ Deterministic Ordering
- [ ] All dict iterations are sorted
- [ ] All list operations preserve order
- [ ] Explicit ordering keys for all sorts
- [ ] Stable sort algorithms

## Randomization

### ✅/❌ Seed Control
- [ ] All randomness uses RunSpec seed ⚠️ **NEEDS REVIEW**: Seed exists but need to verify all RNG uses it
- [x] Seed stored in run metadata ✅ **COMPLIANT**: RunMeta.seed field present
- [ ] No random operations without seed ⚠️ **NEEDS REVIEW**: Need comprehensive audit of all random operations
- [ ] Deterministic random number generation ⚠️ **NEEDS REVIEW**: Need to verify numpy.random.seed() or equivalent used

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

