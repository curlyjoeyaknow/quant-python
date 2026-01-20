# Review Assumptions and Resolutions

## PRD Ambiguities Resolved

### 1. Python-Only Runtime
**PRD States**: "Python-Only Runtime: Use Python exclusively for a single runtime, single set of contracts, and unified development experience"

**Observation**: There are two implementations:
- `backtesting-platform/` - TypeScript/Python hybrid
- `quantbot-lab/` - Python-only

**Resolution**: `quantbot-lab` is the correct implementation per PRD. The TypeScript hybrid in `backtesting-platform` violates the PRD requirement.

### 2. RunSpec Structure
**PRD States**: RunSpec must include feature_pipeline, signal_pipeline, execution_policy, fill_model

**Observation**: Current `RunSpec` schema in `contracts/schemas.py` only includes base fields (run_meta, universe, time_range, data), missing pipeline definitions.

**Resolution**: RunSpec must be extended to include all pipeline definitions before Phase 3-5 implementation.

### 3. Time Handling
**PRD States**: "Confirm time handling is explicit and stable (UTC, epoch ms, ISO). No locale surprises."

**Observation**: Schemas use `datetime` with UTC timezone, but need to verify all code uses UTC consistently.

**Resolution**: All timestamps must be:
- Stored as UTC
- Explicitly converted to UTC on input
- Never use local time
- Use `datetime.utcnow()` or `datetime.now(timezone.utc)` consistently

### 4. Fingerprint Algorithm
**PRD States**: SHA256 hash of file contents

**Observation**: `materializer/fingerprints.py` has two functions:
- `calculate_file_fingerprint()` - hashes raw file bytes
- `calculate_parquet_fingerprint()` - hashes Parquet data content

**Resolution**: Use `calculate_parquet_fingerprint()` for reproducibility (data content, not file bytes). This is more robust for compression differences.

### 5. Schema Versioning
**PRD States**: Schema versioning for backward compatibility

**Observation**: Schemas have version metadata but no migration path defined.

**Resolution**: For v1, strict schema matching is required. Migration utilities can be added later.

### 6. Determinism Contract
**PRD States**: "Same canonical inputs + same engine_version + same config snapshot ⇒ same outputs"

**Observation**: Need to verify:
- No non-deterministic operations (random without seed, dict iteration order, etc.)
- Seed is stored in RunSpec
- All operations are deterministic

**Resolution**: 
- All randomness must use `random.Random(seed)` from RunSpec
- Dict iteration must be sorted
- Floating point operations must have explicit rounding rules
- No time-dependent operations (use RunSpec timestamps)

### 7. Idempotency
**PRD States**: "If we have keys like `signal_key` (or equivalent), they are the primary identity; duplicates are tolerated and deduped by key."

**Observation**: Need to verify deduplication logic exists.

**Resolution**: Duplicate events with same key should be deduplicated, keeping first occurrence.

### 8. Append-Only
**PRD States**: "No mutation of facts; 'updates' are new rows/events that supersede prior ones."

**Observation**: Need to verify no in-place updates to Parquet files or event logs.

**Resolution**: All "updates" must be new rows with later timestamps. No UPDATE operations on Parquet files.

### 9. Simulation-Only Boundary
**PRD States**: "This repo must not contain live trading/signing/sending wallet primitives or execution dependencies."

**Observation**: Need to verify no wallet, signing, or live trading code exists.

**Resolution**: Codebase must be scanned for any wallet/signing/live trading imports or code. All must be removed.

### 10. Event Ledger as Truth Source
**PRD States**: "events.parquet is the immutable truth source. All other outputs (trades, metrics) can be recomputed from events."

**Observation**: Need to verify events.parquet structure and that trades/metrics are derived, not stored separately as source of truth.

**Resolution**: 
- events.parquet must contain all events (fills, stops, position updates, signals)
- trades.parquet must be derived from events.parquet
- metrics.parquet must be derived from events.parquet or trades.parquet
- No circular dependencies

## Conservative Choices Made

1. **Strict Schema Matching**: For v1, require exact schema matches. No migrations yet.
2. **UTC Only**: All timestamps must be UTC, no timezone conversions.
3. **Deterministic Sorting**: All dict/list iterations must be sorted for determinism.
4. **Explicit Seeds**: All randomness must use RunSpec seed explicitly.
5. **Fail Fast**: Contract violations fail immediately with clear errors.

