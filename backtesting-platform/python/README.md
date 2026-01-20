# Python Core - Backtesting Platform

Python is the **core data science workhorse** for this platform. TypeScript handles orchestration.

## Structure

```
python/
├── core/              # Core Python modules
│   ├── engine/        # Backtesting engine (Python)
│   ├── metrics/       # Metrics calculation (Python)
│   ├── quality/       # Data quality validation (Python)
│   ├── artifacts/     # Parquet artifact handling (Python)
│   └── simulation/    # Trade simulation (Python)
├── strategies/        # Python strategy plugins
├── analysis/          # Python analysis scripts
└── requirements.txt   # Python dependencies
```

## Key Components

- **Strategy Execution**: Python-based strategy execution engine
- **Metrics Calculation**: Advanced metrics using pandas/numpy
- **Data Quality**: Python-based validation
- **Artifact Management**: Parquet handling with pyarrow
- **Trade Simulation**: Python-based trade execution

## TypeScript Integration

TypeScript orchestrates Python execution via `PythonEngine` wrapper that:
- Executes Python scripts as subprocesses
- Passes JSON data via stdin/stdout
- Handles errors and timeouts
- Manages virtual environments

