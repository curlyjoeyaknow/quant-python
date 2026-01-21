"""Run folder contract validation.

This module validates that a run folder adheres to the contract:
- Required files exist (runspec.json, artifacts.json)
- All artifacts referenced in artifacts.json exist
- Fingerprints match
- Schemas are valid
"""

import json
import logging
from pathlib import Path
from typing import Any

from contracts.schemas import RunSpec
from contracts.validation import (
    ContractValidationError,
    validate_fingerprint_match,
    validate_parquet_schema,
)

logger = logging.getLogger(__name__)


class RunFolderValidator:
    """Validates run folder contract compliance."""

    REQUIRED_FILES = ["runspec.json", "artifacts.json"]
    REQUIRED_OUTPUTS = {
        "events": ["events/events.parquet", "events.parquet"],
        "trades": ["metrics/trades.parquet", "trades.parquet"],
        "summary": ["metrics/summary.json", "summary.json"],
    }

    def __init__(self, run_folder: Path):
        """Initialize RunFolderValidator.

        Args:
            run_folder: Path to run folder
        """
        self.run_folder = Path(run_folder)
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def validate(self, strict: bool = True) -> bool:
        """Validate run folder contract.

        Args:
            strict: If True, raise exception on validation failure

        Returns:
            True if validation passes

        Raises:
            ContractValidationError: If validation fails and strict=True
        """
        self.errors = []
        self.warnings = []

        logger.info(f"Validating run folder: {self.run_folder}")

        # Check folder exists
        if not self.run_folder.exists():
            self.errors.append(f"Run folder does not exist: {self.run_folder}")
            if strict:
                raise ContractValidationError(f"Run folder does not exist: {self.run_folder}")
            return False

        # Validate required files
        self._validate_required_files()

        # Validate runspec.json
        if (self.run_folder / "runspec.json").exists():
            self._validate_runspec()

        # Validate artifacts.json
        if (self.run_folder / "artifacts.json").exists():
            self._validate_artifacts()

        # Validate output files
        self._validate_outputs()

        # Report results
        if self.errors:
            error_msg = f"Run folder validation failed with {len(self.errors)} error(s):\n" + "\n".join(
                f"  - {e}" for e in self.errors
            )
            logger.error(error_msg)
            if strict:
                raise ContractValidationError(error_msg)
            return False

        if self.warnings:
            logger.warning(
                f"Run folder validation passed with {len(self.warnings)} warning(s):\n"
                + "\n".join(f"  - {w}" for w in self.warnings)
            )

        logger.info(f"Run folder validation passed: {self.run_folder}")
        return True

    def _validate_required_files(self) -> None:
        """Validate required files exist."""
        for filename in self.REQUIRED_FILES:
            file_path = self.run_folder / filename
            if not file_path.exists():
                self.errors.append(f"Missing required file: {filename}")

    def _validate_runspec(self) -> None:
        """Validate runspec.json."""
        runspec_path = self.run_folder / "runspec.json"

        try:
            with open(runspec_path, "r") as f:
                runspec_data = json.load(f)

            # Validate with Pydantic
            runspec = RunSpec(**runspec_data)

            logger.debug(f"RunSpec validated: run_id={runspec.run_meta.run_id}")

        except json.JSONDecodeError as e:
            self.errors.append(f"Invalid JSON in runspec.json: {e}")
        except Exception as e:
            self.errors.append(f"Invalid RunSpec: {e}")

    def _validate_artifacts(self) -> None:
        """Validate artifacts.json and referenced files."""
        artifacts_path = self.run_folder / "artifacts.json"

        try:
            with open(artifacts_path, "r") as f:
                artifacts_data = json.load(f)

            # Validate inputs
            for name, artifact in artifacts_data.get("inputs", {}).items():
                self._validate_artifact(name, artifact, "input")

            # Validate outputs
            for name, artifact in artifacts_data.get("outputs", {}).items():
                self._validate_artifact(name, artifact, "output")

        except json.JSONDecodeError as e:
            self.errors.append(f"Invalid JSON in artifacts.json: {e}")
        except Exception as e:
            self.errors.append(f"Failed to validate artifacts.json: {e}")

    def _validate_artifact(self, name: str, artifact: dict[str, Any], artifact_type: str) -> None:
        """Validate a single artifact.

        Args:
            name: Artifact name
            artifact: Artifact metadata
            artifact_type: Type of artifact ('input' or 'output')
        """
        # Check file exists
        artifact_path = self.run_folder / artifact.get("path", "")
        if not artifact_path.exists():
            self.errors.append(f"{artifact_type} artifact file missing: {artifact.get('path')}")
            return

        # Validate fingerprint
        expected_fingerprint = artifact.get("fingerprint")
        if expected_fingerprint:
            try:
                validate_fingerprint_match(artifact_path, expected_fingerprint, raise_on_mismatch=True)
            except ContractValidationError as e:
                self.errors.append(f"Fingerprint mismatch for {name}: {e}")

        # Validate schema for Parquet files
        if artifact.get("type") == "parquet":
            schema_name = artifact.get("schema_name")
            # Also infer schema name from artifact name if not explicitly set
            if not schema_name:
                schema_name = self._infer_schema_name(name)
            
            if schema_name in ["alerts", "ohlcv", "events", "trades", "signals"]:
                try:
                    validate_parquet_schema(artifact_path, schema_name)
                except ContractValidationError as e:
                    self.warnings.append(f"Schema validation warning for {name}: {e}")

        # Validate row count
        expected_row_count = artifact.get("row_count")
        if expected_row_count is not None and artifact.get("type") == "parquet":
            try:
                import pyarrow.parquet as pq

                parquet_file = pq.ParquetFile(artifact_path)
                actual_row_count = parquet_file.metadata.num_rows
                if actual_row_count != expected_row_count:
                    self.warnings.append(
                        f"Row count mismatch for {name}: expected {expected_row_count}, got {actual_row_count}"
                    )
            except Exception as e:
                self.warnings.append(f"Failed to verify row count for {name}: {e}")

    def _infer_schema_name(self, artifact_name: str) -> str | None:
        """Infer schema name from artifact name.

        Args:
            artifact_name: Artifact name (e.g., 'candles', 'events', 'trades')

        Returns:
            Schema name or None if not inferrable
        """
        schema_map = {
            "candles": "ohlcv",
            "ohlcv": "ohlcv",
            "alerts": "alerts",
            "events": "events",
            "trades": "trades",
            "signals": "signals",
        }
        return schema_map.get(artifact_name.lower())

    def _validate_outputs(self) -> None:
        """Validate required output files exist."""
        for name, candidates in self.REQUIRED_OUTPUTS.items():
            found = False
            for candidate in candidates:
                file_path = self.run_folder / candidate
                if file_path.exists():
                    found = True
                    break
            if not found:
                self.warnings.append(
                    f"Missing recommended output file: {name} ({', '.join(candidates)})"
                )

    def get_validation_report(self) -> dict[str, Any]:
        """Get validation report.

        Returns:
            Dictionary with validation results
        """
        return {
            "run_folder": str(self.run_folder),
            "valid": len(self.errors) == 0,
            "errors": self.errors,
            "warnings": self.warnings,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
        }


