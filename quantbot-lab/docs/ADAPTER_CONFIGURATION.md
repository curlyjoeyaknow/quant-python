# Adapter Configuration Guide

**Date**: January 20, 2026  
**Status**: Production-Ready

---

## Overview

The QuantBot Backtesting Lab supports two data sources:
1. **ClickHouse** - For OHLCV candle data
2. **DuckDB** - For alerts data (optional)

By default, the system uses **mock data** for testing. To use real data sources, configure the adapters using environment variables.

---

## Quick Start

### Mock Mode (Default)

No configuration needed - the system automatically generates synthetic data:

```bash
python -m cli.main run --from 2024-01-01 --to 2024-01-31
```

### Production Mode (Real Adapters)

Set environment variables to enable real adapter connections:

**Option 1: Standard naming (recommended)**
```bash
# ClickHouse Configuration (Required for real OHLCV data)
export CLICKHOUSE_HOST=localhost
export CLICKHOUSE_HTTP_PORT=19000  # HTTP port (for clickhouse-connect)
export CLICKHOUSE_PORT=18123       # Native port (alternative)
export CLICKHOUSE_DATABASE=quantbot
export CLICKHOUSE_USERNAME=quantbot_app
export CLICKHOUSE_PASSWORD=your_password
export CLICKHOUSE_SECURE=false     # Optional (true for HTTPS)

# DuckDB Configuration (Optional - for alerts)
export DUCKDB_PATH=/path/to/alerts.duckdb

# Run backtest with real data
python -m cli.main run --from 2024-01-01 --to 2024-01-31
```

**Option 2: QUANTBOT_ prefixed (also supported)**
```bash
# ClickHouse Configuration
export QUANTBOT_CLICKHOUSE_HOST=localhost
export QUANTBOT_CLICKHOUSE_PORT=8123
export QUANTBOT_CLICKHOUSE_DATABASE=quantbot
export QUANTBOT_CLICKHOUSE_USERNAME=default
export QUANTBOT_CLICKHOUSE_PASSWORD=
export QUANTBOT_CLICKHOUSE_SECURE=false

# DuckDB Configuration
export QUANTBOT_DUCKDB_PATH=/path/to/alerts.duckdb

# Run backtest with real data
python -m cli.main run --from 2024-01-01 --to 2024-01-31
```

---

## Environment Variables

### ClickHouse Configuration

The system supports **both** standard and QUANTBOT-prefixed environment variable names:

| Variable (Standard) | Variable (QUANTBOT_) | Default | Description |
|---------------------|----------------------|---------|-------------|
| `CLICKHOUSE_HOST` | `QUANTBOT_CLICKHOUSE_HOST` | `localhost` | ClickHouse server hostname |
| `CLICKHOUSE_HTTP_PORT` | `QUANTBOT_CLICKHOUSE_PORT` | `8123` | ClickHouse HTTP port (for clickhouse-connect) |
| `CLICKHOUSE_PORT` | - | - | Native port (used if HTTP_PORT not set) |
| `CLICKHOUSE_DATABASE` | `QUANTBOT_CLICKHOUSE_DATABASE` | `default` | ClickHouse database name |
| `CLICKHOUSE_USERNAME` | `QUANTBOT_CLICKHOUSE_USERNAME` | `None` | ClickHouse username (optional) |
| `CLICKHOUSE_PASSWORD` | `QUANTBOT_CLICKHOUSE_PASSWORD` | `None` | ClickHouse password (optional) |
| `CLICKHOUSE_SECURE` | `QUANTBOT_CLICKHOUSE_SECURE` | `false` | Use HTTPS connection (true/false) |

**Priority**: Standard names take precedence over QUANTBOT_ prefixed names.

**Note**: If neither `CLICKHOUSE_HOST` nor `QUANTBOT_CLICKHOUSE_HOST` is set, the system falls back to mock data.

**Port Selection**: The system uses `CLICKHOUSE_HTTP_PORT` if available, otherwise falls back to `CLICKHOUSE_PORT`, then defaults to `8123`.

### DuckDB Configuration

| Variable (Standard) | Variable (QUANTBOT_) | Default | Description |
|---------------------|----------------------|---------|-------------|
| `DUCKDB_PATH` | `QUANTBOT_DUCKDB_PATH` | `None` | Path to DuckDB database file |

**Note**: If neither variable is set, alerts will be empty (no alerts loaded).

---

## ClickHouse Setup

### Expected Schema

The ClickHouse adapter expects a table with OHLCV data. The exact table name and schema depend on your setup, but the adapter queries for:

```sql
SELECT 
    timestamp,
    mint,
    open,
    high,
    low,
    close,
    volume
FROM <table>
WHERE mint IN (?, ?, ...)
  AND timestamp >= ?
  AND timestamp <= ?
ORDER BY timestamp ASC
```

### Example Table Structure

```sql
CREATE TABLE ohlcv (
    timestamp DateTime('UTC'),
    mint String,
    open Float64,
    high Float64,
    low Float64,
    close Float64,
    volume Float64,
    interval String DEFAULT '5m'
) ENGINE = MergeTree()
ORDER BY (mint, timestamp);
```

### Supported Intervals

The adapter validates intervals to prevent SQL injection. Supported values:
- `1m` - 1 minute
- `5m` - 5 minutes
- `15m` - 15 minutes
- `1h` - 1 hour
- `4h` - 4 hours
- `1d` - 1 day

---

## DuckDB Setup

### Expected Schema

