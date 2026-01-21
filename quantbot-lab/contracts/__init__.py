"""Contracts and validation layer.

This module provides schema definitions, validation, and contract enforcement.
"""

from contracts.reproduction import (
    RunSpecReproducer,
    compare_runspecs,
    reproduce_from_run_folder,
)
from contracts.run_folder import (
    RunFolderValidator,
    create_runspec_json,
    load_runspec_json,
    validate_run_folder,
)
from contracts.schemas import (
    Alert,
    ArtifactPlan,
    Candle,
    ChampionValidationResult,
    Constraints,
    CoverageReport,
    DataConfig,
    ExecutionPolicyConfig,
    FillModelConfig,
    IslandChampion,
    OptimizationRun,
    ParameterIsland,
    PluginConfig,
    RunMeta,
    RunSpec,
    StressLane,
    StressLaneResult,
    TimeRange,
    TrialResult,
    Universe,
)
from contracts.validation import (
    ContractValidationError,
    validate_fingerprint_match,
    validate_parquet_schema,
)

__all__ = [
    # Schemas
    "Alert",
    "Candle",
    "RunSpec",
    "RunMeta",
    "Universe",
    "TimeRange",
    "DataConfig",
    "PluginConfig",
    "ExecutionPolicyConfig",
    "FillModelConfig",
    "Constraints",
    "ArtifactPlan",
    "CoverageReport",
    # Optimization schemas
    "TrialResult",
    "ParameterIsland",
    "IslandChampion",
    "StressLane",
    "StressLaneResult",
    "ChampionValidationResult",
    "OptimizationRun",
    # Validation
    "ContractValidationError",
    "validate_parquet_schema",
    "validate_fingerprint_match",
    # Run folder
    "RunFolderValidator",
    "validate_run_folder",
    "create_runspec_json",
    "load_runspec_json",
    # Reproduction
    "RunSpecReproducer",
    "reproduce_from_run_folder",
    "compare_runspecs",
]
