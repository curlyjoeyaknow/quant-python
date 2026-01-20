# Phase 1 Critical Fixes

## Fix 1: SQL Injection Prevention in ClickHouseReader

**File**: `adapters/clickhouse_reader.py`  
**Line**: 92  
**Issue**: Table name constructed from user input without validation

**Current Code**:
```python
table_name = f"candles_{interval}"  # UNSAFE
```

**Fix**:
```python
# Add at top of file
VALID_INTERVALS = {"1m", "5m", "15m", "1h", "4h", "1d"}

# In get_candles method:
if interval not in VALID_INTERVALS:
    raise ValueError(f"Invalid interval: {interval}. Must be one of {VALID_INTERVALS}")
table_name = f"candles_{interval}"  # Now safe - validated
```

---

## Fix 2: Deterministic Token Iteration

**File**: `adapters/clickhouse_reader.py`  
**Line**: 158  
**Issue**: Non-deterministic iteration order

**Current Code**:
```python
for token in tokens:
```

**Fix**:
```python
# Sort tokens for deterministic iteration
for token in sorted(tokens):
```

---

## Fix 3: Interval Parameter in Coverage Check

**File**: `adapters/clickhouse_reader.py`  
**Line**: 170-175  
**Issue**: Hardcoded 5m interval

**Current Code**:
```python
def check_data_coverage(
    self,
    tokens: List[str],
    from_time: datetime,
    to_time: datetime,
) -> CoverageReport:
```

**Fix**:
```python
def check_data_coverage(
    self,
    tokens: List[str],
    from_time: datetime,
    to_time: datetime,
    interval: str = "5m",  # Add parameter
) -> CoverageReport:
    # Then use interval parameter instead of hardcoded "5m"
    df = self.get_candles(token, from_time, to_time, interval=interval)
```

---

## Fix 4: Proper Logging

**File**: `adapters/clickhouse_reader.py`  
**Line**: 164  
**Issue**: Uses `print()` instead of logger

**Current Code**:
```python
print(f"Warning: Failed to load candles for {token}: {e}")
```

**Fix**:
```python
import logging

logger = logging.getLogger(__name__)

# In get_candle_range:
logger.warning(f"Failed to load candles for {token}: {e}")
```

---

## Fix 5: Safer Query Construction in DuckDBReader

**File**: `adapters/duckdb_reader.py`  
**Line**: 110-111  
**Issue**: WHERE clause uses f-string

**Current Code**:
```python
where_clause = " AND ".join(conditions) if conditions else "1=1"
query = f"SELECT * FROM alerts WHERE {where_clause} ORDER BY alert_timestamp ASC"
```

**Fix**:
```python
# Build query with parameterized conditions
if conditions:
    where_clause = " AND ".join(conditions)
    query = f"SELECT * FROM alerts WHERE {where_clause} ORDER BY alert_timestamp ASC"
else:
    query = "SELECT * FROM alerts ORDER BY alert_timestamp ASC"
    params = []

# Execute with parameters
if params:
    result = self._connection.execute(query, params).fetchdf()
else:
    result = self._connection.execute(query).fetchdf()
```

**Note**: This is safer but still uses f-string for WHERE clause. For maximum safety, consider using DuckDB's query builder or more sophisticated parameterization.

---

## Fix 6: Connection Pooling (Optional but Recommended)

**File**: `adapters/clickhouse_reader.py` and `adapters/duckdb_reader.py`  
**Issue**: No connection pooling

**Fix**: Either:
1. Use existing `ConnectionPool` class (complete implementation)
2. Use connection reuse pattern
3. Document that pooling is handled by client library

---

## Implementation Priority

1. **CRITICAL**: Fix 1 (SQL injection) - Must do immediately
2. **HIGH**: Fix 2 (Determinism) - Required for contract compliance
3. **MEDIUM**: Fix 3, 4, 5 - Should do before Phase 1 completion
4. **LOW**: Fix 6 - Nice to have

