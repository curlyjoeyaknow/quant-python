"""Core domain types and schemas.

This module defines the core domain types used throughout the platform:
- Alert: Trading signal from a caller
- Candle: OHLCV candle data
- RunSpec: Complete backtest specification
- Event: Trade events (fills, stops, position updates, signals)
- CoverageReport: Data quality report
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, field_validator


class Alert(BaseModel):
    """Alert: A trading signal from a caller."""

    id: str = Field(..., description="Unique alert identifier")
    caller_name: str = Field(..., description="Name of the caller that generated the alert")
    mint: str = Field(..., description="Token mint address")
    alert_timestamp: datetime = Field(..., description="Timestamp when alert was generated (UTC)")
    side: str = Field(..., description="Trade side: 'buy' or 'sell'")
    raw_payload: Dict[str, Any] = Field(default_factory=dict, description="Raw alert payload")

    @field_validator("side")
    @classmethod
    def validate_side(cls, v: str) -> str:
        """Validate side is 'buy' or 'sell'."""
        if v.lower() not in ["buy", "sell"]:
            raise ValueError(f"side must be 'buy' or 'sell', got '{v}'")
        return v.lower()


class Candle(BaseModel):
    """OHLCV candle data."""

    timestamp: datetime = Field(..., description="Candle timestamp (UTC)")
    open: float = Field(..., description="Opening price")
    high: float = Field(..., description="Highest price")
    low: float = Field(..., description="Lowest price")
    close: float = Field(..., description="Closing price")
    volume: float = Field(..., description="Volume")
    interval: str = Field(..., description="Candle interval (e.g., '5m', '1h', '1d')")
    mint: str = Field(..., description="Token mint address")

    @field_validator("high", "low")
    @classmethod
    def validate_price_range(cls, v: float, info) -> float:
        """Validate high >= low."""
        if info.data.get("low") and v < info.data["low"]:
            raise ValueError("high must be >= low")
        if info.data.get("high") and v > info.data["high"]:
            raise ValueError("low must be <= high")
        return v


class RunMeta(BaseModel):
    """Run metadata."""

    run_id: UUID = Field(default_factory=uuid4, description="Unique run identifier")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="Run creation timestamp (UTC)"
    )
    engine_version: str = Field(..., description="Engine version (semver)")
    seed: Optional[int] = Field(None, description="Random seed for deterministic execution")


class Universe(BaseModel):
    """Universe specification for backtest."""

    chains: List[str] = Field(default_factory=lambda: ["solana"], description="Blockchains to include")
    mints: Optional[List[str]] = Field(None, description="Specific token mints (None = all)")
    callers: Optional[List[str]] = Field(None, description="Specific callers (None = all)")


class TimeRange(BaseModel):
    """Time range specification."""

    start_ts: datetime = Field(..., description="Start timestamp (UTC)")
    end_ts: datetime = Field(..., description="End timestamp (UTC)")

    @field_validator("end_ts")
    @classmethod
    def validate_time_range(cls, v: datetime, info) -> datetime:
        """Validate end_ts > start_ts."""
        if info.data.get("start_ts") and v <= info.data["start_ts"]:
            raise ValueError("end_ts must be > start_ts")
        return v


class DataConfig(BaseModel):
    """Data configuration."""

    candle_interval: str = Field(default="5m", description="OHLCV candle interval")
    lookback_windows: Dict[str, int] = Field(
        default_factory=dict, description="Lookback windows for features"
    )


class PluginConfig(BaseModel):
    """Plugin configuration with parameters."""

    plugin: str = Field(..., description="Plugin name")
    params: Dict[str, Any] = Field(default_factory=dict, description="Plugin parameters")


class ExecutionPolicyConfig(PluginConfig):
    """Execution policy plugin configuration with priority."""

    priority: int = Field(..., description="Execution priority (lower = higher priority)")


class FillModelConfig(BaseModel):
    """Fill model configuration."""

    plugin: str = Field(..., description="Fill model plugin name")
    params: Dict[str, Any] = Field(default_factory=dict, description="Fill model parameters")


class Constraints(BaseModel):
    """Simulation constraints."""

    max_concurrent_trades: Optional[int] = Field(None, description="Maximum concurrent trades")
    max_drawdown: Optional[float] = Field(None, description="Maximum drawdown threshold")
    capital_model: str = Field(default="fixed", description="Capital allocation model")


class ArtifactPlan(BaseModel):
    """Artifact generation plan."""

    write_features: bool = Field(default=True, description="Write features.parquet")
    write_signals: bool = Field(default=True, description="Write signals.parquet")
    write_events: bool = Field(default=True, description="Write events.parquet")
    write_trades: bool = Field(default=True, description="Write trades.parquet")
    write_metrics: bool = Field(default=True, description="Write metrics.parquet")


class RunSpec(BaseModel):
    """RunSpec: Complete specification of a backtest run as a pipeline graph.

    Contains everything needed to reproduce a backtest run:
    - Data selection (universe, time range)
    - Strategy behavior (feature pipeline, signal pipeline, execution policy)
    - Simulation rules (fill model, constraints)
    - Randomness (seed)
    """

    run_meta: RunMeta = Field(..., description="Run metadata")
    universe: Universe = Field(..., description="Universe specification")
    time_range: TimeRange = Field(..., description="Time range")
    data: DataConfig = Field(..., description="Data configuration")
    feature_pipeline: List[PluginConfig] = Field(
        default_factory=list, description="Ordered list of FeaturePlugin configurations"
    )
    signal_pipeline: List[PluginConfig] = Field(
        default_factory=list, description="Ordered list of SignalPlugin configurations"
    )
    execution_policy: List[ExecutionPolicyConfig] = Field(
        default_factory=list, description="Ordered list of ExecutionPolicyPlugin configurations with priority"
    )
    fill_model: FillModelConfig = Field(
        default_factory=lambda: FillModelConfig(plugin="ClosePriceFill", params={}),
        description="Fill model configuration",
    )
    constraints: Constraints = Field(default_factory=Constraints, description="Simulation constraints")
    artifact_plan: ArtifactPlan = Field(default_factory=ArtifactPlan, description="Artifact generation plan")


class FillEvent(BaseModel):
    """Fill event: Trade execution."""

    event_type: str = Field(default="fill", description="Event type")
    timestamp: datetime = Field(..., description="Fill timestamp")
    fill_price: float = Field(..., description="Execution price")
    fill_quantity: float = Field(..., description="Execution quantity")
    side: str = Field(..., description="Trade side: 'buy' or 'sell'")
    mint: str = Field(..., description="Token mint address")


class StopChangeEvent(BaseModel):
    """Stop change event: Stop loss/take profit update."""

    event_type: str = Field(default="stop_change", description="Event type")
    timestamp: datetime = Field(..., description="Event timestamp")
    stop_type: str = Field(..., description="Stop type: 'stop_loss' or 'take_profit'")
    stop_price: float = Field(..., description="New stop price")
    mint: str = Field(..., description="Token mint address")


class PositionUpdateEvent(BaseModel):
    """Position update event: Position state change."""

    event_type: str = Field(default="position_update", description="Event type")
    timestamp: datetime = Field(..., description="Event timestamp")
    position_state: str = Field(..., description="Position state: 'no_position', 'long', 'short'")
    position_size: float = Field(..., description="Position size")
    entry_price: Optional[float] = Field(None, description="Entry price")
    mint: str = Field(..., description="Token mint address")


class SignalFireEvent(BaseModel):
    """Signal fire event: Trading signal generated."""

    event_type: str = Field(default="signal_fire", description="Event type")
    timestamp: datetime = Field(..., description="Event timestamp")
    signal_type: str = Field(
        ..., description="Signal type: 'ENTER', 'EXIT', 'SET_STOP', 'TRAIL_UPDATE', 'REENTER_ARM'"
    )
    mint: str = Field(..., description="Token mint address")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Signal parameters")


class CoverageReport(BaseModel):
    """Data quality coverage report."""

    tokens: List[str] = Field(..., description="Tokens checked")
    start_ts: datetime = Field(..., description="Start timestamp")
    end_ts: datetime = Field(..., description="End timestamp")
    coverage_percentage: float = Field(..., description="Data coverage percentage (0-100)")
    gaps: List[Dict[str, Any]] = Field(default_factory=list, description="List of data gaps")
    duplicates: int = Field(default=0, description="Number of duplicate records")
    outliers: int = Field(default=0, description="Number of outliers detected")

    @field_validator("coverage_percentage")
    @classmethod
    def validate_coverage(cls, v: float) -> float:
        """Validate coverage is between 0 and 100."""
        if not 0 <= v <= 100:
            raise ValueError("coverage_percentage must be between 0 and 100")
        return v


# ============================================================================
# Optimization Schemas (Parameter Island Gates Workflow)
# ============================================================================


class TrialResult(BaseModel):
    """Result of a single optimization trial."""

    trial_id: str = Field(..., description="Unique trial identifier")
    run_id: str = Field(..., description="Optimization run identifier")
    params: Dict[str, Any] = Field(..., description="Trial parameters (e.g., tp_mult, sl_mult)")
    train_r: Optional[float] = Field(None, description="Training set return")
    test_r: Optional[float] = Field(None, description="Test set return")
    median_test_r: Optional[float] = Field(None, description="Median test return across folds")
    robust_score: Optional[float] = Field(None, description="Robust score (median TestR - penalties)")
    pessimistic_r: Optional[float] = Field(None, description="Pessimistic OOS return")
    ratio: Optional[float] = Field(None, description="TestR / TrainR ratio")
    passes_gates: bool = Field(default=False, description="Whether trial passes feasibility gates")
    gate_failures: List[str] = Field(default_factory=list, description="List of failed gates")
    median_dd_pre2x: Optional[float] = Field(None, description="Median drawdown before 2x")
    p75_dd_pre2x: Optional[float] = Field(None, description="75th percentile drawdown before 2x")
    hit2x_pct: Optional[float] = Field(None, description="Percentage of alerts that hit 2x")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="Trial creation timestamp"
    )


class ParameterIsland(BaseModel):
    """Parameter island: Cluster of similar parameter combinations."""

    island_id: str = Field(..., description="Unique island identifier")
    run_id: str = Field(..., description="Optimization run identifier")
    cluster_num: int = Field(..., description="Cluster number (0-based)")
    centroid: Dict[str, Any] = Field(..., description="Island centroid (e.g., {tp_mult: 2.0, sl_mult: 0.5})")
    param_spread: Dict[str, Any] = Field(default_factory=dict, description="Parameter spread in island")
    n_members: int = Field(..., description="Number of candidates in island")
    members: List[Dict[str, Any]] = Field(default_factory=list, description="List of member candidates")
    mean_robust_score: Optional[float] = Field(None, description="Mean robust score of members")
    median_robust_score: Optional[float] = Field(None, description="Median robust score of members")
    best_robust_score: Optional[float] = Field(None, description="Best robust score in island")
    mean_median_test_r: Optional[float] = Field(None, description="Mean of median test returns")
    mean_ratio: Optional[float] = Field(None, description="Mean TestR/TrainR ratio")
    pct_pass_gates: Optional[float] = Field(None, description="Percentage of members that pass gates")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="Island creation timestamp"
    )


class IslandChampion(BaseModel):
    """Champion selected from a parameter island."""

    champion_id: str = Field(..., description="Unique champion identifier")
    run_id: str = Field(..., description="Optimization run identifier")
    island_id: str = Field(..., description="Island identifier")
    params: Dict[str, Any] = Field(..., description="Champion parameters")
    discovery_score: Optional[float] = Field(None, description="Discovery phase score")
    median_test_r: Optional[float] = Field(None, description="Median test return")
    passes_gates: bool = Field(default=False, description="Whether champion passes gates")
    island_size: Optional[int] = Field(None, description="Size of island")
    island_centroid: Dict[str, Any] = Field(default_factory=dict, description="Island centroid")
    validation_status: str = Field(default="pending", description="Validation status: pending, validated, failed")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="Champion creation timestamp"
    )


class StressLane(BaseModel):
    """Stress lane configuration for validation."""

    name: str = Field(..., description="Lane name (e.g., 'baseline', 'worse', 'ugly')")
    fee_bps: float = Field(default=50.0, description="Fee in basis points")
    slippage_bps: float = Field(default=100.0, description="Slippage in basis points")
    latency_candles: int = Field(default=0, description="Entry delay in candles")
    stop_gap_prob: float = Field(default=0.15, description="Stop gap probability (0-1)")
    stop_gap_mult: float = Field(default=1.5, description="Stop gap loss multiplier")
    description: str = Field(default="", description="Lane description")


class StressLaneResult(BaseModel):
    """Result of stress lane validation for a champion."""

    result_id: str = Field(..., description="Unique result identifier")
    run_id: str = Field(..., description="Optimization run identifier")
    champion_id: str = Field(..., description="Champion identifier")
    lane_name: str = Field(..., description="Stress lane name")
    test_r: float = Field(..., description="Test return for this lane")
    ratio: float = Field(..., description="TestR / DiscoveryR ratio")
    passes_gates: bool = Field(default=False, description="Whether result passes gates")
    summary: Dict[str, Any] = Field(default_factory=dict, description="Backtest summary metrics")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="Result creation timestamp"
    )


class ChampionValidationResult(BaseModel):
    """Complete validation result for a champion across all stress lanes."""

    champion_id: str = Field(..., description="Champion identifier")
    island_id: str = Field(..., description="Island identifier")
    params: Dict[str, Any] = Field(..., description="Champion parameters")
    discovery_score: float = Field(..., description="Discovery phase score")
    lane_results: Dict[str, StressLaneResult] = Field(..., description="Results for each stress lane")
    validation_score: float = Field(..., description="Validation score (maximin = min of all lane scores)")
    score_delta: float = Field(..., description="Change from discovery to validation score")
    validation_rank: Optional[int] = Field(None, description="Rank among all champions (1 = best)")


class OptimizationRun(BaseModel):
    """Optimization run metadata."""

    run_id: str = Field(..., description="Unique run identifier")
    mode: str = Field(default="island-gates", description="Optimization mode")
    status: str = Field(default="pending", description="Run status: pending, running, complete, failed")
    current_phase: Optional[str] = Field(None, description="Current phase: discovery, clustering, champion_selection, stress_validation, final_selection")
    config: Dict[str, Any] = Field(default_factory=dict, description="Run configuration")
    n_trials: int = Field(default=200, description="Number of trials")
    n_clusters: int = Field(default=3, description="Number of parameter islands")
    stress_lanes_preset: str = Field(default="full", description="Stress lane preset")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="Run creation timestamp"
    )
    completed_at: Optional[datetime] = Field(None, description="Run completion timestamp")

