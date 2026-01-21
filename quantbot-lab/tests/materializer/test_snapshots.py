"""Tests for materializer snapshots module."""

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from contracts.schemas import DataConfig, RunMeta, RunSpec, TimeRange, Universe
from materializer.snapshots import SnapshotManager, create_snapshot_from_files


class TestSnapshotManager:
    """Tests for SnapshotManager."""

    def test_init(self):
        """Test SnapshotManager initialization."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = SnapshotManager(Path(tmpdir))
            assert manager.snapshot_dir == Path(tmpdir)
            assert manager.manifests_dir == Path(tmpdir) / "manifests"
            assert manager.manifests_dir.exists()

    def test_create_snapshot(self):
        """Test creating a snapshot."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = SnapshotManager(Path(tmpdir))

            # Create test data
            data_df = pd.DataFrame({
                "id": [1, 2, 3],
                "value": [10.0, 20.0, 30.0],
            })

            snapshot_spec = {
                "time_range": {"start": "2024-01-01", "end": "2024-01-31"},
                "filters": {"caller": "test"},
            }

            manifest = manager.create_snapshot(data_df, snapshot_spec, "candles")

            assert "snapshot_id" in manifest
            assert manifest["snapshot_type"] == "candles"
            assert manifest["row_count"] == 3
            assert manifest["column_count"] == 2
            assert "fingerprint" in manifest
            assert "file_path" in manifest

            # Verify snapshot file exists
            snapshot_file = Path(manifest["file_path"])
            assert snapshot_file.exists()

    def test_create_snapshot_idempotent(self):
        """Test that creating same snapshot twice returns existing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = SnapshotManager(Path(tmpdir))

            data_df = pd.DataFrame({"id": [1, 2], "value": [10.0, 20.0]})
            snapshot_spec = {"test": "spec"}

            manifest1 = manager.create_snapshot(data_df, snapshot_spec, "test")
            manifest2 = manager.create_snapshot(data_df, snapshot_spec, "test")

            assert manifest1["snapshot_id"] == manifest2["snapshot_id"]
            assert manifest1["fingerprint"] == manifest2["fingerprint"]

    def test_get_snapshot(self):
        """Test retrieving snapshot data."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = SnapshotManager(Path(tmpdir))

            data_df = pd.DataFrame({
                "id": [1, 2],
                "value": [10.0, 20.0],
            })
            snapshot_spec = {"test": "spec"}

            manifest = manager.create_snapshot(data_df, snapshot_spec, "test")
            snapshot_id = manifest["snapshot_id"]

            # Retrieve snapshot
            retrieved_df = manager.get_snapshot(snapshot_id)

            assert len(retrieved_df) == 2
            assert list(retrieved_df.columns) == ["id", "value"]
            pd.testing.assert_frame_equal(retrieved_df, data_df)

    def test_get_snapshot_not_found(self):
        """Test retrieving non-existent snapshot raises error."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = SnapshotManager(Path(tmpdir))

            with pytest.raises(FileNotFoundError):
                manager.get_snapshot("nonexistent_snapshot")

    def test_list_snapshots(self):
        """Test listing snapshots."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = SnapshotManager(Path(tmpdir))

            # Create multiple snapshots
            data1 = pd.DataFrame({"id": [1], "value": [10.0]})
            data2 = pd.DataFrame({"id": [2], "value": [20.0]})

            manager.create_snapshot(data1, {"spec": 1}, "type1")
            manager.create_snapshot(data2, {"spec": 2}, "type2")

            # List all
            all_snapshots = manager.list_snapshots()
            assert len(all_snapshots) == 2

            # List by type
            type1_snapshots = manager.list_snapshots(snapshot_type="type1")
            assert len(type1_snapshots) == 1
            assert type1_snapshots[0]["snapshot_type"] == "type1"

    def test_create_snapshot_from_runspec(self):
        """Test creating snapshot from RunSpec."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = SnapshotManager(Path(tmpdir))

            runspec = RunSpec(
                run_meta=RunMeta(engine_version="0.1.0"),
                universe=Universe(mints=["token1"]),
                time_range=TimeRange(
                    start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
                    end_ts=datetime(2024, 1, 31, tzinfo=timezone.utc),
                ),
                data=DataConfig(),
            )

            data_df = pd.DataFrame({"mint": ["token1"], "price": [100.0]})

            manifest = manager.create_snapshot_from_runspec(runspec, data_df, "candles")

            assert manifest["snapshot_type"] == "candles"
            assert "spec" in manifest
            assert manifest["spec"]["universe"]["mints"] == ["token1"]

    def test_load_snapshot_metadata(self):
        """Test loading snapshot metadata."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = SnapshotManager(Path(tmpdir))

            data_df = pd.DataFrame({"id": [1], "value": [10.0]})
            snapshot_spec = {"test": "spec"}

            manifest1 = manager.create_snapshot(data_df, snapshot_spec, "test")
            snapshot_id = manifest1["snapshot_id"]

            # Load metadata
            manifest2 = manager._load_snapshot_metadata(snapshot_id)

            assert manifest2["snapshot_id"] == snapshot_id
            assert manifest2["row_count"] == 1

    def test_load_snapshot_metadata_not_found(self):
        """Test loading non-existent snapshot metadata raises error."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = SnapshotManager(Path(tmpdir))

            with pytest.raises(FileNotFoundError):
                manager._load_snapshot_metadata("nonexistent")


class TestCreateSnapshotFromFiles:
    """Tests for create_snapshot_from_files function."""

    def test_create_snapshot_from_files(self):
        """Test creating snapshot from existing Parquet file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create input Parquet file
            input_file = Path(tmpdir) / "input.parquet"
            data_df = pd.DataFrame({"id": [1, 2], "value": [10.0, 20.0]})
            data_df.to_parquet(input_file)

            snapshot_spec = {"test": "spec"}

            manifest = create_snapshot_from_files(
                input_file,
                Path(tmpdir) / "snapshots",
                snapshot_spec,
                "test",
            )

            assert manifest["snapshot_type"] == "test"
            assert manifest["row_count"] == 2

