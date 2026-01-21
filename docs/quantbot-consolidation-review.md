# PRD: QuantBot Consolidation Work - Comprehensive Functionality Review

## Introduction

This document provides a comprehensive review of all individual functionality present in the `/home/memez/backups/quantBot-consolidation-work` repository and itemizes how each feature can be implemented into the Python-based `quantbot-lab` repository. The review follows the PRD template format used in the current repository.

### Context

The `quantBot-consolidation-work` repository is a TypeScript/Node.js-based backtesting platform with extensive features including data ingestion, simulation engines, analytics, optimization, and multiple UI interfaces. The current `quantbot-lab` repository is a Python-only, contract-based backtesting platform focused on reproducibility and research workflows.

### Purpose

This review serves to:

1. Catalog all functionality in the consolidation repository
2. Identify features that align with the Python platform's goals
3. Provide implementation guidance for migrating features
4. Document architectural patterns and design decisions
5. Create a roadmap for feature integration

---

## Goals

### Primary Objectives

1. **Complete Feature Inventory**: Document every functional component in the consolidation repository
2. **Implementation Mapping**: Map each feature to Python implementation patterns
3. **Architecture Alignment**: Ensure proposed implementations align with contract-based, layer-based architecture
4. **Migration Strategy**: Provide clear paths for feature migration
5. **Gap Analysis**: Identify features that should be excluded or deferred

### Business Value

- **Knowledge Transfer**: Complete understanding of existing functionality
- **Informed Decisions**: Clear visibility into what exists and what's needed
- **Reduced Duplication**: Avoid re-implementing features unnecessarily
- **Strategic Planning**: Enable prioritization of feature integration

---

## Repository Structure Analysis

### Package Architecture

The consolidation repository uses a monorepo structure with pnpm workspaces:

```text
packages/
├── core/              # Foundation types, port interfaces (zero deps)
├── utils/             # Shared utilities (logger, EventBus, PythonEngine)
├── storage/           # DuckDB, ClickHouse adapters
├── observability/     # Logging, metrics, error tracking
├── api-clients/       # External API clients (Birdeye, Helius)
├── ohlcv/             # OHLCV data services (offline-only)
├── ingestion/         # Data ingestion (parse exports, generate worklists)
├── jobs/              # Online orchestration (API calls, rate limiting)
├── simulation/        # Pure simulation engine (NO I/O, deterministic)
├── backtest/          # Backtest handlers and policies
├── analytics/         # Analytics engine and metrics
├── workflows/         # Workflow orchestration (coordinates all I/O)
├── cli/               # Command-line interface (thin adapters)
├── api/               # REST API (Fastify-based)
├── lab/               # Lab simulation presets and optimization
├── lab-ui/            # Web UI for lab
├── labcatalog/        # Structured artifact store
├── data-observatory/   # Canonical data models, snapshots, quality checks
└── infra/             # Infrastructure utilities
```

---

## Functional Requirements by Package

### FR-1: Core Package (`@quantbot/core`)

**Description**: Foundation types and port interfaces with zero external dependencies.

**Key Features**:

- Type definitions for all domain entities (Call, Alert, Candle, Trade, etc.)
- Port interfaces (CandleSlicePort, FeatureComputePort, SimulationPort, etc.)
- Core domain models and contracts
- Chain enumeration (Solana, Ethereum, etc.)

**Implementation into Python**:

- **Location**: `quantbot-lab/contracts/`
- **Pattern**: Use Pydantic models for type definitions
- **Port Interfaces**: Use Protocol classes (typing.Protocol) for port definitions
- **Action Items**:
  1. Create `contracts/schemas.py` with Pydantic models for all domain entities
  2. Create `contracts/ports.py` with Protocol definitions for all ports
  3. Map TypeScript types to Python types (DateTime → datetime, etc.)
  4. Ensure all contracts are JSON-serializable for RunSpec storage

**Status**: ✅ Partially implemented (schemas.py exists, needs expansion)

---

### FR-2: Storage Package (`@quantbot/storage`)

**Description**: Storage layer with DuckDB, ClickHouse, and InfluxDB adapters.

**Key Features**:

- DuckDB client for analytics (file-based OLAP)
- ClickHouse client for OHLCV time-series data
- InfluxDB client (legacy, being phased out)
- Storage port implementations (CandleSliceExporter, FeatureComputer, SimulationExecutor)
- Python-driven DuckDB operations via PythonEngine
- Migration system for schema changes

**Implementation into Python**:

- **Location**: `quantbot-lab/adapters/` and `quantbot-lab/dal/`
- **Pattern**: Repository pattern with adapter classes
- **Action Items**:
  1. ✅ **Already Implemented**: `adapters/clickhouse_reader.py` and `adapters/duckdb_reader.py`
  2. Expand `dal/` with repository classes:
     - `alerts_repository.py` (already exists)
     - `candles_repository.py` (already exists)
     - `runs_repository.py` (new)
     - `results_repository.py` (new)
  3. Add migration system similar to TypeScript version
  4. Implement storage port adapters for contract compliance
  5. Add connection pooling and retry logic

**Status**: ✅ Partially implemented (basic adapters exist, needs expansion)

---

### FR-3: OHLCV Package (`@quantbot/ohlcv`)

**Description**: Offline-only OHLCV candle services for simulation and analytics.

**Key Features**:

- OHLCVQueryService for querying candles from ClickHouse
- Gap detection and coverage checks
- OHLCVEngine unified interface
- Storage functions for candles (offline operations)
- Resampling and transformation utilities
- Coverage analysis tools

**Implementation into Python**:

