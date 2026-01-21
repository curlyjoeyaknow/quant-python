# PRD: QuantBot Backtesting Lab

**Version**: 1.0.0  
**Date**: January 20, 2026  
**Status**: Active

---

## 1. Overview

### 1.1 Purpose

QuantBot Backtesting Lab is a **Python-only, contract-based backtesting platform** designed for research reproducibility. The platform enables traders and researchers to backtest trading strategies with complete auditability, deterministic execution, and strict time safety.

### 1.2 Goals

- **Reproducibility**: Every backtest run can be exactly reproduced using RunSpec and fingerprinted artifacts
- **Time Safety**: Prevent lookahead bias via Time Fence API
- **Extensibility**: Plugin-based architecture for features, signals, execution policies, fill models, and metrics
- **Auditability**: Complete event ledger for post-hoc analysis
- **Quality**: Contract-based validation and schema enforcement

### 1.3 Non-Goals

- Real-time trading execution
- Multi-threaded/parallel execution (single-threaded for determinism)
- GPU acceleration
- Web interface (CLI only)

---

## 2. System Architecture

### 2.1 Layer Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     CLI Interface (Phase 8)                  │
├─────────────────────────────────────────────────────────────┤
│                  RunSpec & Contracts (Phase 7)               │
├─────────────────────────────────────────────────────────────┤
│                  Metrics & Reports (Phase 6)                 │
├─────────────────────────────────────────────────────────────┤
│                    Simulator Layer (Phase 5)                 │
├─────────────────────────────────────────────────────────────┤
│                  Signal Generation (Phase 4)                 │
├─────────────────────────────────────────────────────────────┤
│                Feature/Path Builder (Phase 3)                │
├─────────────────────────────────────────────────────────────┤
│                  Materializer Layer (Phase 2)                │
├─────────────────────────────────────────────────────────────┤
│                    Adapters Layer (Phase 1)                  │
├─────────────────────────────────────────────────────────────┤
│                  Foundation/Setup (Phase 0)                  │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 Data Flow

```
ClickHouse/DuckDB → Adapters → Materializer → Features → Signals → Simulator → Metrics → Reports
                                    │              │          │          │          │
                                    v              v          v          v          v
                               candles.parquet  features.parquet  signals.parquet  events.parquet  summary.json
                                                                                trades.parquet
```

---

## 3. Functional Requirements

### FR-01: Adapters Layer

- **FR-01.1**: Read OHLCV data from ClickHouse (read-only)
- **FR-01.2**: Read alerts data from DuckDB (read-only)
- **FR-01.3**: Connection pooling and thread safety
- **FR-01.4**: Error handling and retry logic

### FR-02: Materializer Layer

- **FR-02.1**: Convert adapter data to immutable Parquet files
- **FR-02.2**: Generate SHA256 fingerprints for all artifacts
- **FR-02.3**: Validate data quality (coverage, gaps, outliers)
- **FR-02.4**: Generate artifacts.json manifest

### FR-03: Feature Engineering

- **FR-03.1**: FeaturePlugin interface for extensibility
- **FR-03.2**: Time Fence API to prevent lookahead bias
- **FR-03.3**: Standard plugins: SMA, EMA, RSI, MACD, VWAP, RollingVolume, DrawdownFromPeak, Volatility
- **FR-03.4**: Path metrics computation

### FR-04: Signal Generation

- **FR-04.1**: SignalPlugin interface for extensibility
- **FR-04.2**: Signal types: ENTER, EXIT, SET_STOP, TRAIL_UPDATE, REENTER_ARM
- **FR-04.3**: Standard plugins: CrossAboveVWAP, RSIOversold, BreakoutAboveHigh
- **FR-04.4**: Save signals to Parquet

### FR-05: Simulator Layer

- **FR-05.1**: Position state machine (NO_POSITION, LONG, SHORT, PENDING_ENTRY, PENDING_EXIT)
- **FR-05.2**: ExecutionPolicyPlugin interface with priority-based execution
- **FR-05.3**: Standard policies: TrailingStop, PositionSizing, BreakEvenRule, ReEntryRule, LadderExits
- **FR-05.4**: FillModelPlugin interface
- **FR-05.5**: Event ledger (events.parquet) for complete audit trail
- **FR-05.6**: Deterministic candle replay loop

### FR-06: Metrics & Reports

- **FR-06.1**: Trade derivation from events (entry/exit matching)
- **FR-06.2**: MetricPlugin interface for extensibility
- **FR-06.3**: Standard metrics (see section 4.1)
- **FR-06.4**: Summary report generation (summary.json)

### FR-07: RunSpec & Contracts

- **FR-07.1**: RunSpec schema (Pydantic model)
- **FR-07.2**: Run folder validation
- **FR-07.3**: Fingerprint verification
- **FR-07.4**: Schema validation for all Parquet files

### FR-08: CLI Interface

- **FR-08.1**: Commands: run, validate, report, list-plugins, version
- **FR-08.2**: Full pipeline integration
- **FR-08.3**: Progress indicators
- **FR-08.4**: Beautiful terminal output (Rich)

---

## 4. Metric Requirements

### 4.1 Required Metrics

#### Basic Statistics

- Total trades, winning trades, losing trades, breakeven trades
- Win rate
- Total P&L, average P&L
- Average win, average loss
- Largest win, largest loss
- Gross profit, gross loss
- Profit factor
- Average duration

