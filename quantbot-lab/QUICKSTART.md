# QuantBot Lab - Quick Start Guide

## Installation

```bash
# Clone repository
git clone <repository-url>
cd quantbot-lab

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install package with dev dependencies
make install-dev
# Or: pip install -e ".[dev]"
```

## Development Workflow

### Run Tests

```bash
# Run all unit tests
make test

# Run with coverage report
make test-coverage

# Run specific test file
pytest tests/adapters/test_clickhouse_reader.py -v

# Run integration tests (requires Docker)
docker-compose -f docker-compose.test.yml up -d
pytest tests/integration/ -v -m integration
docker-compose -f docker-compose.test.yml down -v
```

### Code Quality

```bash
# Format code
make format

# Run linter
make lint

# Type checking
make type-check

# Run all quality checks
make format && make lint && make type-check
```

### Clean Build Artifacts

```bash
make clean
```

## Project Structure

```
quantbot-lab/
├── adapters/           # Data adapters (ClickHouse, DuckDB)
├── materializer/       # Parquet materialization
├── features/           # Feature engineering plugins
├── signals/            # Signal generation plugins
├── simulator/          # Backtesting simulator (Phase 5)
├── metrics/            # Metrics calculation (Phase 6)
├── reports/            # Report generation (Phase 6)
├── cli/                # CLI interface (Phase 8)
├── contracts/          # Core data types and schemas
├── tests/              # Test suite
│   ├── adapters/
│   ├── features/
│   ├── signals/
│   └── integration/    # Integration tests (require Docker)
└── docs/               # Documentation
```

## Common Tasks

### Add a New Feature Plugin

1. Create plugin file in `features/plugins/`:

```python
# features/plugins/my_feature.py
from features.base import FeaturePlugin
from features.time_fence import TimeFenceContext
import pandas as pd

class MyFeaturePlugin(FeaturePlugin):
    def __init__(self, window: int = 20):
        super().__init__(
            name="my_feature",
            version="1.0.0",
            params={"window": window}
        )
        self.window = window
    
    def compute(self, context: TimeFenceContext) -> pd.Series:
        """Compute feature value."""
        window_df = context.get_window(lookback=self.window)
        return window_df['close'].rolling(self.window).mean()
    
    def get_output_columns(self) -> list[str]:
        return [f"my_feature_{self.window}"]
```

1. Register plugin in `features/plugins/__init__.py`:

```python
from features.plugins.my_feature import MyFeaturePlugin
from features.base import FeaturePluginRegistry

FeaturePluginRegistry.register(MyFeaturePlugin)
```

1. Add tests in `tests/features/test_my_feature.py`

### Add a New Signal Plugin

1. Create plugin file in `signals/plugins/`:

```python
# signals/plugins/my_signal.py
from signals.base import SignalPlugin, Signal, SignalType
from features.time_fence import TimeFenceContext

class MySignalPlugin(SignalPlugin):
    def __init__(self, threshold: float = 0.5):
        super().__init__(
            name="my_signal",
            version="1.0.0",
            params={"threshold": threshold}
        )
        self.threshold = threshold
    
    def generate(self, context: TimeFenceContext) -> Signal | None:
        """Generate signal if condition met."""
        current_row = context.current_row
        
        if current_row['close'] > self.threshold:
            return Signal(
                signal_type=SignalType.ENTER,
                timestamp=context.current_timestamp,
                params={"reason": "threshold_exceeded"}
            )
        return None
```

1. Register plugin in `signals/plugins/__init__.py`
2. Add tests in `tests/signals/test_my_signal.py`

### Run a Backtest (Example)

```python
from datetime import datetime, timedelta
from adapters.clickhouse_reader import ClickHouseReader
from adapters.duckdb_reader import DuckDBReader, AlertFilters
from materializer.materializer import Materializer
from contracts.schemas import RunSpec, Universe, TimeRange, DataConfig

# Initialize adapters
clickhouse = ClickHouseReader(host="localhost", database="market_data")
duckdb = DuckDBReader(db_path="data/alerts.duckdb")

# Create run specification
run_spec = RunSpec(
    run_meta={"run_id": "test_001", "engine_version": "0.1.0"},
    universe=Universe(mints=["SOL_USDT", "BTC_USDT"]),
    time_range=TimeRange(
        start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
        end_ts=datetime(2024, 1, 31, tzinfo=timezone.utc)
    ),
    data=DataConfig(candle_interval="5m")
)

# Materialize inputs
materializer = Materializer(output_dir="runs/test_001/inputs")
with clickhouse, duckdb:
    result = materializer.materialize_run_inputs(
        runspec=run_spec,
        clickhouse_reader=clickhouse,
        duckdb_reader=duckdb
    )

print(f"Artifacts: {result['artifacts_file']}")
```

## Configuration

### Environment Variables

Copy `.env.example` to `.env` and configure:

```bash
# ClickHouse
CLICKHOUSE_HOST=localhost
CLICKHOUSE_PORT=9000
CLICKHOUSE_DATABASE=default

# DuckDB
DUCKDB_PATH=data/alerts.duckdb

# Logging
LOG_LEVEL=INFO

# Performance
MAX_WORKERS=4
CONNECTION_POOL_SIZE=5
```

### Logging Configuration

```python
import logging

# Set log level
logging.basicConfig(level=logging.INFO)

# Get logger
logger = logging.getLogger("quantbot_lab")
```

## Troubleshooting

### Import Errors

```bash
# Ensure package is installed in editable mode
pip install -e .
```

### Test Failures

```bash
# Run tests with verbose output
pytest tests/ -vv

# Run specific test
pytest tests/adapters/test_clickhouse_reader.py::test_get_candles -vv

# Show print statements
pytest tests/ -s
```

### Integration Test Issues

```bash
# Check Docker containers are running
docker-compose -f docker-compose.test.yml ps

# View container logs
docker-compose -f docker-compose.test.yml logs clickhouse

# Restart containers
docker-compose -f docker-compose.test.yml restart
```

### Coverage Issues

```bash
# Generate HTML coverage report
pytest tests/ --cov --cov-report=html

# Open report
open htmlcov/index.html  # macOS
xdg-open htmlcov/index.html  # Linux
```

## Resources

- **API Documentation**: `docs/API.md`
- **DevOps Guide**: `DEVOPS_IMPROVEMENTS.md`
- **Project Status**: `PROJECT_STATUS_2026_01_20.md`
- **Phase Documentation**: `PHASE_*_STATUS.md` files

## Getting Help

1. Check documentation in `docs/`
2. Review test examples in `tests/`
3. Check phase status documents for implementation details
4. Review code comments and docstrings

## Contributing

1. Create feature branch: `git checkout -b feature/my-feature`
2. Make changes and add tests
3. Run quality checks: `make format && make lint && make test`
4. Commit changes: `git commit -m "Add my feature"`
5. Push branch: `git push origin feature/my-feature`
6. Create pull request

## CI/CD

GitHub Actions automatically run on push/PR:

- ✅ Linting (ruff)
- ✅ Formatting (black)
- ✅ Type checking (mypy)
- ✅ Tests (pytest)
- ✅ Coverage (codecov)
- ✅ Build validation

All checks must pass before merging.