- **Location**: `quantbot-lab/adapters/` and `quantbot-lab/materializer/`
- **Pattern**: Service classes with clear separation of concerns
- **Action Items**:
  1. ✅ **Already Implemented**: Basic ClickHouse reader exists
  2. Enhance `adapters/clickhouse_reader.py` with:
     - Gap detection methods
     - Coverage calculation methods
     - Resampling utilities
  3. Add `materializer/coverage.py` for coverage analysis
  4. Implement `materializer/quality.py` for data quality checks
  5. Add candle validation utilities

**Status**: ✅ Partially implemented (basic functionality exists, needs enhancement)

---

### FR-4: Ingestion Package (`@quantbot/ingestion`)

**Description**: Offline-only data ingestion services for Telegram alerts and OHLCV work planning.

**Key Features**:

- TelegramAlertIngestionService: Parses Telegram exports (offline parsing only)
- TelegramCallIngestionService: Orchestrates full Telegram ingestion workflow
- generateOhlcvWorklist: Generates worklist of OHLCV items to fetch
- OhlcvIngestionService: Orchestrates OHLCV ingestion workflow
- ATH/ATL calculation during ingestion
- Token and caller management

**Implementation into Python**:

- **Location**: `quantbot-lab/ingestion/` (new directory)
- **Pattern**: Service classes with clear interfaces
- **Action Items**:
  1. **Note**: Current PRD explicitly excludes data ingestion (assumes data already exists)
  2. **Decision Point**: Should we implement ingestion or keep it excluded?
  3. If implementing:
     - Create `ingestion/telegram_parser.py` for parsing Telegram exports
     - Create `ingestion/worklist_generator.py` for OHLCV worklist generation
     - Create `ingestion/ath_atl_calculator.py` for ATH/ATL computation
     - Integrate with existing DuckDB adapter
  4. If excluding: Document that ingestion is out of scope per PRD

**Status**: ⚠️ **Out of Scope** per current PRD (data ingestion explicitly excluded)

---

### FR-5: Jobs Package (`@quantbot/jobs`)

**Description**: Online orchestration for API calls and rate limiting.

**Key Features**:

- OhlcvFetchJob: Fetches OHLCV data from Birdeye API
- MarketDataIngestionService: Orchestrates market data ingestion
- OHLCVBackfillService: Backfills missing OHLCV data
- Rate limiting and retry logic
- Batch processing utilities

**Implementation into Python**:

- **Location**: `quantbot-lab/jobs/` (new directory, if needed)
- **Pattern**: Job classes with rate limiting decorators
- **Action Items**:
  1. **Note**: Current PRD explicitly excludes data fetching (assumes data already exists)
  2. **Decision Point**: Should we implement API fetching or keep it excluded?
  3. If implementing:
     - Create `jobs/ohlcv_fetcher.py` for Birdeye API integration
     - Create `jobs/rate_limiter.py` for rate limiting
     - Create `jobs/backfill_service.py` for backfilling missing data
  4. If excluding: Document that API fetching is out of scope per PRD

**Status**: ⚠️ **Out of Scope** per current PRD (data fetching explicitly excluded)

---

### FR-6: Simulation Package (`@quantbot/simulation`)

**Description**: Pure simulation engine with NO I/O, deterministic execution.

**Key Features**:

- Core simulation engine (StrategyEngine, TradeLifecycle)
- Execution models (perfect fill, fixed slippage, latency models)
- Indicators (Ichimoku, MACD, RSI, moving averages)
- Signals (evaluator, ladder, presets)
- Position management (position, portfolio)
- Overlay simulation for backtesting
- Causal accessor pattern (prevents lookahead)
- Execution model factory
- Risk models and cost models

**Implementation into Python**:

- **Location**: `quantbot-lab/simulator/`
- **Pattern**: Pure functions with clear interfaces, plugin system
- **Action Items**:
  1. ✅ **Already Implemented**: Basic simulator structure exists
  2. Enhance `simulator/replay.py` with:
     - Execution model support (perfect fill, slippage models)
     - Latency simulation
     - Cost models (fees, slippage)
  3. Add `simulator/execution/` with execution model plugins:
     - `perfect_fill.py`
     - `fixed_slippage.py`
     - `latency_model.py`
  4. Add `simulator/fills/` with fill model plugins (per PRD)
  5. Implement causal accessor pattern (Time Fence API equivalent)
  6. Add position management (`simulator/state.py` already exists, enhance it)
  7. Add risk models and circuit breakers

**Status**: ✅ Partially implemented (basic simulator exists, needs enhancement)

---

### FR-7: Backtest Package (`@quantbot/backtest`)

**Description**: Caller-centric backtesting lab with three-layer design.

**Key Features**:

- **Truth Layer**: Path-only backtesting (computes raw path metrics)
- **Policy Layer**: Policy execution on paths (applies trading policies)
- **Optimization Layer**: Grid search for optimal policies
- Path metrics computation (2x/3x/4x hits, drawdowns, time-to-multiples)
- Policy executor (fixed-stop, time-stop, trailing-stop, ladder)
- Policy optimizer with scoring function
- Caller truth leaderboard
- DuckDB persistence for results
- Coverage and planning utilities

**Implementation into Python**:

- **Location**: `quantbot-lab/simulator/` and `quantbot-lab/metrics/`
- **Pattern**: Three-layer architecture with clear separation
- **Action Items**:
  1. **Truth Layer**:
     - Create `simulator/path_metrics.py` for computing path metrics
     - Implement path-only mode in `simulator/replay.py`
     - Add path metrics to `metrics/base.py`
  2. **Policy Layer**:
     - Enhance `simulator/execution/` with policy execution plugins
     - Add policy types: fixed-stop, trailing-stop, ladder exits
     - Implement policy executor that replays candles
  3. **Optimization Layer**:
     - Create `simulator/optimization/` directory
     - Implement `grid_search.py` for parameter optimization
     - Implement `scoring.py` with hard contract scoring function
     - Add constraint validation
  4. **Reporting**:
     - Add caller leaderboard to `reports/summary.py`
     - Implement truth leaderboard queries
     - Add policy comparison utilities

