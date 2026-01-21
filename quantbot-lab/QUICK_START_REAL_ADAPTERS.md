# Quick Start: Using Real ClickHouse Adapters

**Date**: January 20, 2026  
**Configuration**: Your ClickHouse Setup

---

## Your Configuration

Based on your environment variables:

```bash
CLICKHOUSE_HOST=localhost
CLICKHOUSE_PORT=18123          # Native port
CLICKHOUSE_HTTP_PORT=19000     # HTTP port (used by clickhouse-connect)
CLICKHOUSE_USERNAME=quantbot_app
CLICKHOUSE_PASSWORD=009955989009P
DUCKDB_PATH=data/alerts.duckdb
```

---

## Setup Instructions

### 1. Set Environment Variables

```bash
export CLICKHOUSE_HOST=localhost
export CLICKHOUSE_HTTP_PORT=19000
export CLICKHOUSE_USERNAME=quantbot_app
export CLICKHOUSE_PASSWORD=009955989009P
export CLICKHOUSE_DATABASE=quantbot  # Adjust if different
export DUCKDB_PATH=data/alerts.duckdb
```

**Note**: The system uses `CLICKHOUSE_HTTP_PORT` (19000) for the connection, not `CLICKHOUSE_PORT` (18123).

### 2. Run a Backtest

```bash
python -m cli.main run \
    --from 2024-01-01 \
    --to 2024-01-31 \
    --universe-mints token1,token2 \
    --seed 42
```

### 3. Verify Connection

The logs should show:

```
INFO - Connecting to adapters...
INFO - Connecting to ClickHouse: localhost:19000/quantbot
INFO - Fetched X candles from ClickHouse
```

---

## Complete Example

```bash
# Set all environment variables
export CLICKHOUSE_HOST=localhost
export CLICKHOUSE_HTTP_PORT=19000
export CLICKHOUSE_USERNAME=quantbot_app
export CLICKHOUSE_PASSWORD=009955989009P
export CLICKHOUSE_DATABASE=quantbot
export DUCKDB_PATH=data/alerts.duckdb

# Run backtest
python -m cli.main run \
    --from 2024-01-01 \
    --to 2024-01-31 \
    --universe-mints "token1,token2" \
    --universe-callers "my_caller" \
    --seed 42 \
    --output-dir runs
```

---

## Troubleshooting

### Connection Refused

**Error**: `Connection refused` or `Failed to connect`

**Check**:

1. ClickHouse is running: `curl http://localhost:19000`
2. Port is correct: Should be HTTP port (19000), not native port (18123)
3. Firewall allows connection

**Solution**:

```bash
# Test ClickHouse connection
curl http://localhost:19000
# Should return: Ok.
```

### Authentication Failed

**Error**: `Authentication failed` or `Invalid credentials`

**Check**:

1. Username is correct: `quantbot_app`
2. Password is correct: `009955989009P`
3. User has read permissions

**Solution**:

```bash
# Verify credentials
clickhouse-client --host localhost --port 18123 --user quantbot_app --password 009955989009P
```

### No Data Returned

**Issue**: Empty candles DataFrame

**Check**:

1. Tokens exist in ClickHouse: `SELECT DISTINCT mint FROM ohlcv LIMIT 10`
2. Date range has data: `SELECT MIN(timestamp), MAX(timestamp) FROM ohlcv`
3. Tokens match exactly: Case-sensitive, full address

**Solution**:

```bash
# Check available tokens
clickhouse-client --query "SELECT DISTINCT mint FROM ohlcv LIMIT 10"

# Use exact token addresses in --universe-mints
python -m cli.main run \
    --from 2024-01-01 \
    --to 2024-01-31 \
    --universe-mints "ExactTokenAddress1,ExactTokenAddress2"
```

---

## Environment Variable Priority

The system checks variables in this order:

1. **Standard names** (preferred):
   - `CLICKHOUSE_HOST`
   - `CLICKHOUSE_HTTP_PORT`
   - `CLICKHOUSE_USERNAME`
   - `CLICKHOUSE_PASSWORD`

2. **QUANTBOT_ prefixed** (fallback):
   - `QUANTBOT_CLICKHOUSE_HOST`
   - `QUANTBOT_CLICKHOUSE_PORT`
   - etc.

3. **Defaults**:
   - Host: `localhost`
   - Port: `8123`
   - Database: `default`

---

## Port Configuration

**Important**: The `clickhouse-connect` library uses the **HTTP port**, not the native port.

- **HTTP Port** (`CLICKHOUSE_HTTP_PORT=19000`): Used for connections ✅
- **Native Port** (`CLICKHOUSE_PORT=18123`): Used by `clickhouse-client`, not by Python adapter

If you only set `CLICKHOUSE_PORT`, the system will use it, but HTTP port is preferred.

---

## Testing Your Setup

### Quick Test

```bash
# Set environment variables
export CLICKHOUSE_HOST=localhost
export CLICKHOUSE_HTTP_PORT=19000
export CLICKHOUSE_USERNAME=quantbot_app
export CLICKHOUSE_PASSWORD=009955989009P
export DUCKDB_PATH=data/alerts.duckdb

# Test connection (should connect to real ClickHouse and DuckDB)
python -m cli.main run --from 2024-01-01 --to 2024-01-02 --seed 42
```

### DuckDB Path Notes

- **Relative paths** (like `data/alerts.duckdb`) are resolved relative to the current working directory
- **Absolute paths** (like `/path/to/alerts.duckdb`) are used as-is
- If the path doesn't exist, DuckDB will create a new database file
- If the path exists, DuckDB will open the existing database

### Expected Output

```
INFO - Materializing inputs...
INFO - Connecting to adapters...
INFO - Connecting to ClickHouse: localhost:19000/quantbot
INFO - Fetching candles for X tokens...
INFO - Fetched Y candles from ClickHouse
```

If you see "Using mock data" instead, check that `CLICKHOUSE_HOST` is set.

---

## Next Steps

1. ✅ Set environment variables
2. ✅ Test connection with a small date range
3. ✅ Verify data is loaded correctly
4. ✅ Run full backtest with your tokens

For more details, see `docs/ADAPTER_CONFIGURATION.md`.
