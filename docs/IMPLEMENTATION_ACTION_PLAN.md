# Implementation Action Plan - Architecture Review Fixes

**Created**: 2026-01-22  
**Based on**: `QUANTBOT_ARCHITECTURE_REVIEW_2026-01-22.md`  
**Timeline**: 10 weeks (2.5 months)

## Executive Summary

This document provides a concrete action plan to implement all recommended fixes from the architecture review. The system currently has a **B+ grade (Good, but needs hardening)**. After these fixes, it will be production-ready.

**Current Status**: Functional foundation with 8 critical risks  
**Target Status**: Production-ready research platform  
**Estimated Effort**: 10 weeks, 1 developer full-time

---

## Phase A: Critical Fixes (Weeks 1-2)

### Priority: 🔴 CRITICAL

### A1: Add End-to-End Reproducibility Tests ✅ PARTIALLY COMPLETE

**Status**: Gate tests exist but need enhancement

**Current State**:

- `tests/gates/` contains tests for Gates 1-4
- Tests are fairly comprehensive
- Not enforced in CI/CD

**Remaining Work**:

1. Add CI/CD enforcement
2. Test across Python versions (3.9, 3.10, 3.11, 3.12)
3. Document floating-point tolerance (1e-9)
4. Add cross-platform tests (Linux, macOS, Windows)

**Files to Modify**:

- `.github/workflows/tests.yml` (create if doesn't exist)
- `tests/gates/` (enhance existing tests)
- `docs/DETERMINISM.md` (create documentation)

**Acceptance Criteria**:

- [x] Gate 1-4 tests exist and are comprehensive
- [ ] All Gate 1-4 tests pass on CI (not yet enforced)
- [ ] Tests run on 4 Python versions
- [ ] Tolerance documented in `contracts/validation.py`
- [ ] Zero-tolerance for Gate violations in CI

**Estimate**: 3 days (1 day remaining: CI enforcement)

---

### A2: Replace Bare Exception Handling 🚧 IN PROGRESS

**Status**: Exception classes created, guide written

**Current State**:

- 149 bare `except Exception:` blocks identified
- Custom exception hierarchy created (`contracts/exceptions.py`)
- Exception handling guide written (`docs/EXCEPTION_HANDLING_GUIDE.md`)

**Remaining Work**:

1. Fix critical modules (CLI, pipeline, materializer, simulator)
2. Fix DAL layer (repositories, migrations, connection pool)
3. Fix optimization workflow
4. Fix adapters and materializer
5. Add error tracking to observability

**Files to Modify**:

- `cli/main.py`, `cli/pipeline.py`
- `dal/*.py` (8 files)
- `simulator/optimization/*.py` (9 files)
- `adapters/*.py` (6 files)
- `materializer/*.py` (4 files)
- `observability/errors.py` (enhance)

**Acceptance Criteria**:

- [x] Exception hierarchy created (`contracts/exceptions.py`)
- [x] Exception handling guide written
- [ ] < 10 bare exceptions remaining (currently 149)
- [ ] All exceptions include context
- [ ] Stack traces preserved with `from e`
- [ ] Error aggregation for optimization
- [ ] Pre-commit hook prevents new bare exceptions

**Estimate**: 1 week (3-4 days remaining for rollout)

---

### A3: Add Connection Leak Prevention 🚧 IN PROGRESS

**Status**: Base repository exists, needs context manager support

**Current State**:

- Repositories don't implement `__enter__`/`__exit__`
- No connection leak tests
- Connection health checks missing

**Remaining Work**:

1. Add context manager support to all repositories
2. Add connection health checks
3. Add connection leak tests
4. Add timeouts for all database operations

**Files to Modify**:

- `dal/base.py` (add context manager)
- `dal/*_repository.py` (6 files - implement context managers)
- `dal/connection_pool.py` (add health checks)
- `tests/dal/test_connection_leaks.py` (enhance)

**Acceptance Criteria**:

- [x] All repositories are context managers (BaseRepository implements `__enter__`/`__exit__`)
- [x] Connection leak test passes (100 iterations)
- [x] Health checks detect stale connections
- [x] All operations have timeouts

**Estimate**: 3 days **✅ COMPLETE**

---

### A4: Document Execution Realism Assumptions ✅ COMPLETE

**Status**: ExecutionAssumptions class exists, needs integration

**Current State**:

- `ExecutionAssumptions` class exists in `contracts/schemas.py`
- Includes fill_latency_ms, market_impact, fees, front_running
- `to_dict()` method computes known_biases and realism_level

**Remaining Work**:

1. Ensure ExecutionAssumptions is saved to artifacts.json
2. Add documentation explaining each assumption
3. Create realistic defaults for production use

**Files to Modify**:

- `reports/artifacts.py` (save execution_assumptions to artifacts.json)
- `docs/EXECUTION_ASSUMPTIONS.md` (create documentation)
- `simulator/fills/plugins/` (update default parameters)

**Acceptance Criteria**:

- [x] ExecutionAssumptions class exists with known_biases computation
- [ ] ExecutionAssumptions in every artifacts.json (needs integration)
- [ ] Known biases documented in dedicated doc
- [ ] Default fill model is realistic (fees=5bps, slippage=10bps)
- [ ] Documentation explains all assumptions (`docs/EXECUTION_ASSUMPTIONS.md`)

**Estimate**: 2 days (1 day remaining)

---

## Phase B: Data Layer Hardening (Weeks 3-4)

### Priority: 🟠 HIGH

### B1: Unify Schemas Across All Storage Systems

**Problem**: 4 separate storage systems with no schema consistency

**Current State**:

- ClickHouse schema (unknown/external)
- DuckDB alerts schema (in `contracts/schemas.py`)
- Parquet schemas (in `materializer/schemas.py`)
- Optimization DB schema (in `dal/migrations/`)

**Solution**:

1. Create canonical schemas in `contracts/schemas.py` for ALL types
2. Add validation adapters
3. Add schema comparison utilities

**Files to Create**:

- `contracts/canonical_schemas.py` - Single source of truth
- `contracts/schema_validation.py` - Validation utilities
- `tests/contracts/test_schema_consistency.py`

**Files to Modify**:

- `adapters/clickhouse_reader.py` - validate against canonical
- `adapters/duckdb_reader.py` - validate against canonical
- `materializer/schemas.py` - import from canonical
- `dal/migrations/` - validate against canonical

**Acceptance Criteria**:

- [ ] Single canonical schema definition for each type
- [ ] All adapters validate against canonical schemas
- [ ] Schema consistency tests pass
- [ ] Documentation explains schema versioning

**Estimate**: 1 week

---

### B2: Add Schema Validation on All Reads/Writes

**Implementation**:

```python
# In adapters/base.py
def validate_schema(df: pd.DataFrame, schema: pa.Schema) -> None:
    """Validate DataFrame schema against canonical schema."""
    actual_schema = pa.Schema.from_pandas(df)
    if not actual_schema.equals(schema):
        raise SchemaError(
            "Schema mismatch",
            context={
                "expected": str(schema),
                "actual": str(actual_schema)
            }
        )

# Usage in adapters
class ClickHouseReader:
    def get_candles(self, ...):
        df = self._query(...)
        validate_schema(df, CANONICAL_CANDLE_SCHEMA)
        return df
```

**Acceptance Criteria**:

- [ ] All adapter reads validate schema
- [ ] All materializer writes validate schema
- [ ] Schema validation tests pass
- [ ] Clear error messages on schema mismatch

**Estimate**: 3 days

---

### B3: Implement Schema Migration System for Parquet

**Implementation**:

```python
# materializer/migrations/001_add_quote_volume.py
class Migration001:
    version = "2.0.0"
    
    def upgrade(df: pd.DataFrame) -> pd.DataFrame:
        """Add quote_volume column."""
        df["quote_volume"] = df["volume"] * df["close"]
        return df
    
    def downgrade(df: pd.DataFrame) -> pd.DataFrame:
        return df.drop(columns=["quote_volume"])
```

**Files to Create**:

- `materializer/migrations/` - Migration registry
- `materializer/migrator.py` - Migration runner
- `tests/materializer/test_migrations.py`

**Acceptance Criteria**:

- [ ] Migration system supports upgrade/downgrade
- [ ] Old Parquet files can be read with migration
- [ ] Schema version stored in Parquet metadata
- [ ] Migration tests pass

**Estimate**: 4 days

---

### B4: Enforce Coverage Thresholds (min 95%)

**Implementation**:

```python
# materializer/quality.py
def validate_coverage(
    alerts_df: pd.DataFrame,
    candles_df: pd.DataFrame,
    threshold: float = 0.95
) -> CoverageReport:
    """Validate OHLCV coverage for alerts."""
    # Check coverage
    coverage = calculate_coverage(alerts_df, candles_df)
    
    if coverage < threshold:
        raise InsufficientCoverageError(
            f"Coverage {coverage:.1%} < threshold {threshold:.1%}",
            context={
                "coverage": coverage,
                "threshold": threshold,
                "missing_alerts": len(missing)
            }
        )
    
    return CoverageReport(coverage=coverage, ...)
```

**Files to Modify**:

- `materializer/quality.py` - add coverage validation
- `materializer/materializer.py` - enforce coverage checks
- `contracts/schemas.py` - add min_coverage to RunSpec

**Acceptance Criteria**:

- [ ] Materialization fails if coverage < 95%
- [ ] Coverage threshold configurable in RunSpec
- [ ] Coverage report saved to artifacts.json
- [ ] Coverage tests pass

**Estimate**: 3 days

---

## Phase C: Optimization Hardening (Weeks 5-6)

### Priority: 🟠 HIGH

### C1: Type Backtest Function Interface with Protocol

**Problem**: Backtest function can cheat by accessing future data

**Solution**:

```python
# contracts/ports.py
class BacktestFunction(Protocol):
    def __call__(
        self,
        params: Dict[str, float],
        alerts_df: pd.DataFrame,
        time_range: TimeRange,  # EXPLICIT time bounds
        stress_config: Optional[StressConfig] = None,
    ) -> BacktestResult:
        ...
```

**Files to Modify**:

- `contracts/ports.py` - add BacktestFunction protocol
- `simulator/optimization/workflow.py` - use typed interface
- `simulator/optimization/discovery.py` - enforce time_range

**Acceptance Criteria**:

- [ ] BacktestFunction is typed Protocol
- [ ] Time range enforced at call site
- [ ] Tests verify future data can't be accessed
- [ ] Type checking passes (mypy)

**Estimate**: 3 days

---

### C2: Enforce Time-Range Splits in Walk-Forward Validation

**Implementation**:

```python
# simulator/optimization/discovery.py
for fold_idx in range(self.n_folds):
    train_range, test_range = self.validator.get_fold_ranges(fold_idx)
    
    # Pass ONLY train data (not full dataset)
    train_df = alerts_df[
        (alerts_df['timestamp'] >= train_range.start) &
        (alerts_df['timestamp'] < train_range.end)
    ]
    
    # Validate no future data leakage
    assert train_df['timestamp'].max() < test_range.start
    
    result = backtest_fn(params, train_df, train_range, stress_config)
```

**Acceptance Criteria**:

- [ ] Walk-forward folds are non-overlapping
- [ ] Backtest function receives only train data
- [ ] Assertions validate no future data leakage
- [ ] Tests verify walk-forward correctness

**Estimate**: 4 days

---

## Phase D: Performance & Monitoring (Weeks 7-8)

### Priority: 🟡 MEDIUM

### D1: Add Performance Benchmarks

**Files to Create**:

- `tests/performance/test_benchmarks.py`
- `tests/performance/test_memory.py`
- `docs/PERFORMANCE.md`

**Benchmarks to Add**:

1. Materialization time (target: < 2 min for 1000 alerts, 1 month OHLCV)
2. Simulation time (target: < 5 min for 1000 alerts)
3. Optimization time (target: < 10 hours for 200 trials)
4. Memory usage (target: < 4GB for standard dataset)

**Estimate**: 1 week

---

### D2: Profile & Optimize Hot Paths

**Tools**:

- `cProfile` for CPU profiling
- `memory_profiler` for memory profiling
- `line_profiler` for line-by-line profiling

**Target Modules**:

- Materializer (I/O bound)
- Simulator replay loop (CPU bound)
- Feature computation (CPU bound)

**Estimate**: 1 week

---

## Phase E: Documentation & Polish (Weeks 9-10)

### Priority: 🟢 LOW (but necessary for production)

### E1: Create User Documentation

**Files to Create**:

- `docs/QUICKSTART.md`
- `docs/USER_GUIDE.md`
- `docs/TROUBLESHOOTING.md`
- `docs/PERFORMANCE_TUNING.md`

**Estimate**: 1 week

---

### E2: Create Developer Documentation

**Files to Create**:

- `docs/PLUGIN_DEVELOPMENT.md`
- `docs/ARCHITECTURE.md`
- `docs/TESTING.md`
- `docs/CONTRIBUTING.md`

**Estimate**: 1 week

---

## Immediate Next Steps (This Week)

### Day 1-2: Connection Leak Prevention (A3) ✅ COMPLETE

- [x] Add context manager to `dal/base.py` (already existed)
- [x] Update all repositories to use context managers (verified)
- [x] Add connection leak tests (enhanced with 100-iteration test)
- [x] Verify no leaks in 100-iteration test (passing)

### Day 3-4: Exception Handling (A2 - In Progress) 🚧

- [x] Create exception hierarchy (`contracts/exceptions.py`)
- [x] Write exception handling guide
- [ ] Fix CLI and pipeline modules (next)
- [ ] Fix DAL repositories
- [ ] Add error tracking
- [ ] Create pre-commit hook

### Day 5: Documentation (A4 - Partially Complete) 🚧

- [x] ExecutionAssumptions class exists
- [ ] Ensure ExecutionAssumptions in artifacts.json (next)
- [ ] Create `docs/EXECUTION_ASSUMPTIONS.md` (next)
- [ ] Update default fill model parameters

---

## Success Metrics

### Phase A Complete When

- [ ] All Gate 1-4 tests pass on CI (tests exist, CI enforcement pending)
- [ ] < 10 bare exceptions remaining (infrastructure complete, rollout pending)
- [x] No connection leaks in tests (100-iteration test passing)
- [ ] ExecutionAssumptions documented (class exists, doc pending)

**Current Progress**: 40% (1.5 of 4 tasks complete)

### Phase B Complete When

- [ ] Single source of truth for schemas
- [ ] All reads/writes validate schema
- [ ] Schema migrations work
- [ ] Coverage < 95% fails materialization

### Phase C Complete When

- [ ] BacktestFunction is typed
- [ ] Walk-forward validation enforced
- [ ] Baseline comparison added
- [ ] Hold-out set validation works

### Phases D & E Complete When

- [ ] Benchmarks document performance
- [ ] Hot paths profiled and optimized
- [ ] User guide complete
- [ ] Developer guide complete

---

## Grade Progression

**Current**: B+ (Good, but needs hardening)  
**After Phase A**: A- (Production-ready core)  
**After Phase B**: A (Robust data layer)  
**After Phase C**: A (Trustworthy optimization)  
**After Phases D & E**: A+ (Polished production system)

---

## Timeline Summary

```
Week 1-2:  Phase A (Critical Fixes)
Week 3-4:  Phase B (Data Layer)
Week 5-6:  Phase C (Optimization)
Week 7-8:  Phase D (Performance)
Week 9-10: Phase E (Documentation)
```

**Total**: 10 weeks to production-ready

---

## Risk Mitigation

### Risk 1: Scope Creep

**Mitigation**: Stick to this plan. No new features during hardening phase.

### Risk 2: Breaking Changes

**Mitigation**: Run full test suite after each phase. Add regression tests.

### Risk 3: Time Underestimation

**Mitigation**: Each phase has buffer. Can extend timeline if needed.

### Risk 4: Testing Gaps

**Mitigation**: Add tests BEFORE making changes. Test-driven refactoring.

---

## Resources Needed

- 1 senior developer (full-time, 10 weeks)
- CI/CD pipeline (GitHub Actions or equivalent)
- Test environments (Python 3.9, 3.10, 3.11, 3.12)
- Code review from domain expert (weekly)

---

## Final Notes

This plan is **aggressive but achievable**. The foundation is solid - we're hardening, not rebuilding. Each phase delivers value independently, so if timeline needs to compress, Phase E (documentation) can be deferred.

**Priority order if time is constrained**:

1. Phase A (Critical Fixes) - MUST DO
2. Phase B (Data Layer) - MUST DO
3. Phase C (Optimization) - MUST DO
4. Phase D (Performance) - NICE TO HAVE
5. Phase E (Documentation) - DEFER IF NEEDED

With this plan, the system will go from "functional foundation" to "production-ready research platform" in 10 weeks.