def validate_run_folder(run_folder: Path, strict: bool = True) -> bool:
    """Validate run folder contract.

    Args:
        run_folder: Path to run folder
        strict: If True, raise exception on validation failure

    Returns:
        True if validation passes

    Raises:
        ContractValidationError: If validation fails and strict=True
    """
    validator = RunFolderValidator(run_folder)
    return validator.validate(strict=strict)


def create_runspec_json(runspec: RunSpec, output_path: Path) -> None:
    """Create runspec.json file and spec_hash.txt.

    Args:
        runspec: RunSpec object
        output_path: Path to output runspec.json file
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Convert to dict and serialize
    runspec_dict = runspec.model_dump(mode="json")

    with open(output_path, "w") as f:
        json.dump(runspec_dict, f, indent=2, default=str)

    logger.info(f"Created runspec.json: {output_path}")
    
    # Create spec_hash.txt (hash of runspec.json content)
    import hashlib
    
    # Read the file we just wrote to get exact bytes
    with open(output_path, "rb") as f:
        content = f.read()
    
    spec_hash = hashlib.sha256(content).hexdigest()
    
    # Write spec_hash.txt in same directory
    spec_hash_path = output_path.parent / "spec_hash.txt"
    with open(spec_hash_path, "w") as f:
        f.write(spec_hash)
    
    logger.info(f"Created spec_hash.txt: {spec_hash_path} (hash: {spec_hash[:16]}...)")


def load_runspec_json(runspec_path: Path) -> RunSpec:
    """Load runspec.json file.

    Args:
        runspec_path: Path to runspec.json file

    Returns:
        RunSpec object

    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If runspec is invalid
    """
    if not runspec_path.exists():
        raise FileNotFoundError(f"runspec.json not found: {runspec_path}")

    with open(runspec_path, "r") as f:
        runspec_data = json.load(f)

    try:
        runspec = RunSpec(**runspec_data)
        return runspec
    except Exception as e:
        raise ValueError(f"Invalid runspec.json: {e}") from e