The DuckDB adapter expects an `alerts` table with the following structure:

```sql
CREATE TABLE alerts (
    id String,
    caller_name String,
    mint String,
    alert_timestamp Timestamp('UTC'),
    side String,  -- 'buy' or 'sell'
    raw_payload Map(String, String)  -- Optional
);
```

### Example Data

```sql
INSERT INTO alerts VALUES
    ('alert-1', 'my_caller', 'token123', '2024-01-01 10:00:00', 'buy', NULL),
    ('alert-2', 'my_caller', 'token456', '2024-01-01 11:00:00', 'sell', NULL);
```

---

## Connection Management

The adapters automatically:
- **Connect** when data is requested
- **Close** connections after use
- **Retry** failed queries (ClickHouse: 3 retries with exponential backoff)
- **Handle errors** gracefully with clear error messages

### Connection Lifecycle

```
1. Pipeline calls _materialize_from_adapters()
2. Adapters are initialized
3. connect() is called
4. Data is fetched
5. close() is called automatically (in finally block)
```

---

## Troubleshooting

### ClickHouse Connection Issues

**Error**: `Not connected to ClickHouse. Call connect() first.`
- **Solution**: The adapter should auto-connect, but check that `QUANTBOT_CLICKHOUSE_HOST` is set

**Error**: `Failed to query ClickHouse: Connection refused`
- **Solution**: 
  - Verify ClickHouse is running: `curl http://localhost:8123`
  - Check host/port configuration
  - Verify network connectivity

**Error**: `Invalid interval: X. Must be one of {...}`
- **Solution**: Use a supported interval (1m, 5m, 15m, 1h, 4h, 1d)

### DuckDB Connection Issues

**Error**: `Not connected to DuckDB. Call connect() first.`
- **Solution**: Check that `QUANTBOT_DUCKDB_PATH` points to a valid file

**Error**: `Failed to query DuckDB: no such table: alerts`
- **Solution**: Create the alerts table with the expected schema

**Error**: `Failed to query DuckDB: file not found`
- **Solution**: Verify the path in `QUANTBOT_DUCKDB_PATH` is correct

### Data Format Issues

**Issue**: Empty candles DataFrame
- **Check**: 
  - Are tokens specified in `runspec.universe.mints`?
  - Does the date range have data in ClickHouse?
  - Are the token addresses correct?

**Issue**: Alerts not matching filters
- **Check**:
  - Are `caller_name` and `mint` filters correct?
  - Note: AlertFilters currently supports single caller/mint (first one used if multiple specified)

---

## Testing Adapter Integration

### Test with Mock Data (No Configuration)

```bash
# Should work without any environment variables
python -m cli.main run --from 2024-01-01 --to 2024-01-02 --seed 42
```

### Test with Real ClickHouse

```bash
# Set ClickHouse connection (using standard variable names)
export CLICKHOUSE_HOST=localhost
export CLICKHOUSE_HTTP_PORT=19000
export CLICKHOUSE_DATABASE=quantbot
export CLICKHOUSE_USERNAME=quantbot_app
export CLICKHOUSE_PASSWORD=your_password

# Run with real data
python -m cli.main run \
    --from 2024-01-01 \
    --to 2024-01-31 \
    --universe-mints token1,token2 \
    --seed 42
```

### Test with Both Adapters

```bash
# Set both adapters
export CLICKHOUSE_HOST=localhost
export CLICKHOUSE_HTTP_PORT=19000
export CLICKHOUSE_DATABASE=quantbot
export CLICKHOUSE_USERNAME=quantbot_app
export CLICKHOUSE_PASSWORD=your_password
export DUCKDB_PATH=/path/to/alerts.duckdb

# Run with real data
python -m cli.main run \
    --from 2024-01-01 \
    --to 2024-01-31 \
    --universe-mints token1 \
    --universe-callers my_caller \
    --seed 42
```

---

## Best Practices

1. **Use Mock Data for Development**: Faster iteration, no database dependencies
2. **Use Real Adapters for Production**: Accurate backtesting with real data
3. **Connection Pooling**: The adapters handle connection pooling automatically
4. **Error Handling**: Always check logs for connection issues
5. **Data Validation**: The materializer validates data quality automatically

---

## Advanced Configuration

### Custom ClickHouse Table Names

If your ClickHouse table has a different name, you'll need to modify `adapters/clickhouse_reader.py` or extend the adapter.

### Multiple Callers/Mints

Currently, `AlertFilters` supports single caller/mint. For multiple:
- Query multiple times and combine results
- Or extend `AlertFilters` to support lists

### Connection Timeouts

Default timeouts are handled by the underlying libraries. To customize:
- ClickHouse: Modify `clickhouse_connect.get_client()` parameters
- DuckDB: Modify `duckdb.connect()` parameters

---

## Migration from Mock to Real Data

1. **Start with Mock**: Verify your RunSpec and pipeline work correctly
2. **Configure ClickHouse**: Set `QUANTBOT_CLICKHOUSE_HOST` and test
3. **Add DuckDB**: Set `QUANTBOT_DUCKDB_PATH` if you need alerts
4. **Validate Results**: Compare mock vs real data outputs
5. **Production**: Use real adapters for all production runs

---

## Support

For issues or questions:
- Check logs: `logger.info()` messages show connection status
- Review adapter code: `adapters/clickhouse_reader.py`, `adapters/duckdb_reader.py`
- Test connections: Use adapter classes directly in Python REPL

