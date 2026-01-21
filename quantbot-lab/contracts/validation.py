"""Contract validation for inputs and outputs.

This module provides validation functions for:
- Schema validation (Parquet schemas, Pydantic models)
- Fingerprint validation
- RunSpec validation
- Contract boundary enforcement
"""

from pathlib import Path
from typing import Optional

import pyarrow.parquet as pq

from materializer.fingerprints import calculate_parquet_fingerprint, verify_fingerprint
from materializer.schemas import (
    get_alerts_schema,
    get_events_schema,
    get_ohlcv_schema,
    get_signals_schema,
    get_trades_schema,
    validate_schema_compatibility,
)


class ContractValidationError(Exception):
    """Raised when contract validation fails."""

    pass


def validate_parquet_schema(file_path: Path, expected_schema_name: str) -> bool:
    """Validate Parquet file schema matches expected schema.

    Args:
        file_path: Path to Parquet file
        expected_schema_name: Expected schema name ('alerts' or 'ohlcv')

    Returns:
        True if schema matches

    Raises:
        ContractValidationError: If schema doesn't match
        FileNotFoundError: If file doesn't exist
    """
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    try:
        parquet_file = pq.ParquetFile(file_path)
        actual_schema = parquet_file.schema_arrow

        if expected_schema_name == "alerts":
            expected_schema = get_alerts_schema()
        elif expected_schema_name == "ohlcv":
            expected_schema = get_ohlcv_schema()
        elif expected_schema_name == "events":
            expected_schema = get_events_schema()
        elif expected_schema_name == "trades":
            expected_schema = get_trades_schema()
        elif expected_schema_name == "signals":
            expected_schema = get_signals_schema()
        else:
            raise ValueError(f"Unknown schema name: {expected_schema_name}")

        if not validate_schema_compatibility(expected_schema, actual_schema):
            raise ContractValidationError(
                f"Schema mismatch for {file_path}: expected {expected_schema_name} schema"
            )

        return True
    except Exception as e:
        if isinstance(e, ContractValidationError):
            raise
        raise ContractValidationError(f"Failed to validate schema for {file_path}: {e}") from e


def validate_fingerprint_match(
    file_path: Path, expected_fingerprint: str, raise_on_mismatch: bool = True
) -> bool:
    """Validate file fingerprint matches expected value.

    Args:
        file_path: Path to file (Parquet or other)
        expected_fingerprint: Expected SHA256 fingerprint
        raise_on_mismatch: If True, raise exception on mismatch; if False, return False

    Returns:
        True if fingerprints match

    Raises:
        ContractValidationError: If fingerprints don't match and raise_on_mismatch=True
        FileNotFoundError: If file doesn't exist
    """
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    try:
        # Use appropriate fingerprint function based on file type
        file_suffix = file_path.suffix.lower()
        if file_suffix == ".parquet":
            matches = verify_fingerprint(file_path, expected_fingerprint)
            actual_fingerprint = expected_fingerprint if matches else calculate_parquet_fingerprint(file_path)
        else:
            # For non-Parquet files (JSON, etc.), use simple file hash
            from materializer.fingerprints import calculate_file_fingerprint
            actual_fingerprint = calculate_file_fingerprint(file_path)
            matches = actual_fingerprint == expected_fingerprint
        
        if not matches:
            if raise_on_mismatch:
                raise ContractValidationError(
                    f"Fingerprint mismatch for {file_path}:\n"
                    f"  Expected: {expected_fingerprint}\n"
                    f"  Actual:   {actual_fingerprint}"
                )
            return False
        return True
    except Exception as e:
        if isinstance(e, ContractValidationError):
            raise
        raise ContractValidationError(f"Failed to validate fingerprint for {file_path}: {e}") from e