#### Risk Metrics

- Volatility (annualized)
- Downside deviation
- **Value at Risk (VaR)** at 95% confidence
- **Conditional VaR (CVaR / Expected Shortfall)**

#### Drawdown Metrics

- Maximum drawdown (absolute and percentage)
- Maximum drawdown duration
- Current drawdown
- **Average drawdown**
- **Recovery time**

#### Return Metrics

- Total return (absolute and percentage)
- **Annualized return**
- **CAGR (Compound Annual Growth Rate)**

#### Risk-Adjusted Ratios

- Sharpe ratio (annualized)
- Sortino ratio (annualized)
- Calmar ratio
- **Omega ratio**
- **Tail ratio**

#### Trade Analysis

- **MAE (Maximum Adverse Excursion)** - requires intra-candle tracking
- **MFE (Maximum Favorable Excursion)** - requires intra-candle tracking
- **Expectancy** (average win *win rate - average loss* loss rate)
- **Payoff ratio** (average win / average loss)

---

## 5. Schema Requirements

### 5.1 Parquet Schemas

#### candles.parquet (inputs)

```
timestamp: datetime64[ns, UTC]
open: float64
high: float64
low: float64
close: float64
volume: float64
```

#### features.parquet (derived)

```
timestamp: datetime64[ns, UTC]
[feature columns from plugins]
```

#### signals.parquet (derived)

```
timestamp: datetime64[ns, UTC]
signal_type: string
signal_value: float64
plugin_name: string
params: string (JSON)
```

#### events.parquet (outputs)

```
timestamp: datetime64[ns, UTC]
event_type: string (FILL, STOP_CHANGE, POSITION_ENTER, POSITION_EXIT, etc.)
price: float64
quantity: float64
side: string (BUY, SELL)
params: string (JSON)
```

#### trades.parquet (metrics)

```
trade_id: int64
entry_timestamp: datetime64[ns, UTC]
exit_timestamp: datetime64[ns, UTC]
entry_price: float64
exit_price: float64
size: float64
side: string (LONG, SHORT)
pnl: float64
pnl_pct: float64
reason: string
duration_seconds: float64
is_partial: bool (optional)
mae: float64 (optional)
mfe: float64 (optional)
```

### 5.2 JSON Schemas

#### runspec.json

- run_meta: run_id, engine_version, seed, created_at
- universe: mints, callers, chains
- time_range: start_ts, end_ts
- data: candle_interval, lookback_windows
- feature_pipeline: list of PluginConfig
- signal_pipeline: list of PluginConfig
- execution_policy: list of ExecutionPolicyConfig
- fill_model: FillModelConfig
- constraints: max_position_size, max_drawdown, etc.
- artifact_plan: outputs to generate

#### artifacts.json

- run_id, created_at, engine_version
- inputs: name, path, fingerprint, row_count, schema_version
- outputs: name, path, fingerprint, row_count, schema_version
- metadata: additional key-value pairs

#### summary.json

- run_metadata: run_id, engine_version, seed, created_at
- capital: initial, final, total_pnl
- metrics: all computed metrics

---

## 6. Testing Requirements

### 6.1 Coverage Targets

- Core modules: ≥80% coverage
- Critical paths: ≥90% coverage
- Overall project: ≥75% coverage

### 6.2 Test Types

- Unit tests for all plugins
- Integration tests for pipeline execution
- Contract validation tests
- CLI integration tests

---

## 7. Non-Functional Requirements

### NFR-01: Determinism

All execution must be deterministic given the same RunSpec and seed.

### NFR-02: Reproducibility

Any run can be reproduced by providing the same RunSpec.

### NFR-03: Time Safety

No component may access data beyond the Time Fence.

### NFR-04: Immutability

All artifacts are immutable after creation.

### NFR-05: Auditability

Complete event ledger for post-hoc analysis.

---

## 8. Phases

| Phase | Name | Status |
|-------|------|--------|
| 0 | Foundation/Setup | ✅ Complete |
| 1 | Adapters Layer | ✅ Complete |
| 2 | Materializer Layer | ✅ Complete |
| 3 | Feature/Path Builder | ✅ Complete |
| 4 | Signal Generation | ✅ Complete |
| 5 | Simulator Layer | ✅ Complete |
| 6 | Metrics & Reports | ✅ Complete (partial metrics) |
| 7 | RunSpec & Contracts | ✅ Complete |
| 8 | CLI Interface | ✅ Complete |

---

## 9. Known Gaps

### 9.1 Metrics

The following metrics from TODO.md are not yet implemented:

- VaR (Value at Risk)
- CVaR (Conditional VaR)
- CAGR
- Omega ratio
- Tail ratio
- Annualized return (separate from Calmar)
- Average drawdown
- Recovery time
- Expectancy
- Payoff ratio

### 9.2 Schema Validation

Events, trades, and summary schemas are not validated in RunFolderValidator.

### 9.3 Adapter Integration

CLI pipeline uses mock data; real adapter integration requires configuration.

### 9.4 CLI Tests

No automated CLI tests exist.

---

## 10. References

- Phase completion documents: `PHASE_*_COMPLETION_STATUS.md`
- TODO list: `TODO.md`
- Next steps: `NEXT_STEPS.md`
- Agent handoff: `AGENT_HANDOFF.md`
