# Test Strategy: Contract Enforcement

**Version**: 1.0  
**Last Updated**: 2024  
**Purpose**: Enforce non-negotiable contracts through comprehensive testing and static analysis

## Overview

This document defines the test strategy for enforcing the platform's core contracts:

1. **Simulation-only boundary**: No live trading/signing/sending/wallet execution deps
2. **Determinism**: Same inputs + engine_version + config snapshot → same outputs
3. **Idempotency**: Keyed entities dedupe properly; duplicates don't change results
4. **Append-only**: No in-place mutation; updates are new events/rows
5. **Stable schemas**: Inputs validated at boundaries; schema versions explicit
6. **Ports/adapters boundaries**: Pure core logic doesn't import infra code

## Test Pyramid

```
        /\
       /  \  E2E Tests (Gate Criteria)
      /____\
     /      \  Integration Tests (Adapters, Materialization)
    /________\
   /          \  Unit Tests (Pure Functions, Invariants)
  /____________\
 /              \  Property-Based Tests (Idempotency, Permutations)
/________________\
```

### Distribution Target
- **Unit Tests**: 60% (fast, isolated, pure functions)
- **Integration Tests**: 25% (adapters, materialization, DB interactions)
- **Property-Based Tests**: 10% (idempotency, determinism properties)
- **E2E/Gate Tests**: 5% (full backtest runs, reproducibility)

## Test Matrix

### Unit Tests

#### Pure Function Tests
- **Location**: `tests/unit/`
- **Scope**: Pure functions without side effects
- **Examples**:
  - Schema validation functions
  - Fingerprint calculation
  - Event deduplication logic
  - Signal key generation
  - Metric calculations (Sharpe, drawdown, etc.)

#### Invariant Tests
- **Location**: `tests/unit/invariants/`
- **Scope**: Contract invariants that must always hold
- **Examples**:
  - `high >= low` for candles
  - `end_ts > start_ts` for time ranges
  - Event timestamps are monotonic
  - Fingerprints are deterministic (same input → same hash)

#### Edge Case Tests
- **Location**: `tests/unit/edge_cases/`
- **Scope**: Boundary conditions, empty inputs, malformed data
- **Examples**:
  - Empty alert list
  - Single candle
  - Zero volume candles
  - Missing required fields
  - Invalid timestamps

### Integration Tests

#### Adapter Tests
- **Location**: `tests/integration/adapters/`
- **Scope**: Read-only adapters (ClickHouse, DuckDB)
- **Examples**:
  - ClickHouseReader queries (SELECT only)
  - DuckDBReader queries (SELECT only)
  - Connection pooling
  - Error handling (connection failures, query timeouts)
  - **Contract**: No INSERT/UPDATE/DELETE operations

#### Materialization Tests
- **Location**: `tests/integration/materializer/`
- **Scope**: Data materialization to Parquet
- **Examples**:
  - Materialize alerts → alerts.parquet
  - Materialize OHLCV → ohlcv.parquet
  - Fingerprint calculation and validation
  - Schema validation on write
  - Immutability (read-only after creation)
  - **Contract**: Append-only, deterministic fingerprints

#### Plugin System Tests
- **Location**: `tests/integration/plugins/`
- **Scope**: Plugin loading, execution, boundaries
- **Examples**:
  - FeaturePlugin execution (no future data access)
  - SignalPlugin execution (pure functions)
  - ExecutionPolicyPlugin execution (deterministic)
  - Plugin discovery and validation
  - **Contract**: Plugins are pure, no I/O, no globals

### Golden Tests / Snapshot Tests

#### Determinism Tests
- **Location**: `tests/golden/determinism/`
- **Scope**: Byte-identical outputs from identical inputs
- **Examples**:
  - Fixed seed + fixed input → exact output snapshot
  - RunSpec reproduction → identical summary.json
  - Materialization → identical fingerprints
  - **Contract**: Same inputs → same outputs (within tolerance)

#### Schema Stability Tests
- **Location**: `tests/golden/schemas/`
- **Scope**: Schema versions and backward compatibility
- **Examples**:
  - Schema versioning (v1 → v2 migration)
  - Backward compatibility (old data works with new schema)
  - Schema validation at boundaries
  - **Contract**: Stable schemas, explicit versions

