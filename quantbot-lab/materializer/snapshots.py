"""Data Observatory: Snapshotting system for reproducible data slices.

This module implements a snapshotting system inspired by Nautilus Data Catalog.
Snapshots are content-addressed, immutable data slices that enable:
- Time machine for data (reproducible slices)
- Deterministic reader for snapshots
- Deduplication via content addressing
"""

import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from contracts.schemas import RunSpec
from materializer.fingerprints import calculate_parquet_fingerprint

logger = logging.getLogger(__name__)


class SnapshotManager:
    """Manages data snapshots for reproducibility.
    
    Snapshots are content-addressed data slices with deterministic IDs.
    Each snapshot includes:
    - Data slice (Parquet file)
    - Snapshot manifest (metadata, fingerprint, spec)
    - Content hash (for deduplication)
    """

    def __init__(self, snapshot_dir: Path):
        """Initialize SnapshotManager.

        Args:
            snapshot_dir: Directory for storing snapshots
        """
        self.snapshot_dir = Path(snapshot_dir)
        self.snapshot_dir.mkdir(parents=True, exist_ok=True)
        self.manifests_dir = self.snapshot_dir / "manifests"
        self.manifests_dir.mkdir(exist_ok=True)

    def create_snapshot(
        self,
        data_df: pd.DataFrame,
        snapshot_spec: Dict[str, any],
        snapshot_type: str = "candles",
    ) -> Dict[str, any]:
        """Create a snapshot from data.

        Args:
            data_df: DataFrame with data to snapshot
            snapshot_spec: Specification for this snapshot (filters, time range, etc.)
            snapshot_type: Type of snapshot ("candles", "alerts", "features", etc.)

        Returns:
            Dictionary with snapshot metadata
        """
        logger.info(f"Creating {snapshot_type} snapshot")

        # Generate deterministic snapshot ID from spec + content
        spec_json = json.dumps(snapshot_spec, sort_keys=True, default=str)
        spec_hash = hashlib.sha256(spec_json.encode()).hexdigest()[:16]

        # Calculate content hash
        content_hash = self._calculate_content_hash(data_df)

        # Snapshot ID = spec_hash + content_hash
        snapshot_id = f"{snapshot_type}_{spec_hash}_{content_hash[:8]}"

        # Check if snapshot already exists
        snapshot_file = self.snapshot_dir / f"{snapshot_id}.parquet"
        if snapshot_file.exists():
            logger.info(f"Snapshot already exists: {snapshot_id}")
            return self._load_snapshot_metadata(snapshot_id)

        # Write data to Parquet
        table = pa.Table.from_pandas(data_df)
        metadata = table.schema.metadata or {}
        metadata[b"snapshot_id"] = snapshot_id.encode("utf-8")
        metadata[b"snapshot_type"] = snapshot_type.encode("utf-8")
        metadata[b"created_at"] = datetime.now(timezone.utc).isoformat().encode("utf-8")
        table = table.replace_schema_metadata(metadata)

        pq.write_table(table, snapshot_file, compression="snappy", write_statistics=True)

        # Calculate fingerprint
        fingerprint = calculate_parquet_fingerprint(snapshot_file)

        # Create manifest
        manifest = {
            "snapshot_id": snapshot_id,
            "snapshot_type": snapshot_type,
            "spec": snapshot_spec,
            "spec_hash": spec_hash,
            "content_hash": content_hash,
            "fingerprint": fingerprint,
            "file_path": str(snapshot_file),
            "row_count": len(data_df),
            "column_count": len(data_df.columns),
            "created_at": datetime.utcnow().isoformat(),
        }

        # Write manifest
        manifest_file = self.manifests_dir / f"{snapshot_id}.json"
        with open(manifest_file, "w") as f:
            json.dump(manifest, f, indent=2)

        logger.info(f"Snapshot created: {snapshot_id}, {len(data_df)} rows")

        return manifest

    def _calculate_content_hash(self, data_df: pd.DataFrame) -> str:
        """Calculate content hash for DataFrame.

        Args:
            data_df: DataFrame

        Returns:
            SHA256 hash of DataFrame content
        """
        # Convert DataFrame to deterministic string representation
        # Sort by all columns for determinism
        sorted_df = data_df.sort_values(by=list(data_df.columns)).reset_index(drop=True)
        
        # Convert to CSV string (deterministic)
        csv_str = sorted_df.to_csv(index=False)
        
        # Calculate hash
        content_hash = hashlib.sha256(csv_str.encode()).hexdigest()
        
        return content_hash

    def _load_snapshot_metadata(self, snapshot_id: str) -> Dict[str, any]:
        """Load snapshot metadata from manifest.

        Args:
            snapshot_id: Snapshot identifier

        Returns:
            Dictionary with snapshot metadata
        """
        manifest_file = self.manifests_dir / f"{snapshot_id}.json"
        
        if not manifest_file.exists():
            raise FileNotFoundError(f"Snapshot manifest not found: {snapshot_id}")

        with open(manifest_file, "r") as f:
            manifest = json.load(f)

        return manifest

    def get_snapshot(self, snapshot_id: str) -> pd.DataFrame:
        """Retrieve snapshot data.

        Args:
            snapshot_id: Snapshot identifier

        Returns:
            DataFrame with snapshot data
        """
        snapshot_file = self.snapshot_dir / f"{snapshot_id}.parquet"
        
        if not snapshot_file.exists():
            raise FileNotFoundError(f"Snapshot not found: {snapshot_id}")

        logger.info(f"Loading snapshot: {snapshot_id}")
        return pd.read_parquet(snapshot_file)

    def list_snapshots(
        self,
        snapshot_type: Optional[str] = None,
    ) -> List[Dict[str, any]]:
        """List all snapshots.

        Args:
            snapshot_type: Optional filter by snapshot type

        Returns:
            List of snapshot metadata dictionaries
        """
        snapshots = []

        for manifest_file in self.manifests_dir.glob("*.json"):
            with open(manifest_file, "r") as f:
                manifest = json.load(f)
            
            # Filter by type if specified
            if snapshot_type and manifest.get("snapshot_type") != snapshot_type:
                continue

            snapshots.append(manifest)

        # Sort by created_at descending
        snapshots.sort(key=lambda x: x.get("created_at", ""), reverse=True)

        return snapshots

    def create_snapshot_from_runspec(
        self,
        runspec: RunSpec,
        data_df: pd.DataFrame,
        snapshot_type: str,
    ) -> Dict[str, any]:
        """Create snapshot from RunSpec.

        Args:
            runspec: RunSpec defining the data slice
            data_df: DataFrame with data
            snapshot_type: Type of snapshot

        Returns:
            Dictionary with snapshot metadata
        """
        # Convert RunSpec to snapshot spec
        snapshot_spec = {
            "universe": runspec.universe.model_dump(),
            "time_range": {
                "start_ts": runspec.time_range.start_ts.isoformat(),
                "end_ts": runspec.time_range.end_ts.isoformat(),
            },
            "data_config": runspec.data.model_dump(),
        }

        return self.create_snapshot(data_df, snapshot_spec, snapshot_type)


def create_snapshot_from_files(
    input_file: Path,
    snapshot_dir: Path,
    snapshot_spec: Dict[str, any],
    snapshot_type: str,
) -> Dict[str, any]:
    """Create snapshot from existing Parquet file.

    Args:
        input_file: Path to input Parquet file
        snapshot_dir: Directory for snapshots
        snapshot_spec: Snapshot specification
        snapshot_type: Snapshot type

    Returns:
        Dictionary with snapshot metadata
    """
    logger.info(f"Creating snapshot from file: {input_file}")

    # Load data
    data_df = pd.read_parquet(input_file)

    # Create snapshot
    manager = SnapshotManager(snapshot_dir)
    return manager.create_snapshot(data_df, snapshot_spec, snapshot_type)

