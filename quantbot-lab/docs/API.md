# QuantBot Lab API Documentation

## Table of Contents

1. [Adapters Layer](#adapters-layer)
2. [Materializer Layer](#materializer-layer)
3. [Features Layer](#features-layer)
4. [Signals Layer](#signals-layer)
5. [Contracts](#contracts)

---

## Adapters Layer

### ClickHouseReader

Read-only adapter for OHLCV candle data from ClickHouse.

#### Constructor

```python
ClickHouseReader(
    host: str = "localhost",
    port: int = 8123,
    database: str = "default",
    username: Optional[str] = None,
    password: Optional[str] = None,
    secure: bool = False
)
```

**Parameters:**
- `host`: ClickHouse server hostname
- `port`: ClickHouse HTTP port (default: 8123)
- `database`: Database name
- `username`: Authentication username (optional)
- `password`: Authentication password (optional)
- `secure`: Use HTTPS connection (default: False)

#### Methods

##### `get_candles(token, from_time, to_time, interval="5m")`

Fetch OHLCV candles for a single token.

**Parameters:**
- `token` (str): Token mint address
- `from_time` (datetime): Start timestamp (UTC)
- `to_time` (datetime): End timestamp (UTC)
- `interval` (str): Candle interval ('1m', '5m', '15m', '1h', '4h', '1d')

**Returns:** `pd.DataFrame` with columns: timestamp, mint, open, high, low, close, volume, interval

**Example:**
```python
from adapters.clickhouse_reader import ClickHouseReader
from datetime import datetime, timedelta

reader = ClickHouseReader(host="localhost", database="market_data")
with reader:
    df = reader.get_candles(
        token="SOL_USDT",
        from_time=datetime.utcnow() - timedelta(days=1),
        to_time=datetime.utcnow(),
        interval="5m"
    )
    print(f"Fetched {len(df)} candles")
```

##### `get_candle_range(tokens, from_time, to_time, interval="5m", max_workers=None)`

Fetch OHLCV candles for multiple tokens in parallel.

**Parameters:**
- `tokens` (List[str]): List of token mint addresses
- `from_time` (datetime): Start timestamp (UTC)
- `to_time` (datetime): End timestamp (UTC)
- `interval` (str): Candle interval
- `max_workers` (Optional[int]): Maximum parallel workers (default: min(32, len(tokens) + 4))

**Returns:** `Dict[str, pd.DataFrame]` mapping token to DataFrame

**Example:**
```python
tokens = ["SOL_USDT", "BTC_USDT", "ETH_USDT"]
results = reader.get_candle_range(
    tokens=tokens,
    from_time=datetime.utcnow() - timedelta(hours=1),
    to_time=datetime.utcnow(),
    interval="5m",
    max_workers=3
)

for token, df in results.items():
    print(f"{token}: {len(df)} candles")
```

##### `check_data_coverage(tokens, from_time, to_time, interval="5m")`

Check data coverage for tokens in time range.

**Returns:** `CoverageReport` with coverage statistics

---

### DuckDBReader

Read-only adapter for alert data from DuckDB.

#### Constructor

```python
DuckDBReader(
    db_path: str = "alerts.duckdb",
    read_only: bool = True
)
```

**Parameters:**
- `db_path`: Path to DuckDB database file
- `read_only`: Open in read-only mode (default: True)

#### Methods

##### `get_alerts(filters=None)`

Fetch alerts with optional filters.

**Parameters:**
- `filters` (Optional[AlertFilters]): Filter criteria

**Returns:** `pd.DataFrame` with alert data

**Example:**
```python
from adapters.duckdb_reader import DuckDBReader, AlertFilters

reader = DuckDBReader(db_path="data/alerts.duckdb")
with reader:
    # Get all alerts
    all_alerts = reader.get_alerts()
    
    # Get filtered alerts
    filters = AlertFilters(
        caller="strategy_1",
        side="BUY",
        from_time=datetime(2024, 1, 1),
        to_time=datetime(2024, 1, 31)
    )
    filtered_alerts = reader.get_alerts(filters=filters)
```

##### `query_alerts(query)`

Execute custom SELECT query on alerts.

**Parameters:**
- `query` (str): SQL SELECT query (read-only)

**Returns:** `pd.DataFrame` with query results

**Security:** Only SELECT queries are allowed. INSERT/UPDATE/DELETE/DROP are rejected.

---

## Materializer Layer

### Materializer

Converts data from adapters to immutable Parquet files.

#### Constructor

```python
Materializer(
    clickhouse_reader: ClickHouseReader,
    duckdb_reader: DuckDBReader,
    output_dir: str = "artifacts"
)
```

#### Methods

##### `materialize_run_inputs(run_spec, run_id)`

Materialize all inputs for a backtest run.

**Parameters:**
- `run_spec` (RunSpec): Run specification
- `run_id` (str): Unique run identifier

**Returns:** `ArtifactManifest` with file paths and fingerprints

**Example:**
```python
from materializer.materializer import Materializer
from contracts.schemas import RunSpec, Universe, TimeRange, DataConfig

run_spec = RunSpec(
    run_meta={"name": "test_run", "version": "1.0"},
    universe=Universe(mints=["SOL_USDT", "BTC_USDT"]),
    time_range=TimeRange(
        start=datetime(2024, 1, 1),
        end=datetime(2024, 1, 31)
    ),
    data=DataConfig(interval="5m")
)

materializer = Materializer(clickhouse_reader, duckdb_reader)
manifest = materializer.materialize_run_inputs(run_spec, run_id="run_001")
print(f"Created artifacts: {manifest.outputs}")
```

---

## Features Layer

### FeaturePlugin

Base class for feature computation plugins.

#### Methods to Implement

```python
class MyFeaturePlugin(FeaturePlugin):
    def compute(self, context: TimeFenceContext) -> pd.Series:
        """Compute feature value for current row.
        
        Args:
            context: Time fence context with access to historical data
            
        Returns:
            Series with computed feature values
        """
        # Access historical data (no future data allowed)
        window = context.get_window(lookback=20)
        return window['close'].rolling(20).mean()
    
    def get_output_columns(self) -> List[str]:
        """Return list of output column names."""
        return ["sma_20"]
```

### Built-in Feature Plugins

- **SMA**: Simple Moving Average
- **EMA**: Exponential Moving Average
- **RSI**: Relative Strength Index
- **MACD**: Moving Average Convergence Divergence
- **VWAP**: Volume Weighted Average Price
- **RollingVolume**: Rolling volume statistics
- **DrawdownFromPeak**: Drawdown from peak
- **Volatility**: Rolling volatility

**Example:**
```python
from features.plugins.sma import SMAPlugin
from features.executor import FeaturePipelineExecutor

# Create feature pipeline
plugins = [
    SMAPlugin(window=20),
    SMAPlugin(window=50),
]

executor = FeaturePipelineExecutor(plugins=plugins)
features_df = executor.execute(ohlcv_df)
```

---

## Signals Layer

### SignalPlugin

Base class for signal generation plugins.

#### Methods to Implement

```python
class MySignalPlugin(SignalPlugin):
    def generate(self, context: TimeFenceContext) -> Optional[Signal]:
        """Generate signal for current row.
        
        Args:
            context: Time fence context
            
        Returns:
            Signal object or None if no signal
        """
        # Check conditions
        if context.current_row['close'] > context.current_row['vwap']:
            return Signal(
                signal_type=SignalType.ENTER,
                timestamp=context.current_timestamp,
                params={"reason": "price_above_vwap"}
            )
        return None
```

### Built-in Signal Plugins

- **CrossAboveVWAP**: Price crosses above VWAP → ENTER
- **RSIOversold**: RSI oversold → REENTER_ARM
- **BreakoutAboveHigh**: Breakout above prior high → ENTER

**Example:**
```python
from signals.plugins.cross_above_vwap import CrossAboveVWAPPlugin
from signals.executor import SignalPipelineExecutor

plugins = [CrossAboveVWAPPlugin()]
executor = SignalPipelineExecutor(plugins=plugins)
signals = executor.execute(features_df)
```

---

## Contracts

### Core Data Types

#### Alert
```python
Alert(
    caller: str,
    mint: str,
    timestamp: datetime,
    side: str,
    payload: dict
)
```

#### Candle
```python
Candle(
    timestamp: datetime,
    open: float,
    high: float,
    low: float,
    close: float,
    volume: float,
    interval: str
)
```

#### RunSpec
```python
RunSpec(
    run_meta: dict,
    universe: Universe,
    time_range: TimeRange,
    data: DataConfig,
    feature_pipeline: Optional[List[dict]] = None,
    signal_pipeline: Optional[List[dict]] = None
)
```

---

## Configuration

### Environment Variables

See `.env.example` for all configuration options:

```bash
# ClickHouse
CLICKHOUSE_HOST=localhost
CLICKHOUSE_PORT=9000
CLICKHOUSE_DATABASE=default

# DuckDB
DUCKDB_PATH=data/alerts.duckdb

# Logging
LOG_LEVEL=INFO
LOG_FORMAT=json

# Performance
MAX_WORKERS=4
CONNECTION_POOL_SIZE=5
```

---

## Error Handling

All adapters implement retry logic with exponential backoff:

```python
@retry_on_error(max_retries=3, delay=1.0)
def get_data(...):
    # Will retry up to 3 times with exponential backoff
    pass
```

---

## Testing

Run tests:
```bash
# Unit tests only
pytest tests/ -v -m "not integration"

# Integration tests (requires Docker)
docker-compose -f docker-compose.test.yml up -d
pytest tests/integration/ -v -m integration
docker-compose -f docker-compose.test.yml down -v
```

