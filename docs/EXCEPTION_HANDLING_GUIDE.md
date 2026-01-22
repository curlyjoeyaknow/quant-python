# Exception Handling Guide

**Status**: Implementation Guide  
**Created**: 2026-01-22  
**Priority**: Critical (Phase A-2)

## Problem Statement

The codebase contains **149 bare `except Exception:` blocks** that:

1. Catch `KeyboardInterrupt` and `SystemExit` (user can't cancel)
2. Swallow `MemoryError` and `RecursionError` (hides critical bugs)
3. Lose error context (makes debugging impossible)
4. Prevent proper error propagation

## Solution: Structured Exception Hierarchy

### Exception Classes Created

See `contracts/exceptions.py` for the complete hierarchy:

```
QuantBotError (base)
├── DataLayerError
│   ├── ConnectionError
│   ├── SchemaError
│   ├── CoverageError
│   │   └── InsufficientCoverageError
├── MaterializationError
│   └── FingerprintMismatchError
├── PluginError
│   ├── PluginNotFoundError
│   ├── PluginExecutionError
│   └── NonDeterministicPluginError
├── SimulationError
│   ├── ExecutionError
│   └── PositionError
├── OptimizationError
│   ├── TrialExecutionError
│   ├── GateFailureError
│   ├── ClusteringError
│   └── ValidationError
├── ContractError
│   ├── RunSpecError
│   └── ReproductionError
├── ConfigError
│   └── InvalidParameterError
└── FileOperationError
    ├── ParquetReadError
    └── ParquetWriteError
```

## Replacement Patterns

### Pattern 1: Connection Cleanup

❌ **Before**:
```python
try:
    client.close()
except Exception as e:
    logger.warning(f"Error closing connection: {e}")
```

✅ **After**:
```python
try:
    client.close()
except (OSError, RuntimeError) as e:
    logger.warning(f"Error closing connection: {e}")
```

**Rationale**: Only catch expected I/O errors during cleanup.

### Pattern 2: Schema Creation

❌ **Before**:
```python
try:
    self._client.execute(schema_sql)
    logger.debug("Schema ensured")
except Exception as e:
    logger.error(f"Failed to ensure schema: {e}")
    raise
```

✅ **After**:
```python
from contracts.exceptions import SchemaError

try:
    self._client.execute(schema_sql)
    logger.debug("Schema ensured")
except (RuntimeError, ValueError) as e:
    logger.error(f"Failed to ensure schema: {e}", exc_info=True)
    raise SchemaError(
        "Failed to create database schema",
        context={"database": self.db_path}
    ) from e
```

**Rationale**: Use structured exceptions with context, add stack trace.

### Pattern 3: Deserialization

❌ **Before**:
```python
try:
    return RunSpec(**run_data.get("run_spec", {}))
except Exception as e:
    logger.error(f"Failed to deserialize RunSpec: {e}")
    return None
```

✅ **After**:
```python
from contracts.exceptions import RunSpecError
from pydantic import ValidationError

try:
    return RunSpec(**run_data.get("run_spec", {}))
except (ValidationError, KeyError, TypeError) as e:
    logger.error(f"Failed to deserialize RunSpec: {e}", exc_info=True)
    raise RunSpecError(
        "Invalid RunSpec data",
        context={"run_id": run_data.get("run_id")}
    ) from e
```

**Rationale**: Be specific about expected errors, fail fast instead of returning None.

### Pattern 4: Trial Execution (Optimization)

❌ **Before**:
```python
for trial_idx in range(self.n_trials):
    try:
        result = self._run_trial(params, alerts_df)
    except Exception as e:
        logger.error(f"Trial {trial_idx} failed: {e}")
        continue  # Silently skip
```

✅ **After**:
```python
from contracts.exceptions import TrialExecutionError

for trial_idx in range(self.n_trials):
    try:
        result = self._run_trial(params, alerts_df)
    except (ValueError, RuntimeError, MemoryError) as e:
        logger.error(
            f"Trial {trial_idx} failed: {e}",
            exc_info=True,
            extra={"trial_idx": trial_idx, "params": params}
        )
        self.error_tracker.add_error(
            TrialExecutionError(
                f"Trial {trial_idx} execution failed",
                context={"trial_idx": trial_idx, "params": params}
            )
        )
        if isinstance(e, MemoryError):
            # Memory errors should abort entire run
            raise
        continue  # Only continue for expected errors
```

**Rationale**: Track errors, fail fast on critical errors, continue only for expected failures.

### Pattern 5: Plugin Execution

❌ **Before**:
```python
try:
    result = plugin.compute(data, params)
except Exception as e:
    logger.error(f"Plugin {plugin.name} failed: {e}")
    return default_value
```

✅ **After**:
```python
from contracts.exceptions import PluginExecutionError

try:
    result = plugin.compute(data, params)
except (ValueError, KeyError, IndexError) as e:
    logger.error(
        f"Plugin {plugin.name} failed: {e}",
        exc_info=True,
        extra={"plugin": plugin.name, "params": params}
    )
    raise PluginExecutionError(
        f"Plugin {plugin.name} execution failed",
        context={"plugin": plugin.name, "params": params}
    ) from e
```

**Rationale**: Don't silently return defaults - plugins should fail fast.

## Implementation Plan

### Phase 1: Critical Modules (Week 1)

Priority files (handle user-facing operations):

1. `cli/main.py` - CLI entry point
2. `cli/pipeline.py` - Pipeline orchestrator
3. `materializer/materializer.py` - Data materialization
4. `simulator/replay.py` - Simulation engine

**Tasks**:
- Replace bare exceptions with specific catches
- Add structured exceptions
- Add error tracking
- Test error propagation

### Phase 2: Data Layer (Week 1)

Files in `dal/`:

1. `trials_repository.py`
2. `runs_repository.py`
3. `results_repository.py`
4. `alerts_repository.py`
5. `candles_repository.py`
6. `connection_pool.py`
7. `migrations.py`

**Tasks**:
- Use `ConnectionError` for connection failures
- Use `SchemaError` for schema issues
- Add retry logic for transient errors
- Make repositories context managers

### Phase 3: Optimization (Week 2)

Files in `simulator/optimization/`:

1. `workflow.py`
2. `discovery.py`
3. `clustering.py`
4. `stress_validation.py`
5. `champion_selection.py`

**Tasks**:
- Use `TrialExecutionError` for trial failures
- Use `ClusteringError` for clustering failures
- Track errors without aborting workflow
- Add error aggregation

### Phase 4: Adapters & Materializer (Week 2)

Files in `adapters/` and `materializer/`:

1. `clickhouse_reader.py`
2. `duckdb_reader.py`
3. `materializer.py`
4. `fingerprints.py`

**Tasks**:
- Use `CoverageError` for coverage issues
- Use `MaterializationError` for materialization failures
- Add data validation
- Fail fast on schema mismatches

### Phase 5: Plugins & Simulator (Week 3)

Files in `simulator/`, `features/`, `signals/`:

1. Plugin executors
2. Execution policies
3. Fill models
4. Signal generators

**Tasks**:
- Use `PluginExecutionError` for plugin failures
- Use `SimulationError` for simulation failures
- Add plugin validation
- Test error propagation

## Testing Strategy

### Unit Tests

For each module:

1. Test expected exceptions are raised
2. Test error context is preserved
3. Test error messages are actionable
4. Test stack traces are included

Example:

```python
def test_schema_error_raised():
    """Test that SchemaError is raised with context."""
    repo = TrialsRepository()
    
    with pytest.raises(SchemaError) as exc_info:
        repo._ensure_schema()  # Simulate failure
    
    assert "database" in exc_info.value.context
    assert exc_info.value.__cause__ is not None  # Original error preserved
```

### Integration Tests

Test error propagation:

1. Trigger error in plugin → verify caught at executor level
2. Trigger connection error → verify graceful degradation
3. Trigger memory error → verify abort behavior

## Monitoring & Observability

### Error Tracking

Add to `observability/errors.py`:

```python
class ErrorTracker:
    """Track errors during execution."""
    
    def __init__(self):
        self.errors: List[QuantBotError] = []
    
    def add_error(self, error: QuantBotError) -> None:
        """Add error to tracker."""
        self.errors.append(error)
    
    def get_summary(self) -> Dict[str, Any]:
        """Get error summary."""
        return {
            "total_errors": len(self.errors),
            "by_type": self._count_by_type(),
            "critical_errors": self._count_critical(),
        }
```

### Logging

Use structured logging with context:

```python
logger.error(
    "Trial execution failed",
    exc_info=True,  # Include stack trace
    extra={
        "trial_idx": trial_idx,
        "params": params,
        "error_type": type(e).__name__,
    }
)
```

## Success Criteria

1. ✅ No bare `except Exception:` in critical paths
2. ✅ All exceptions include context
3. ✅ Stack traces preserved with `from e`
4. ✅ Error aggregation for optimization workflows
5. ✅ Tests validate error handling
6. ✅ CI enforces no new bare exceptions

## Tools & Automation

### Pre-commit Hook

```bash
#!/bin/bash
# .git/hooks/pre-commit

# Check for bare exceptions
if git diff --cached --name-only | grep '\.py$' | xargs grep -n "except Exception:" > /dev/null; then
    echo "ERROR: Bare 'except Exception:' found. Use specific exceptions."
    exit 1
fi
```

### CI Check

```yaml
# .github/workflows/lint.yml
- name: Check for bare exceptions
  run: |
    if grep -r "except Exception:" --include="*.py" quantbot-lab/; then
      echo "ERROR: Bare exceptions found"
      exit 1
    fi
```

## References

- Python Exception Hierarchy: https://docs.python.org/3/library/exceptions.html
- Error Handling Best Practices: https://realpython.com/python-exceptions/
- Structured Exceptions: `contracts/exceptions.py`

