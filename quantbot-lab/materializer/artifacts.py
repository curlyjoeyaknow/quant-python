"""Artifacts manifest generator and validator.

This module provides functionality to generate and validate artifacts.json,
which serves as the complete manifest for all artifacts in a run.
"""

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from materializer.fingerprints import calculate_parquet_fingerprint


class ArtifactManifest:
    """Manages artifacts.json manifest for a run."""

    def __init__(self, run_id: str, engine_version: str, output_dir: Path):
        """Initialize ArtifactManifest.

        Args:
            run_id: Unique run identifier
            engine_version: Engine version (semver)
            output_dir: Directory where artifacts are stored
        """
        self.run_id = run_id
        self.engine_version = engine_version
        self.output_dir = Path(output_dir)
        self.artifacts: Dict[str, Any] = {
            "run_id": run_id,
            "created_at": datetime.now().isoformat(),
            "engine_version": engine_version,
            "inputs": {},
            "outputs": {},
            "metadata": {},
        }

    def add_input_artifact(
        self,
        name: str,
        file_path: Path,
        schema_version: str,
        row_count: int,
        min_ts: Optional[datetime] = None,
        max_ts: Optional[datetime] = None,
        additional_metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Add an input artifact to the manifest.

        Args:
            name: Artifact name (e.g., 'alerts', 'ohlcv')
            file_path: Path to the artifact file
            schema_version: Schema version string
            row_count: Number of rows in the artifact
            min_ts: Minimum timestamp in the artifact (optional)
            max_ts: Maximum timestamp in the artifact (optional)
            additional_metadata: Additional metadata to include
        """
        file_path = Path(file_path)
        fingerprint = calculate_parquet_fingerprint(file_path)

        artifact_info = {
            "name": name,
            "path": str(file_path.relative_to(self.output_dir)),
            "type": "parquet",
            "schema_version": schema_version,
            "row_count": row_count,
            "fingerprint": fingerprint,
            "file_size_bytes": file_path.stat().st_size,
        }

        if min_ts:
            artifact_info["min_ts"] = min_ts.isoformat()
        if max_ts:
            artifact_info["max_ts"] = max_ts.isoformat()

        if additional_metadata:
            artifact_info.update(additional_metadata)

        self.artifacts["inputs"][name] = artifact_info

    def add_output_artifact(
        self,
        name: str,
        file_path: Path,
        schema_version: str,
        row_count: int,
        artifact_type: str = "parquet",
        additional_metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Add an output artifact to the manifest.

        Args:
            name: Artifact name (e.g., 'trades', 'metrics', 'summary')
            file_path: Path to the artifact file
            schema_version: Schema version string
            row_count: Number of rows in the artifact (0 for JSON files)
            artifact_type: Type of artifact ('parquet' or 'json')
            additional_metadata: Additional metadata to include
        """
        file_path = Path(file_path)

        if artifact_type == "parquet":
            fingerprint = calculate_parquet_fingerprint(file_path)
        else:
            # For JSON files, calculate SHA256 of file contents
            fingerprint = self._calculate_json_fingerprint(file_path)

        artifact_info = {
            "name": name,
            "path": str(file_path.relative_to(self.output_dir)),
            "type": artifact_type,
            "schema_version": schema_version,
            "row_count": row_count,
            "fingerprint": fingerprint,
            "file_size_bytes": file_path.stat().st_size,
        }

        if additional_metadata:
            artifact_info.update(additional_metadata)

        self.artifacts["outputs"][name] = artifact_info

    def add_metadata(self, key: str, value: Any) -> None:
        """Add metadata to the manifest.

        Args:
            key: Metadata key
            value: Metadata value (must be JSON-serializable)
        """
        self.artifacts["metadata"][key] = value

    def set_runspec_hash(self, runspec_hash: str) -> None:
        """Set the RunSpec hash for reproducibility.

        Args:
            runspec_hash: SHA256 hash of the RunSpec JSON
        """
        self.artifacts["runspec_hash"] = runspec_hash

    def write(self, output_file: Optional[Path] = None) -> Path:
        """Write artifacts.json to disk.

        Args:
            output_file: Optional output file path (default: artifacts.json in output_dir)

        Returns:
            Path to the written file
        """
        if output_file is None:
            output_file = self.output_dir / "artifacts.json"
        else:
            output_file = Path(output_file)

        # Calculate fingerprint of artifacts.json itself
        # (we'll update this after writing)
        with open(output_file, "w") as f:
            json.dump(self.artifacts, f, indent=2, default=str)

        # Calculate fingerprint and add to metadata
        fingerprint = self._calculate_json_fingerprint(output_file)
        self.artifacts["fingerprint"] = fingerprint

        # Write again with fingerprint included
        with open(output_file, "w") as f:
            json.dump(self.artifacts, f, indent=2, default=str)

        return output_file

    def _calculate_json_fingerprint(self, file_path: Path) -> str:
        """Calculate SHA256 fingerprint of a JSON file.

        Args:
            file_path: Path to JSON file

        Returns:
            SHA256 hex digest
        """
        with open(file_path, "rb") as f:
            content = f.read()
        return hashlib.sha256(content).hexdigest()

    @staticmethod
    def load(artifacts_file: Path) -> Dict[str, Any]:
        """Load artifacts.json from disk.

        Args:
            artifacts_file: Path to artifacts.json

        Returns:
            Dictionary containing artifacts manifest
        """
        with open(artifacts_file, "r") as f:
            return json.load(f)

    @staticmethod
    def validate(artifacts: Dict[str, Any]) -> bool:
        """Validate artifacts.json structure.

        Args:
            artifacts: Artifacts dictionary

        Returns:
            True if valid, False otherwise
        """
        required_fields = ["run_id", "created_at", "engine_version", "inputs", "outputs", "metadata"]
        return all(field in artifacts for field in required_fields)