**Status**: ⚠️ **Not Implemented** (key feature to add)

---

### FR-8: Analytics Package (`@quantbot/analytics`)

**Description**: Historical analytics and performance metrics.

**Key Features**:

- AnalyticsEngine: Main orchestration
- Call performance metrics (win rate, avg multiple, etc.)
- Caller statistics aggregation
- ATH/ATL distributions
- Dashboard summaries
- Period metrics calculation
- Call data loading and aggregation

**Implementation into Python**:

- **Location**: `quantbot-lab/metrics/` and `quantbot-lab/reports/`
- **Pattern**: Engine class with aggregation methods
- **Action Items**:
  1. ✅ **Already Implemented**: Basic metrics exist in `metrics/base.py`
  2. Enhance `metrics/` with:
     - Caller-level aggregation
     - ATH/ATL distribution calculations
     - Period metrics (daily, weekly, monthly)
     - Win rate and performance statistics
  3. Expand `reports/summary.py` with:
     - Dashboard summary generation
     - Caller leaderboard
     - Performance distribution charts
  4. Add `metrics/analytics_engine.py` for orchestration

**Status**: ✅ Partially implemented (basic metrics exist, needs expansion)

---

### FR-9: Workflows Package (`@quantbot/workflows`)

**Description**: Workflow orchestration layer that coordinates all I/O.

**Key Features**:

- runSimulation workflow: Orchestrates full simulation workflow
- WorkflowContext: Dependency injection container
- Strategy retrieval and validation
- Call data fetching
- OHLCV candle retrieval
- Simulation execution coordination
- Results persistence
- Error handling and aggregation

**Implementation into Python**:

