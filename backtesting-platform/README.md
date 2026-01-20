# Backtesting Platform

Artifact-first backtesting platform with **Python core** and **TypeScript orchestrator**.

## Architecture

- **Python Core**: Data science engine (pandas, numpy, pyarrow) for strategy execution, metrics, and analysis
- **TypeScript Orchestrator**: CLI, data access, plugin management, Python execution coordination
- **Artifact-First**: All runs, alerts, and tokens produce immutable Parquet artifacts
- **Replay System**: Full trade replay from alert to horizon end
- **Trade Drill-Down**: View every component (entry, exits, stops, triggers, re-entries)
- **Data Quality**: Zero look-ahead bias, gap detection, outlier handling
- **Plugin System**: Strategies and features as plugins (Python or TypeScript)

## Setup

```bash
# Install TypeScript dependencies
pnpm install

# Install Python dependencies
cd python
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
cd ..

# Build all packages
pnpm build

# Run tests
pnpm test

# Type check
pnpm typecheck
```

## Project Structure

```
backtesting-platform/
├── python/                # Python Core (data science engine)
│   ├── core/              # Core Python modules
│   │   ├── engine/        # Backtest engine (Python)
│   │   ├── metrics/       # Metrics calculation (Python)
│   │   ├── quality/       # Data quality (Python)
│   │   ├── artifacts/     # Parquet handling (Python)
│   │   └── simulation/    # Trade simulation (Python)
│   ├── strategies/        # Python strategy plugins
│   ├── scripts/           # Python entry point scripts
│   └── requirements.txt   # Python dependencies
├── packages/              # TypeScript Orchestrator
│   ├── core/              # Core types and ports
│   ├── storage/           # Data access adapters (ClickHouse, DuckDB)
│   ├── backtest/          # Orchestrator (calls Python)
│   ├── replay/            # Replay system
│   ├── plugins/           # Plugin registry/loader
│   ├── utils/             # PythonEngine wrapper
│   └── cli/               # CLI commands
├── plugins/               # User plugins directory
│   ├── strategies/
│   └── features/
├── artifacts/            # Parquet artifacts (gitignored)
└── docs/                 # Documentation
```

## Development

See the implementation plan in `.cursor/plans/` for detailed task breakdown.