### Property-Based Tests

#### Idempotency Tests
- **Location**: `tests/property/idempotency/`
- **Scope**: Duplicate handling, keyed entity deduplication
- **Examples**:
  - Duplicate alerts → same results
  - Duplicate signals → same results
  - Out-of-order events → same final state
  - **Contract**: Idempotency for keyed entities

#### Permutation Invariance Tests
- **Location**: `tests/property/permutations/`
- **Scope**: Order-independent operations
- **Examples**:
  - Shuffle events → same final outputs (when order-independent)
  - Shuffle alerts → same materialization result
  - **Contract**: Order invariance where logically valid

#### Append-Only Tests
- **Location**: `tests/property/append_only/`
- **Scope**: No in-place mutation
- **Examples**:
  - Updates add rows/events; prior rows unchanged
  - Event ledger grows monotonically
  - No overwrites of existing events
  - **Contract**: Append-only, immutable facts

### Regression Tests

#### Bug Reproduction Tests
- **Location**: `tests/regression/`
- **Scope**: Bugs found by reviewers, fixed issues
- **Examples**:
  - Specific bug scenarios
  - Edge cases that caused failures
  - Performance regressions

### Gate Criteria Tests

#### Gate 1: Byte-Identical Reproducibility
- **Location**: `tests/gates/gate1_reproducibility/`
- **Test**: Run same RunSpec twice → byte-identical summary.json
- **Tolerance**: Floating-point tolerance (1e-9 default)

#### Gate 2: Materialized Input Reuse
- **Location**: `tests/gates/gate2_materialization/`
- **Test**: Materialize inputs → rerun simulation without DB access
- **Contract**: Simulation-only uses materialized Parquet files

#### Gate 3: Spec-Based Diffing
- **Location**: `tests/gates/gate3_diffing/`
- **Test**: Diff two runs → explain differences from RunSpec changes
- **Contract**: Result differences traceable to spec differences

#### Gate 4: Historical Reproduction
- **Location**: `tests/gates/gate4_historical/`
- **Test**: Reproduce 30-day-old run → exact results
- **Contract**: Long-term reproducibility

## Test Fixtures

### Canonical Event Samples

#### Minimal Fixtures
- **File**: `tests/fixtures/canonical/minimal/`
- **Purpose**: Smallest valid inputs
- **Examples**:
  - Single alert
  - Single candle
  - Minimal RunSpec

#### Normal Fixtures
- **File**: `tests/fixtures/canonical/normal/`
- **Purpose**: Typical use case inputs
- **Examples**:
  - 100 alerts, 1 month of candles
  - Standard RunSpec with all pipelines
  - Typical feature/signal/execution configs

#### Maximal Fixtures
- **File**: `tests/fixtures/canonical/maximal/`
- **Purpose**: Large inputs to catch performance issues
- **Examples**:
  - 10K alerts, 1 year of candles
  - Complex RunSpec with many plugins
  - Large feature sets

### Duplicate and Out-of-Order Fixtures

#### Duplicate Fixtures
- **File**: `tests/fixtures/duplicates/`
- **Purpose**: Test idempotency
- **Examples**:
  - Alerts with duplicate IDs
  - Signals with duplicate keys
  - Events with duplicate timestamps

#### Out-of-Order Fixtures
- **File**: `tests/fixtures/out_of_order/`
- **Purpose**: Test ordering invariance
- **Examples**:
  - Shuffled alerts
  - Shuffled events
  - Non-chronological inputs

### Corrupt/Missing Field Fixtures

#### Invalid Fixtures
- **File**: `tests/fixtures/invalid/`
- **Purpose**: Test validation failures
- **Examples**:
  - Missing required fields
  - Invalid types
  - Out-of-range values
  - **Contract**: Should fail validation cleanly

### Seeded Generators

#### Deterministic Generators
- **File**: `tests/fixtures/generators.py`
- **Purpose**: Generate test data with fixed seeds
- **Examples**:
  - `generate_alerts(seed, count)` → deterministic alerts
  - `generate_candles(seed, token, days)` → deterministic candles
  - `generate_runspec(seed)` → deterministic RunSpec

