# Your Complete Configuration

**Date**: January 20, 2026  
**Status**: Ready to Use

---

## Your Environment Variables

```bash
# ClickHouse Configuration
export CLICKHOUSE_HOST=localhost
export CLICKHOUSE_HTTP_PORT=19000
export CLICKHOUSE_USERNAME=quantbot_app
export CLICKHOUSE_PASSWORD=009955989009P
export CLICKHOUSE_DATABASE=quantbot  # Adjust if your database name differs

# DuckDB Configuration
export DUCKDB_PATH=data/alerts.duckdb
```

---

## Complete Setup Script

Save this as `setup_env.sh`:

```bash
#!/bin/bash
# QuantBot Backtesting Lab - Environment Setup

# ClickHouse Configuration
export CLICKHOUSE_HOST=localhost
export CLICKHOUSE_HTTP_PORT=19000
export CLICKHOUSE_USERNAME=quantbot_app
export CLICKHOUSE_PASSWORD=009955989009P
export CLICKHOUSE_DATABASE=quantbot

# DuckDB Configuration
export DUCKDB_PATH=data/alerts.duckdb

# Verify environment variables
echo "✅ Environment variables set:"
echo "   CLICKHOUSE_HOST=$CLICKHOUSE_HOST"
echo "   CLICKHOUSE_HTTP_PORT=$CLICKHOUSE_HTTP_PORT"
echo "   CLICKHOUSE_USERNAME=$CLICKHOUSE_USERNAME"
echo "   CLICKHOUSE_DATABASE=$CLICKHOUSE_DATABASE"
echo "   DUCKDB_PATH=$DUCKDB_PATH"
```

**Usage**:
```bash
source setup_env.sh
python -m cli.main run --from 2024-01-01 --to 2024-01-31 --seed 42
```

---

## Quick Start Commands

### 1. Set Environment Variables

```bash
export CLICKHOUSE_HOST=localhost
export CLICKHOUSE_HTTP_PORT=19000
export CLICKHOUSE_USERNAME=quantbot_app
export CLICKHOUSE_PASSWORD=009955989009P
export CLICKHOUSE_DATABASE=quantbot
export DUCKDB_PATH=data/alerts.duckdb
```

### 2. Ensure DuckDB Directory Exists

```bash
# Create data directory if it doesn't exist
mkdir -p data
```

**Note**: DuckDB will create the database file if it doesn't exist, but the parent directory (`data/`) must exist.

### 3. Run Your First Backtest

```bash
python -m cli.main run \
    --from 2024-01-01 \
    --to 2024-01-31 \
    --universe-mints "token1,token2" \
    --seed 42
```

---

## Path Resolution

### DuckDB Path

- **Relative path**: `data/alerts.duckdb` → Resolved to `/full/path/to/quantbot-lab/data/alerts.duckdb`
- **Absolute path**: `/path/to/alerts.duckdb` → Used as-is
- **Parent directory**: Must exist (DuckDB creates the file, not the directory)

### Example

If you run from `/home/user/quantbot-lab`:
- `DUCKDB_PATH=data/alerts.duckdb` → `/home/user/quantbot-lab/data/alerts.duckdb`
- The `data/` directory must exist

---

## Verification Checklist

Before running your first backtest:

- [ ] ClickHouse is running and accessible
- [ ] `CLICKHOUSE_HOST` is set correctly
- [ ] `CLICKHOUSE_HTTP_PORT` is set to 19000 (not 18123)
- [ ] `CLICKHOUSE_USERNAME` and `CLICKHOUSE_PASSWORD` are correct
- [ ] `CLICKHOUSE_DATABASE` matches your database name
- [ ] `DUCKDB_PATH` is set (relative or absolute)
- [ ] Parent directory for DuckDB exists (`data/` if using relative path)
- [ ] You have read permissions for ClickHouse
- [ ] You have read/write permissions for DuckDB directory

---

## Testing Your Configuration

### Test ClickHouse Connection

```bash
# Test HTTP port
curl http://localhost:19000
# Should return: Ok.

# Test with credentials (if required)
curl -u quantbot_app:009955989009P http://localhost:19000
```

### Test DuckDB Path

```bash
# Check if directory exists
ls -la data/

# If it doesn't exist, create it
mkdir -p data

# Verify path resolution
python -c "
import os
os.environ['DUCKDB_PATH'] = 'data/alerts.duckdb'
print('Resolved path:', os.path.abspath(os.environ['DUCKDB_PATH']))
"
```

### Test Full Pipeline

```bash
# Set all environment variables
export CLICKHOUSE_HOST=localhost
export CLICKHOUSE_HTTP_PORT=19000
export CLICKHOUSE_USERNAME=quantbot_app
export CLICKHOUSE_PASSWORD=009955989009P
export CLICKHOUSE_DATABASE=quantbot
export DUCKDB_PATH=data/alerts.duckdb

# Create data directory if needed
mkdir -p data

# Run test backtest
python -m cli.main run --from 2024-01-01 --to 2024-01-02 --seed 42
```

**Expected Output**:
```
INFO - Materializing inputs...
INFO - Connecting to adapters...
INFO - Connecting to ClickHouse: localhost:19000/quantbot
INFO - Fetching candles for X tokens...
INFO - Fetched Y candles from ClickHouse
INFO - Connecting to DuckDB: /full/path/data/alerts.duckdb
INFO - Fetched Z alerts from DuckDB
```

---

## Troubleshooting

### DuckDB Path Issues

**Error**: `Parent directory does not exist`

**Solution**:
```bash
mkdir -p data
```

**Error**: `Permission denied`

**Solution**:
```bash
# Check permissions
ls -la data/
# Ensure you have write permissions
chmod 755 data/
```

### ClickHouse Connection Issues

See `QUICK_START_REAL_ADAPTERS.md` for detailed troubleshooting.

---

## Next Steps

1. ✅ Set environment variables
2. ✅ Create `data/` directory
3. ✅ Test ClickHouse connection
4. ✅ Run your first backtest
5. ✅ Review results in `runs/run_*/`

For more details, see:
- `QUICK_START_REAL_ADAPTERS.md` - Quick start guide
- `docs/ADAPTER_CONFIGURATION.md` - Complete configuration reference