- **Location**: `quantbot-lab/cli/pipeline.py` (already exists)
- **Pattern**: Workflow functions with context objects
- **Action Items**:
  1. ✅ **Already Implemented**: `cli/pipeline.py` has workflow orchestration
  2. Enhance `cli/pipeline.py` with:
     - Better error handling and aggregation
     - Per-call error handling (don't fail entire run)
     - Workflow context pattern for dependency injection
     - Strategy validation before execution
  3. Add workflow utilities:
     - `cli/workflows/context.py` for dependency injection
     - `cli/workflows/validation.py` for input validation
     - `cli/workflows/error_handling.py` for error aggregation

**Status**: ✅ Partially implemented (basic workflow exists, needs enhancement)

---

### FR-10: CLI Package (`@quantbot/cli`)

**Description**: Command-line interface with thin adapters.

**Key Features**:

- Typer-based CLI commands
- Interactive CLI with Ink (React-like TUI)
- Command definitions for all workflows
- Validation and error handling
- Progress indicators
- Strategy management commands
- Backtest commands (path-only, policy, optimize)
- Results querying commands

**Implementation into Python**:

- **Location**: `quantbot-lab/cli/`
- **Pattern**: Typer commands with clear structure
- **Action Items**:
  1. ✅ **Already Implemented**: Basic CLI structure exists
  2. Expand `cli/main.py` with additional commands:
     - `backtest path-only` - Run truth layer backtest
     - `backtest policy` - Run policy backtest
     - `backtest optimize` - Run optimization
     - `results truth-leaderboard` - View truth leaderboard
     - `results compare` - Compare runs
  3. Add interactive mode using Textual (Python TUI framework)
  4. Enhance validation and error messages
  5. Add progress bars for long-running operations

**Status**: ✅ Partially implemented (basic CLI exists, needs expansion)

---

### FR-11: API Package (`@quantbot/api`)

**Description**: REST API using FastAPI.

**Key Features**:

- Health check endpoints
- OHLCV statistics endpoints
- Simulation run endpoints (create, list, get details)
- OpenAPI/Swagger documentation
- Request validation with Zod schemas
- Error handling middleware

**Implementation into Python**:

- **Location**: `quantbot-lab/api/` (new directory)
- **Pattern**: FastAPI routes with Pydantic models
- **Action Items**:
  1. **Note**: Current PRD lists API as optional (FastAPI)
  2. Create `api/main.py` with FastAPI app
  3. Add endpoints:
     - `GET /health` - Health check
     - `POST /api/backtest/run` - Create backtest run
     - `GET /api/backtest/runs` - List runs
     - `GET /api/backtest/runs/{run_id}` - Get run details
     - `GET /api/backtest/runs/{run_id}/results` - Get results
     - `POST /api/backtest/runs/{run_id}/reproduce` - Reproduce run
  4. Add OpenAPI documentation
  5. Add request validation with Pydantic
  6. Add error handling middleware

**Status**: ⚠️ **Not Implemented** (optional per PRD)

---

### FR-12: Lab Package (`@quantbot/lab`)

**Description**: Research lab package with feature computation, strategy compilation, simulation, and optimization.

**Key Features**:

- Feature computation (indicator registry, feature set compilation, caching)
- Strategy compilation (graph-based compilation, condition evaluation)
- Simulation kernel (pure compute engine)
- Risk engine (risk management, circuit breakers)
- Optimization (grid search, random search, parameter space exploration)
- Metrics (stability scoring, performance metrics)
- Rolling windows (time-windowed execution)
- Self-contained web UI (Fastify-based)

**Implementation into Python**:

- **Location**: `quantbot-lab/features/`, `quantbot-lab/signals/`, `quantbot-lab/simulator/`
- **Pattern**: Plugin system with registry
- **Action Items**:
  1. ✅ **Already Implemented**: Feature plugin system exists
  2. Enhance `features/` with:
     - Feature set compilation
     - Feature caching
     - Feature registry with versioning
  3. Enhance `signals/` with:
     - Strategy compilation (graph-based)
     - Condition evaluation engine
  4. Add `simulator/risk_engine.py` for:
     - Risk management
     - Circuit breakers
     - Position sizing
  5. Add `simulator/optimization/` with:
     - Grid search implementation
     - Random search
     - Parameter space exploration
  6. Add stability scoring to `metrics/`

**Status**: ✅ Partially implemented (plugin system exists, needs enhancement)

---

### FR-13: Lab Catalog Package (`@quantbot/labcatalog`)

**Description**: Structured artifact store inspired by Nautilus Data Catalog.

**Key Features**:

- Content-addressed storage (hash-based IDs)
- Slice manifests (deterministic IDs from spec + content)
- Run storage with artifacts
- Queryable catalog with stable paths
- File system adapter pattern
- Catalog API (putSlice, getSlice, putRun, listRuns)

**Implementation into Python**:

- **Location**: `quantbot-lab/artifacts/` (already exists)
- **Pattern**: Catalog class with adapter pattern
- **Action Items**:
  1. ✅ **Already Implemented**: Basic artifact management exists
  2. Enhance `artifacts/` with:
     - Content-addressed storage (hash-based paths)
     - Catalog manifest system
     - Slice manifest storage
     - Run artifact organization
  3. Add `artifacts/catalog.py` for catalog API
  4. Add `artifacts/manifest.py` for manifest generation
  5. Implement stable path generation

**Status**: ✅ Partially implemented (basic artifacts exist, needs enhancement)

---

### FR-14: Data Observatory Package (`@quantbot/data-observatory`)

**Description**: Canonical data models, snapshots, and quality checks.

**Key Features**:

- Canonical data model (unified event schemas)
- Snapshotting system (time machine for data, reproducible slices)
- Pipeline reliability (raw append-only store, canonical transforms)
- Data quality checks (coverage tooling, anomaly detection)
- Deterministic reader for snapshots
- Snapshot storage (DuckDB-based)

**Implementation into Python**:

- **Location**: `quantbot-lab/materializer/` and `quantbot-lab/contracts/`
- **Pattern**: Snapshot manager with storage adapters
- **Action Items**:
  1. Enhance `materializer/` with:
     - Snapshot creation utilities
     - Content hash generation for snapshots
     - Snapshot storage in DuckDB
  2. Add `materializer/snapshots.py` for:
     - Snapshot manager class
     - Snapshot creation from RunSpec
     - Snapshot retrieval
  3. Add `materializer/quality.py` for:
     - Data quality checks
     - Coverage analysis
     - Anomaly detection
  4. Enhance `contracts/schemas.py` with canonical event schemas

**Status**: ⚠️ **Not Implemented** (valuable feature to add)

---

### FR-15: Observability Package (`@quantbot/observability`)

**Description**: Logging, metrics, and error tracking.

**Key Features**:

- Structured logging (Winston-based)
- Metrics collection
- Error tracking
- Log aggregation
- Performance monitoring

**Implementation into Python**:

- **Location**: `quantbot-lab/observability/` (new directory)
- **Pattern**: Logger classes with structured logging
- **Action Items**:
  1. Create `observability/logging.py` with:
     - Structured logging using Python logging
     - JSON formatter for structured logs
     - Log levels and filtering
  2. Add `observability/metrics.py` for:
     - Metrics collection
     - Performance monitoring
     - Run-scoped metrics
  3. Add `observability/errors.py` for:
     - Error tracking
     - Error aggregation
     - Error reporting

**Status**: ⚠️ **Not Implemented** (basic logging exists, needs enhancement)

---

### FR-16: API Clients Package (`@quantbot/api-clients`)

**Description**: External API clients (Birdeye, Helius).

**Key Features**:

- Birdeye API client (OHLCV data fetching)
- Helius API client (Solana blockchain data)
- Rate limiting
- Retry logic
- Error handling

**Implementation into Python**:

- **Location**: `quantbot-lab/api_clients/` (new directory, if needed)
- **Pattern**: Client classes with rate limiting
- **Action Items**:
  1. **Note**: Current PRD explicitly excludes data fetching
  2. **Decision Point**: Should we implement API clients or keep excluded?
  3. If implementing:
     - Create `api_clients/birdeye.py` for Birdeye API
     - Create `api_clients/helius.py` for Helius API
     - Add rate limiting decorators
     - Add retry logic
  4. If excluding: Document that API clients are out of scope

**Status**: ⚠️ **Out of Scope** per current PRD (data fetching excluded)

---

### FR-17: Parameter Island Gates Workflow (CRITICAL - Defining Feature)

**Description**: Automated 5-phase optimization workflow that systematically discovers, clusters, validates, and selects optimal parameters. **This is the defining automation feature that eliminates all manual handling.**

**Key Features**:

- **Phase 1: Discovery** - Random search with walk-forward validation
  - Samples N random parameter combinations
  - Evaluates with walk-forward validation (train/test splits)
  - Computes robust scores (median TestR, DD penalties, stress penalties)
  - Applies feasibility gates (hard requirements for tradeability)
  - Prunes candidates that fail gates
  - Stores all trials to DuckDB trial ledger

- **Phase 2: Clustering** - Parameter island formation
  - Clusters top candidates into 2-4 parameter islands
  - Each island represents distinct region of parameter space
  - Prevents overfitting to single parameter set
  - Stores island metadata (centroid, members, statistics)

- **Phase 3: Champion Selection** - One champion per island
  - Selects best candidate from each island
  - Prefers candidates that pass gates
  - Stores champions to DuckDB

- **Phase 4: Stress Validation** - Stress lane matrix
  - Runs champions through multiple stress lanes:
    - baseline: Normal execution
    - worse: Elevated costs
    - ugly: Extreme slippage
    - latency_1: Entry delay
    - gap_model: Conservative stop fills
  - Re-runs backtests with modified execution parameters
  - Computes lane scores for each champion
  - Stores lane results (enables resume on failure)

- **Phase 5: Final Selection** - Maximin winner
  - Computes validation score (min of all lane scores = maximin)
  - Selects winner that performs best in worst-case scenario
  - Ensures anti-fragility

**Additional Features**:

- **Fully Automated**: No manual intervention - runs all phases sequentially
- **Resumable**: Can resume from any phase if interrupted (tracks phase status)
- **Gate-Based Pruning**: Automatically prunes candidates that fail feasibility gates
- **Island Clustering**: Groups similar parameters to avoid overfitting
- **Stress Testing**: Validates robustness across multiple execution scenarios
- **Maximin Selection**: Ensures winner performs well even in worst-case conditions
- **Audit Trail**: Complete phase tracking and results stored in DuckDB

**Implementation into Python**:

- **Location**: `quantbot-lab/simulator/optimization/`
- **Pattern**: Phase-based workflow with DuckDB persistence
- **Action Items**:
  1. Create `simulator/optimization/workflow.py` - Main orchestrator for 5-phase workflow
  2. Create `simulator/optimization/discovery.py` - Phase 1: Random search + gates
  3. Create `simulator/optimization/clustering.py` - Phase 2: Parameter island formation
  4. Create `simulator/optimization/champions.py` - Phase 3: Champion selection
  5. Create `simulator/optimization/stress_lanes.py` - Phase 4: Stress lane validation
  6. Create `simulator/optimization/selection.py` - Phase 5: Maximin selection
  7. Create `simulator/optimization/gates.py` - Feasibility gate checking
  8. Create `simulator/optimization/ledger.py` - DuckDB persistence (phases, islands, champions, lane results)
  9. Create `simulator/optimization/robust_scoring.py` - Robust score computation
  10. Add CLI command: `backtest optimize --mode island-gates`
  11. Add resumability support (check phase status, resume from last incomplete phase)
  12. Add stress lane presets (basic, full, extended, adversarial)

**Status**: ⚠️ **Not Implemented** (CRITICAL feature - this is the defining automation feature)

---

## Key Architectural Patterns

### Pattern 1: Three-Layer Backtesting Architecture

**Description**: Truth Layer → Policy Layer → Optimization Layer

**Implementation**:

- **Truth Layer**: Path-only backtesting that computes raw metrics
- **Policy Layer**: Policy execution on paths with candle replay
- **Optimization Layer**: Grid search for optimal policies

**Python Implementation**:

```python
# Truth Layer
def run_path_only(run_spec: RunSpec) -> PathMetrics:
    # Compute raw path metrics without policies
    pass

# Policy Layer
def run_policy_backtest(run_spec: RunSpec, policy: Policy) -> PolicyResults:
    # Apply policy to paths
    pass

# Optimization Layer
def optimize_policies(run_spec: RunSpec, constraints: Constraints) -> OptimalPolicy:
    # Grid search for best policy
    pass
```

**Status**: ⚠️ **Not Implemented** (key architectural pattern to add)

---

### Pattern 2: Plugin System

**Description**: Modular plugin architecture for features, signals, execution policies, fill models, and metrics.

**Implementation**:

- FeaturePlugin: Add feature columns to candles
- SignalPlugin: Generate trading signals
- ExecutionPolicyPlugin: Execute position management
- FillModelPlugin: Determine fill prices/quantities
- MetricPlugin: Compute custom metrics

**Python Implementation**:

```python
# Already implemented in quantbot-lab
from features.base import FeaturePlugin
from signals.base import SignalPlugin
from simulator.execution.base import ExecutionPolicyPlugin
from simulator.fills.base import FillModelPlugin
from metrics.base import MetricPlugin
```

**Status**: ✅ **Implemented** (plugin system exists)

---

### Pattern 3: Causal Accessor / Time Fence API

**Description**: Prevents lookahead by only exposing current row and rolling windows.

**Implementation**:

- Context object that wraps data access
- Only exposes current row and windows ending at current index
- Physically prevents future data access

**Python Implementation**:

```python
class TimeFence:
    def __init__(self, candles: pd.DataFrame, current_idx: int):
        self._candles = candles
        self._current_idx = current_idx
    
    @property
    def current(self) -> pd.Series:
        return self._candles.iloc[self._current_idx]
    
    def window(self, window_size: int) -> pd.DataFrame:
        start = max(0, self._current_idx - window_size + 1)
        return self._candles.iloc[start:self._current_idx + 1]
    
    # No access to future rows
```

**Status**: ⚠️ **Not Implemented** (critical for correctness)

---

### Pattern 4: Workflow Orchestration

**Description**: High-level workflows that coordinate I/O and business logic.

**Implementation**:

- WorkflowContext for dependency injection
- Workflow functions that orchestrate steps
- Error handling and aggregation
- Validation before execution

**Python Implementation**:

```python
class WorkflowContext:
    def __init__(self):
        self.clock = Clock()
        self.logger = Logger()
        self.repos = Repositories()
        self.ohlcv = OHLCVService()
        self.simulator = Simulator()

def run_simulation(spec: SimulationSpec, context: WorkflowContext) -> Results:
    # Orchestrate simulation workflow
    pass
```

**Status**: ✅ **Partially Implemented** (basic workflow exists)

---

### Pattern 5: Content-Addressed Storage

**Description**: Hash-based IDs for artifacts enable deduplication and reproducibility.

**Implementation**:

- Generate deterministic IDs from content + spec
- Store artifacts at hash-based paths
- Enable cacheability and deduplication

**Python Implementation**:

```python
def generate_artifact_id(spec: RunSpec, content_hash: str) -> str:
    combined = json.dumps(spec.dict(), sort_keys=True) + content_hash
    return hashlib.sha256(combined.encode()).hexdigest()
```

**Status**: ✅ **Partially Implemented** (fingerprints exist, needs enhancement)

---

### Pattern 6: Parameter Island Gates Workflow (CRITICAL FEATURE)

**Description**: Automated 5-phase optimization workflow that systematically runs iterations, applies gates (feasibility requirements), clusters candidates into parameter islands, selects champions, validates through stress lanes, and selects the maximin winner. **This is a defining feature that eliminates all manual handling.**

**Implementation**:

The workflow consists of 5 automated phases:

1. **Phase 1: Discovery** - Random search with walk-forward validation
   - Samples N random parameter combinations (e.g., TP/SL multipliers)
   - Evaluates each with walk-forward validation (train/test splits)
   - Computes robust scores (median TestR, DD penalties, stress penalties)
   - Applies feasibility gates (hard requirements):
     - `p75_dd_pre2x <= 60%` (hard gate)
     - `median_dd_pre2x <= 35%` (preferred)
     - `hit2x_pct >= 35%` (preferred)
   - Prunes candidates that fail gates
   - Stores all trials to DuckDB trial ledger

2. **Phase 2: Clustering** - Parameter island formation
   - Takes top N candidates (e.g., top 30 by robust score)
   - Clusters into 2-4 parameter islands using K-means on parameter space
   - Each island represents a distinct region of parameter space
   - Stores island metadata (centroid, members, statistics)

3. **Phase 3: Champion Selection** - One champion per island
   - Selects best candidate from each island (preferring those that pass gates)
   - Champions represent the best parameters in each island region
   - Stores champions to DuckDB

4. **Phase 4: Stress Validation** - Stress lane matrix
   - Runs each champion through multiple stress lanes:
     - **baseline**: Normal execution (fees=50bps, slippage=100bps)
     - **worse**: Elevated costs (fees=75bps, slippage=150bps)
     - **ugly**: Extreme slippage (slippage=200bps)
     - **latency_1**: +1 candle entry delay
     - **gap_model**: Conservative stop fills (25% gap probability, 2x loss multiplier)
   - Each lane re-runs backtest with modified execution parameters
   - Computes lane scores (TestR for each lane)
   - Stores lane results to DuckDB (enables resume on failure)

5. **Phase 5: Final Selection** - Maximin winner
   - Computes validation score for each champion (min of all lane scores = maximin)
   - Ranks champions by validation score
   - Selects winner that performs best in worst-case scenario (anti-fragility)
   - Stores final selection and validation results

**Key Features**:

- **Fully Automated**: No manual intervention required - runs all phases sequentially
- **Resumable**: Can resume from any phase if interrupted (tracks phase status in DuckDB)
- **Gate-Based Pruning**: Automatically prunes candidates that fail feasibility gates
- **Island Clustering**: Groups similar parameters to avoid overfitting to single parameter set
- **Stress Testing**: Validates robustness across multiple execution scenarios
- **Maximin Selection**: Ensures winner performs well even in worst-case conditions
- **Audit Trail**: Complete phase tracking and results stored in DuckDB

**Python Implementation**:

```python
# Phase 1: Discovery
def run_discovery_phase(config: OptimizationConfig) -> List[Candidate]:
    candidates = []
    for trial in range(config.n_trials):
        params = sample_random_params(config)
        result = evaluate_with_walk_forward(params, config)
        robust_score = compute_robust_score(result)
        passes_gates = check_gates(result)
        if passes_gates or config.keep_all:
            candidates.append(Candidate(params, result, robust_score, passes_gates))
    return candidates

# Phase 2: Clustering
def run_clustering_phase(candidates: List[Candidate], n_clusters: int) -> List[ParameterIsland]:
    top_candidates = sorted(candidates, key=lambda c: c.robust_score, reverse=True)[:30]
    islands = cluster_parameters(top_candidates, n_clusters=n_clusters)
    return islands

# Phase 3: Champion Selection
def run_champion_selection_phase(islands: List[ParameterIsland]) -> List[IslandChampion]:
    champions = []
    for island in islands:
        champion = extract_island_champion(island, prefer_passing_gates=True)
        champions.append(champion)
    return champions

# Phase 4: Stress Validation
def run_stress_validation_phase(champions: List[IslandChampion], stress_lanes: List[StressLane]) -> List[ChampionValidationResult]:
    validated = []
    for champion in champions:
        lane_results = {}
        for lane in stress_lanes:
            result = run_backtest_with_lane(champion.params, lane)
            lane_results[lane.name] = result
        validation_score = min(lane_results.values())  # Maximin
        validated.append(ChampionValidationResult(champion, lane_results, validation_score))
    return validated

# Phase 5: Final Selection
def run_final_selection_phase(validated: List[ChampionValidationResult]) -> IslandChampion:
    winner = max(validated, key=lambda v: v.validation_score)
    return winner.champion

# Main workflow orchestrator
def run_parameter_island_gates_workflow(config: OptimizationConfig) -> OptimizationResult:
    # Phase 1: Discovery
    candidates = run_discovery_phase(config)
    
    # Phase 2: Clustering
    islands = run_clustering_phase(candidates, config.n_clusters)
    
    # Phase 3: Champion Selection
    champions = run_champion_selection_phase(islands)
    
    # Phase 4: Stress Validation
    stress_lanes = get_stress_lanes(config.stress_lanes_preset)
    validated = run_stress_validation_phase(champions, stress_lanes)
    
    # Phase 5: Final Selection
    winner = run_final_selection_phase(validated)
    
    return OptimizationResult(winner, islands, validated)
```

**Implementation into Python**:

- **Location**: `quantbot-lab/simulator/optimization/`
- **Pattern**: Phase-based workflow with DuckDB persistence for resumability
- **Action Items**:
  1. Create `simulator/optimization/workflow.py` with 5-phase orchestrator
  2. Create `simulator/optimization/discovery.py` for Phase 1 (random search + gates)
  3. Create `simulator/optimization/clustering.py` for Phase 2 (parameter islands)
  4. Create `simulator/optimization/champions.py` for Phase 3 (champion selection)
  5. Create `simulator/optimization/stress_lanes.py` for Phase 4 (stress validation)
  6. Create `simulator/optimization/selection.py` for Phase 5 (maximin selection)
  7. Create `simulator/optimization/gates.py` for feasibility gate checking
  8. Create `simulator/optimization/ledger.py` for DuckDB persistence (phases, islands, champions, lane results)
  9. Add CLI command: `backtest optimize --mode island-gates`
  10. Add resumability support (check phase status, resume from last incomplete phase)

**Status**: ⚠️ **Not Implemented** (CRITICAL feature to add - this is the defining automation feature)

---

## Feature Implementation Priority

### Priority 1: Core Backtesting Features (Critical)

1. **Parameter Island Gates Workflow** (FR-17) ⭐ **DEFINING FEATURE**
   - Automated 5-phase optimization workflow
   - Discovery → Clustering → Champion Selection → Stress Validation → Final Selection
   - Gate-based pruning, island clustering, stress testing, maximin selection
   - Fully automated, resumable, eliminates all manual handling
   - **Effort**: Very High
   - **Value**: CRITICAL - This is the defining automation feature

2. **Three-Layer Backtesting Architecture** (FR-7)
   - Truth layer (path-only backtesting)
   - Policy layer (policy execution)
   - Optimization layer (grid search)
   - **Effort**: High
   - **Value**: Critical for caller-centric backtesting

3. **Causal Accessor / Time Fence API** (Pattern 3)
   - Prevents lookahead violations
   - Ensures correctness
   - **Effort**: Medium
   - **Value**: Critical for correctness

4. **Execution Models** (FR-6 enhancement)
   - Perfect fill model
   - Fixed slippage model
   - Latency models
   - **Effort**: Medium
   - **Value**: High for realistic simulation

5. **Policy System** (FR-7 enhancement)
   - Fixed-stop policies
   - Trailing-stop policies
   - Ladder exit policies
   - **Effort**: Medium
   - **Value**: High for strategy testing

### Priority 2: Analytics and Reporting (High Value)

1. **Enhanced Analytics** (FR-8 enhancement)
   - Caller-level aggregation
   - ATH/ATL distributions
   - Period metrics
   - **Effort**: Medium
   - **Value**: High for analysis

2. **Truth Leaderboard** (FR-7 enhancement)
   - Per-caller path metrics
   - Caller comparison
   - **Effort**: Low
   - **Value**: High for caller evaluation

3. **Policy Optimization** (FR-7 enhancement)
   - Grid search implementation
   - Scoring function with constraints
   - **Effort**: High
   - **Value**: High for finding optimal policies

### Priority 3: Infrastructure and Quality (Medium Priority)

1. **Data Observatory** (FR-14)
   - Snapshotting system
   - Data quality checks
   - **Effort**: Medium
   - **Value**: Medium for reproducibility

2. **Enhanced Artifact Management** (FR-13 enhancement)
   - Content-addressed storage
   - Catalog system
   - **Effort**: Medium
   - **Value**: Medium for organization

3. **Observability** (FR-15)
    - Structured logging
    - Metrics collection
    - **Effort**: Low
    - **Value**: Medium for debugging

### Priority 4: Optional Features (Low Priority)

1. **REST API** (FR-11)
    - FastAPI implementation
    - OpenAPI documentation
    - **Effort**: Medium
    - **Value**: Low (optional per PRD)

2. **Interactive CLI** (FR-10 enhancement)
    - Textual TUI
    - Interactive mode
    - **Effort**: Medium
    - **Value**: Low (nice to have)

### Out of Scope (Per PRD)

- **Data Ingestion** (FR-4): Explicitly excluded
- **API Fetching** (FR-5, FR-16): Explicitly excluded
- **Real-time Monitoring**: Out of scope
- **Web UI**: Optional, not required

---

## Implementation Roadmap

### Phase 1: Parameter Island Gates Workflow (Weeks 1-6) ⭐ **HIGHEST PRIORITY**

**Goal**: Implement the defining automation feature - automated 5-phase optimization workflow

1. **Week 1**: Discovery Phase
   - Implement random search with walk-forward validation
   - Add robust scoring (median TestR, DD penalties, stress penalties)
   - Implement feasibility gates (p75_dd, median_dd, hit2x_pct)
   - Add gate-based pruning
   - Create DuckDB trial ledger schema

2. **Week 2**: Clustering Phase
   - Implement parameter island clustering (K-means on parameter space)
   - Add island metadata storage
   - Create island visualization/printing utilities

3. **Week 3**: Champion Selection Phase
   - Implement champion extraction from islands
   - Add preference for gate-passing candidates
   - Store champions to DuckDB

4. **Week 4**: Stress Validation Phase
   - Implement stress lane system (baseline, worse, ugly, latency, gap_model)
   - Add lane result storage (enables resume)
   - Create lane score computation

5. **Week 5**: Final Selection Phase
   - Implement maximin selection (min of all lane scores)
   - Add validation result storage
   - Create winner selection logic

6. **Week 6**: Workflow Orchestration & CLI
   - Create 5-phase workflow orchestrator
   - Add resumability support (check phase status, resume from last phase)
   - Add CLI command: `backtest optimize --mode island-gates`
   - Add stress lane presets (basic, full, extended, adversarial)
   - Add comprehensive testing

### Phase 2: Core Backtesting (Weeks 7-10)

**Goal**: Implement three-layer backtesting architecture

1. **Week 7**: Truth Layer
   - Implement path metrics computation
   - Add path-only mode to simulator
   - Create path metrics schema

2. **Week 8**: Policy Layer
   - Implement policy executor
   - Add policy types (fixed-stop, trailing-stop, ladder)
   - Add policy execution to simulator

3. **Week 9**: Causal Accessor
   - Implement Time Fence API
   - Update plugins to use Time Fence
   - Add validation for lookahead prevention

4. **Week 10**: Testing and Integration
   - Add tests for three-layer architecture
   - Integrate with existing CLI
   - Validate correctness

### Phase 2: Execution Models and Policies (Weeks 5-6)

**Goal**: Add realistic execution models and policy system

1. **Week 5**: Execution Models
   - Implement perfect fill model
   - Implement fixed slippage model
   - Add latency simulation

2. **Week 6**: Policy System
   - Implement policy types
   - Add policy executor
   - Integrate with simulator

### Phase 3: Analytics and Optimization (Weeks 7-9)

**Goal**: Enhanced analytics and optimization capabilities

1. **Week 7**: Enhanced Analytics
   - Add caller-level aggregation
   - Implement ATH/ATL distributions
   - Add period metrics

2. **Week 8**: Truth Leaderboard
   - Implement truth leaderboard queries
   - Add caller comparison utilities
   - Integrate with reports

3. **Week 9**: Policy Optimization
   - Implement grid search
   - Add scoring function with constraints
   - Add optimization CLI commands

### Phase 4: Infrastructure (Weeks 10-12)

**Goal**: Improve infrastructure and quality

1. **Week 10**: Data Observatory
   - Implement snapshotting system
   - Add data quality checks
   - Integrate with materializer

2. **Week 11**: Enhanced Artifacts
   - Implement content-addressed storage
   - Add catalog system
   - Enhance artifact management

3. **Week 12**: Observability
   - Add structured logging
   - Implement metrics collection
   - Add error tracking

---

## Migration Considerations

### TypeScript to Python Mapping

| TypeScript | Python | Notes |
| ---------- | ------ | ----- |
| `DateTime` (Luxon) | `datetime` (datetime) | Use timezone-aware datetimes |
| `BigInt` | `int` | Python int handles large numbers |
| `Map<K, V>` | `Dict[K, V]` | Use typing.Dict |
| `Array<T>` | `List[T]` | Use typing.List |
| `Promise<T>` | `Coroutine[T]` | Use async/await |
| `interface` | `Protocol` | Use typing.Protocol |
| `class` | `class` | Similar, use dataclasses/Pydantic |
| `enum` | `Enum` | Use enum.Enum |

### Architectural Patterns

1. **Ports & Adapters**: Use Protocol classes in Python
2. **Dependency Injection**: Use context objects (WorkflowContext)
3. **Plugin System**: Already implemented, enhance as needed
4. **Repository Pattern**: Use repository classes for data access
5. **Service Layer**: Use service classes for business logic

### Data Storage

1. **DuckDB**: Already using DuckDB, enhance as needed
2. **ClickHouse**: Already using ClickHouse, enhance as needed
3. **Parquet**: Already using Parquet, enhance schema management

### Testing Strategy

1. **Unit Tests**: Test individual functions and classes
2. **Integration Tests**: Test workflows end-to-end
3. **Property Tests**: Test invariants and properties
4. **Golden Tests**: Test against known good outputs
5. **Regression Tests**: Ensure reproducibility

---

## Success Criteria

### Functional Success

1. ✅ Three-layer backtesting architecture implemented
2. ✅ Causal accessor prevents lookahead violations
3. ✅ Execution models support realistic simulation
4. ✅ Policy system enables strategy testing
5. ✅ Analytics provide caller-level insights
6. ✅ Optimization finds optimal policies

### Quality Success

1. ✅ All features have unit tests (>80% coverage)
2. ✅ Integration tests cover workflows
3. ✅ Property tests validate invariants
4. ✅ Golden tests ensure reproducibility
5. ✅ Documentation is complete

### Performance Success

1. ✅ Path-only backtest completes in < 5 minutes for 1000 alerts
2. ✅ Policy backtest completes in < 10 minutes for 1000 alerts
3. ✅ Optimization completes in < 1 hour for standard search space
4. ✅ Memory usage < 2GB for standard datasets

---

## Open Questions

1. **Data Ingestion**: Should we implement ingestion despite PRD exclusion?
2. **API Fetching**: Should we implement API clients despite PRD exclusion?
3. **REST API**: Should we prioritize REST API implementation?
4. **Web UI**: Should we implement web UI or keep CLI-only?
5. **Execution Models**: Which execution models are highest priority?
6. **Policy Types**: Which policy types are most important?
7. **Optimization**: What optimization algorithms should we support?
8. **Analytics**: What analytics are most valuable for users?

---

## Conclusion

This review provides a comprehensive inventory of functionality in the `quantBot-consolidation-work` repository and maps each feature to implementation strategies for the Python-based `quantbot-lab` repository. The review identifies:

- **Critical Features**: Three-layer backtesting, causal accessor, execution models, policy system
- **High-Value Features**: Enhanced analytics, truth leaderboard, policy optimization
- **Infrastructure Features**: Data observatory, enhanced artifacts, observability
- **Out-of-Scope Features**: Data ingestion, API fetching (per PRD)

The implementation roadmap provides a phased approach to integrating these features while maintaining the contract-based, reproducible architecture of the Python platform.