## Determinism Strategy

### Seeds
- **RunSpec seed**: Fixed seed in RunSpec for deterministic execution
- **Test seed**: Fixed seed for test data generation
- **Random seed**: Only used for seeded randomness (e.g., fill model)

### Golden Files
- **Location**: `tests/golden/outputs/`
- **Format**: JSON snapshots, Parquet files
- **Examples**:
  - `summary.json` snapshots
  - `artifacts.json` snapshots
  - Fingerprint files

### Canonical JSON
- **Strategy**: Sort keys, normalize floats, consistent formatting
- **Tools**: `json.dumps(..., sort_keys=True)` or custom serializer
- **Purpose**: Enable diffing of JSON outputs

### Stable Serialization
- **Parquet**: Use consistent schema, column order, compression
- **JSON**: Sort keys, consistent float formatting
- **CSV**: Consistent column order, formatting

## What is NOT Tested (and Why)

### External Dependencies
- **Not Tested**: ClickHouse/DuckDB availability, network connectivity
- **Why**: Out of scope; use mocks/stubs in tests
- **Mitigation**: Integration tests use test databases

### Performance Benchmarks
- **Not Tested**: Absolute performance (seconds, memory)
- **Why**: Performance tests are separate from contract tests
- **Mitigation**: Performance tests in `tests/performance/`

### UI/CLI Interaction
- **Not Tested**: Interactive CLI prompts, TUI rendering
- **Why**: Focus on contracts, not UX
- **Mitigation**: CLI tests in `tests/cli/` (separate from contract tests)

### Plugin Implementation Details
- **Not Tested**: Internal plugin logic (unless it violates contracts)
- **Why**: Plugins are user code; we test plugin boundaries
- **Mitigation**: Plugin tests verify contract compliance

## Test Execution

### Python Tests (pytest)
```bash
# Run all tests
pytest

# Run by category
pytest tests/unit/
pytest tests/integration/
pytest tests/property/
pytest tests/gates/

# Run with coverage
pytest --cov=. --cov-report=html

# Run specific test
pytest tests/unit/test_determinism.py::test_same_input_same_output
```

### TypeScript Tests (vitest)
```bash
# Run all tests
npm test

# Run with coverage
npm test -- --coverage

# Run specific test
npm test -- tests/unit/determinism.test.ts
```

### Continuous Integration
- Run all tests on PR
- Run gate criteria tests on main branch
- Fail on contract violations
- Generate coverage reports

## Test Data Management

### Fixture Storage
- **Location**: `tests/fixtures/`
- **Format**: Parquet files, JSON files, Python generators
- **Versioning**: Fixtures are versioned with schemas

### Golden File Updates
- **Process**: Manual review required for golden file updates
- **Rationale**: Golden files are contracts; changes must be intentional
- **Tool**: `pytest --update-golden` (custom command)

### Test Isolation
- **Principle**: Tests must be independent, no shared state
- **Implementation**: Each test creates its own fixtures
- **Cleanup**: Tests clean up after themselves (temp files, DB connections)

## Success Criteria

### Coverage Targets
- **Unit Tests**: >80% coverage for core modules
- **Integration Tests**: >70% coverage for adapters
- **Property Tests**: Cover all contract properties
- **Gate Tests**: 100% pass rate

### Contract Enforcement
- **All contracts**: Enforced by at least one test AND one static rule
- **Determinism**: All golden tests pass
- **Idempotency**: All property tests pass
- **Boundaries**: All ESLint rules pass

## Future Enhancements

### Mutation Testing
- **Purpose**: Verify test quality
- **Tool**: mutmut (Python), Stryker (TypeScript)
- **Status**: Future consideration

### Fuzzing
- **Purpose**: Find edge cases in validation
- **Tool**: Hypothesis (Python), fast-check (TypeScript)
- **Status**: Future consideration

### Performance Regression Tests
- **Purpose**: Catch performance regressions
- **Tool**: pytest-benchmark
- **Status**: Separate from contract tests

