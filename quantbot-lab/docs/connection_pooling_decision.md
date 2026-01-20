# Connection Pooling Decision

**Date**: 2024  
**Status**: Removed Stub Implementation

## Decision

Removed the `ConnectionPool` stub class from `adapters/base.py` because:

1. **ClickHouse Client**: The `clickhouse-connect` library manages its own connection pooling internally
2. **DuckDB**: File-based connections don't benefit from pooling (single connection per process)
3. **Simplicity**: Connection management is handled by the underlying libraries

## Rationale

### ClickHouse

The `clickhouse-connect` client (`clickhouse_connect.get_client()`) already implements connection pooling:
- Reuses HTTP connections
- Manages connection lifecycle
- Thread-safe for concurrent queries

**Evidence**: [clickhouse-connect documentation](https://clickhouse.com/docs/en/integrations/python)

### DuckDB

DuckDB connections are lightweight and file-based:
- Single connection per database file
- No benefit from pooling
- Context manager pattern sufficient

### Implementation

Current implementation uses:
- **ClickHouse**: Single client instance per `ClickHouseReader`, reused across calls
- **DuckDB**: Single connection per `DuckDBReader`, reused across calls
- **Context Managers**: Proper cleanup via `__enter__`/`__exit__`

## Alternative Considered

We could implement a custom connection pool, but:
- ❌ Adds complexity
- ❌ Duplicates library functionality
- ❌ No measurable performance benefit
- ❌ Harder to maintain

## Recommendation

✅ **Current approach is correct**: Let libraries handle connection management.

## Future Work

If we add adapters for databases that don't have built-in pooling (e.g., PostgreSQL via psycopg2), we can:
1. Use library-specific pooling (e.g., `psycopg2.pool`)
2. Or implement a generic `ConnectionPool` at that time

## Testing

Connection reuse is tested via:
- Unit tests verify same client/connection instance reused
- Integration tests (when added) will verify performance under load