def validate_plugin_references(runspec: "RunSpec") -> bool:  # noqa: F821
    """Validate all plugin references in RunSpec exist and are loadable.

    Args:
        runspec: RunSpec to validate

    Returns:
        True if all plugins are valid

    Raises:
        ContractValidationError: If any plugin is invalid or not found
    """
    from contracts.schemas import RunSpec
    
    errors = []

    # Validate feature plugins
    from features.base import FeaturePluginRegistry
    for i, plugin_config in enumerate(runspec.feature_pipeline):
        try:
            FeaturePluginRegistry.create(
                name=plugin_config.plugin,
                version=plugin_config.params.get("version", "1.0.0"),
                params=plugin_config.params,
            )
        except (KeyError, ValueError, TypeError) as e:
            errors.append(f"FeaturePlugin[{i}] '{plugin_config.plugin}': {e}")

    # Validate signal plugins
    from signals.base import SignalPluginRegistry
    for i, plugin_config in enumerate(runspec.signal_pipeline):
        try:
            SignalPluginRegistry.create(
                name=plugin_config.plugin,
                version=plugin_config.params.get("version", "1.0.0"),
                params=plugin_config.params,
            )
        except (KeyError, ValueError, TypeError) as e:
            errors.append(f"SignalPlugin[{i}] '{plugin_config.plugin}': {e}")

    # Validate execution policy plugins
    from simulator.execution.base import ExecutionPolicyPluginRegistry
    for i, plugin_config in enumerate(runspec.execution_policy):
        try:
            ExecutionPolicyPluginRegistry.create(
                name=plugin_config.plugin,
                version=plugin_config.params.get("version", "1.0.0"),
                params=plugin_config.params,
            )
        except (KeyError, ValueError, TypeError) as e:
            errors.append(f"ExecutionPolicyPlugin[{i}] '{plugin_config.plugin}': {e}")

    # Validate fill model plugin
    from simulator.fills.base import FillModelPluginRegistry
    try:
        FillModelPluginRegistry.create(
            name=runspec.fill_model.plugin,
            version=runspec.fill_model.params.get("version", "1.0.0"),
            params=runspec.fill_model.params,
        )
    except (KeyError, ValueError, TypeError) as e:
        errors.append(f"FillModelPlugin '{runspec.fill_model.plugin}': {e}")

    if errors:
        raise ContractValidationError(
            f"Plugin validation failed:\n" + "\n".join(f"  - {e}" for e in errors)
        )

    return True


def validate_runspec_completeness(runspec: "RunSpec") -> bool:  # noqa: F821
    """Validate RunSpec is complete and can be used for reproduction.

    Args:
        runspec: RunSpec to validate

    Returns:
        True if complete

    Raises:
        ContractValidationError: If RunSpec is incomplete
    """
    from contracts.schemas import RunSpec

    if not isinstance(runspec, RunSpec):
        raise ContractValidationError(f"Invalid RunSpec type: {type(runspec)}")

    # Validate required fields
    if not runspec.run_meta:
        raise ContractValidationError("RunSpec missing run_meta")
    if not runspec.run_meta.engine_version:
        raise ContractValidationError("RunSpec missing engine_version")
    if not runspec.time_range:
        raise ContractValidationError("RunSpec missing time_range")
    if not runspec.universe:
        raise ContractValidationError("RunSpec missing universe")

    # Validate seed is set (required for determinism)
    if runspec.run_meta.seed is None:
        raise ContractValidationError("RunSpec missing seed (required for determinism)")

    # Validate plugin references
    validate_plugin_references(runspec)

    return True


def validate_input_contracts(
    alerts_path: Path,
    ohlcv_path: Path,
    expected_alerts_fingerprint: Optional[str] = None,
    expected_ohlcv_fingerprint: Optional[str] = None,
) -> bool:
    """Validate input contracts (schemas and fingerprints).

    Args:
        alerts_path: Path to alerts.parquet
        ohlcv_path: Path to ohlcv.parquet
        expected_alerts_fingerprint: Expected fingerprint for alerts (optional)
        expected_ohlcv_fingerprint: Expected fingerprint for ohlcv (optional)

    Returns:
        True if all validations pass

    Raises:
        ContractValidationError: If validation fails
    """
    # Validate schemas
    validate_parquet_schema(alerts_path, "alerts")
    validate_parquet_schema(ohlcv_path, "ohlcv")

    # Validate fingerprints if provided
    if expected_alerts_fingerprint:
        validate_fingerprint_match(alerts_path, expected_alerts_fingerprint)
    if expected_ohlcv_fingerprint:
        validate_fingerprint_match(ohlcv_path, expected_ohlcv_fingerprint)

    return True

