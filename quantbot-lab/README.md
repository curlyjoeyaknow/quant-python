# QuantBot Backtesting Lab

**Python-only backtesting platform for research reproducibility**

A deterministic research instrument for evaluating alert-driven crypto trading strategies using historical OHLCV and alert data.

## Philosophy

This platform is designed as a **research lab, not a bot**. Research labs require:

- **Provenance**: Complete traceability of inputs, outputs, and execution parameters
- **Determinism**: Byte-identical results from identical inputs (within fixed tolerance)
- **Repeatability**: Ability to reproduce any historical result exactly
- **Easy Comparison**: Simple diffing and comparison of runs based purely on specification changes

The platform lives or dies by its **contracts, not code**.

## Features

- **Python-Only**: Single runtime, single set of contracts
- **Contract-Based**: Clear input/output specifications with schemas and fingerprints
- **Layer-Based Architecture**: Strict separation between adapters, materializer, features, signals, simulator, metrics
- **Plugin System**: Modular FeaturePlugin, SignalPlugin, ExecutionPolicyPlugin, FillModelPlugin, MetricPlugin
- **Deterministic**: Same RunSpec → same outputs (byte-identical within tolerance)
- **Immutable Artifacts**: All inputs and outputs are Parquet files with fingerprints
- **RunSpec**: Complete pipeline graph specification for reproducibility

## Quick Start

```bash
# Install dependencies
pip install -e ".[dev]"

# Run a backtest
backtest run --from 2024-01-01 --to 2024-01-31 --caller my_caller

# Launch interactive dashboard (NEW!)
quantbot dashboard

# View results
backtest results list
backtest results show <runspec-id>

# Compare runs
backtest results compare <runspec-id-1> <runspec-id-2>
```

## 🎨 Interactive Dashboard

QuantBot Lab now includes a comprehensive **Text User Interface (TUI)** for real-time monitoring and visualization:

```bash
# Launch the interactive dashboard
quantbot dashboard

# Or with custom database path
quantbot dashboard --db-path ./data/optimization.duckdb
```

**Features:**
- 📊 **Dashboard**: System overview with real-time metrics
- 🏃 **Runs List**: Browse and filter backtest runs with detailed views
- 🏆 **Leaderboard**: Rankings of optimization champions and trials
- 🎯 **Optimization Monitor**: Live progress tracking with auto-refresh

**Keyboard Shortcuts:**
- `d` - Dashboard | `r` - Runs | `l` - Leaderboard | `o` - Optimization
- `F5` - Refresh | `q` - Quit

See [TUI Quick Start Guide](docs/TUI_QUICK_START.md) for detailed documentation.

## Project Structure

```
quantbot-lab/
├── adapters/          # Read-only data adapters
│   ├── clickhouse_reader.py
│   └── duckdb_reader.py
├── materializer/      # Data materialization
│   ├── materializer.py
│   └── schemas.py
├── features/          # Feature/Path builder (FeaturePlugins)
│   ├── base.py
│   ├── time_fence.py
│   └── executor.py
├── signals/           # Signal generation (SignalPlugins)
│   ├── base.py
│   └── executor.py
├── simulator/         # Simulation engine
│   ├── replay.py
│   ├── execution/     # ExecutionPolicyPlugins
│   └── fills/         # FillModelPlugins
├── metrics/           # Metrics and reports (MetricPlugins)
│   ├── trades.py
│   └── standard.py
├── reports/           # Report generation
│   ├── summary.py
│   └── artifacts.py
├── cli/               # CLI interface
│   └── main.py
├── contracts/         # Contract definitions
│   ├── schemas.py
│   └── validation.py
├── artifacts/        # Artifact management
│   └── folder.py
└── tests/             # Test suite
```

## Architecture Layers

1. **Adapters**: Read-only data access (ClickHouseReader, DuckDBReader)
2. **Materializer**: Immutable Parquet file creation with fingerprints
3. **Feature Builder**: FeaturePlugin execution (indicators, path metrics)
4. **Signal Generator**: SignalPlugin execution (trading signal generation)
5. **Simulator**: ExecutionPolicyPlugin + FillModelPlugin execution (deterministic candle replay)
6. **Metrics/Reports**: MetricPlugin execution and report generation
7. **Artifact Management**: Manifest and artifact organization

## Gate Criteria

The platform must pass these gate criteria:

1. **Byte-Identical Reproducibility**: Same RunSpec twice → byte-identical summary.json
2. **Materialized Input Reuse**: Can rerun simulation without database access
3. **Spec-Based Diffing**: Can explain differences purely from RunSpec changes
4. **Historical Reproduction**: Can reproduce 30-day-old result with zero guesswork

## Development

```bash
# Install in development mode
pip install -e ".[dev]"

# Run tests
pytest

# Format code
black .

# Type check
mypy .

# Lint
ruff check .

# Run with coverage
pytest --cov
```

## Documentation

- **PRD**: `../tasks/prd-backtesting-platform.md`
- **Roadmap**: `../tasks/roadmap.md`
- **Project Plan**: `../tasks/project-plan.md`

## License

MIT

