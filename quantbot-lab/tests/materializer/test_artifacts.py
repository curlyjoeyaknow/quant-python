"""Tests for artifact manifest generation."""

import tempfile
import json
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from materializer.artifacts import ArtifactManifest


class TestArtifactManifest:
    """Tests for ArtifactManifest."""

    def test_initialization(self):
        """Test manifest initialization."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manifest = ArtifactManifest("run-123", "0.1.0", tmpdir)
            
            assert manifest.run_id == "run-123"
            assert manifest.engine_version == "0.1.0"
            assert manifest.output_dir == Path(tmpdir)
            assert manifest.artifacts["run_id"] == "run-123"
            assert manifest.artifacts["engine_version"] == "0.1.0"

    def test_add_input_artifact(self):
        """Test adding input artifact."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manifest = ArtifactManifest("run-123", "0.1.0", tmpdir)
            
            # Create a test Parquet file
            data = pa.table({"id": ["1", "2"], "value": [100.0, 200.0]})
            parquet_file = Path(tmpdir) / "alerts.parquet"
            pq.write_table(data, parquet_file)
            
            min_ts = datetime(2024, 1, 1, tzinfo=timezone.utc)
            max_ts = datetime(2024, 1, 31, tzinfo=timezone.utc)
            
            manifest.add_input_artifact(
                name="alerts",
                file_path=parquet_file,
                schema_version="1.0",
                row_count=2,
                min_ts=min_ts,
                max_ts=max_ts,
            )
            
            assert "alerts" in manifest.artifacts["inputs"]
            artifact = manifest.artifacts["inputs"]["alerts"]
            assert artifact["row_count"] == 2
            assert artifact["schema_version"] == "1.0"
            assert "fingerprint" in artifact

    def test_add_output_artifact(self):
        """Test adding output artifact."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manifest = ArtifactManifest("run-123", "0.1.0", tmpdir)
            
            # Create a test Parquet file
            data = pa.table({"trade_id": ["1", "2"], "pnl": [100.0, -50.0]})
            parquet_file = Path(tmpdir) / "trades.parquet"
            pq.write_table(data, parquet_file)
            
            manifest.add_output_artifact(
                name="trades",
                file_path=parquet_file,
                schema_version="1.0",
                row_count=2,
            )
            
            assert "trades" in manifest.artifacts["outputs"]
            artifact = manifest.artifacts["outputs"]["trades"]
            assert artifact["row_count"] == 2

    def test_add_output_artifact_json(self):
        """Test adding JSON output artifact."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manifest = ArtifactManifest("run-123", "0.1.0", tmpdir)
            
            json_file = Path(tmpdir) / "summary.json"
            json_file.write_text(json.dumps({"total_trades": 10}))
            
            manifest.add_output_artifact(
                name="summary",
                file_path=json_file,
                schema_version="1.0",
                row_count=0,
                artifact_type="json",
            )
            
            artifact = manifest.artifacts["outputs"]["summary"]
            assert artifact["type"] == "json"

    def test_add_metadata(self):
        """Test adding metadata."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manifest = ArtifactManifest("run-123", "0.1.0", tmpdir)
            
            manifest.add_metadata("key1", "value1")
            manifest.add_metadata("key2", {"nested": "value"})
            
            assert manifest.artifacts["metadata"]["key1"] == "value1"
            assert manifest.artifacts["metadata"]["key2"] == {"nested": "value"}

    def test_write_manifest(self):
        """Test writing manifest to file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manifest = ArtifactManifest("run-123", "0.1.0", tmpdir)
            
            manifest_file = manifest.write()
            
            assert manifest_file.exists()
            assert manifest_file.name == "artifacts.json"
            
            # Verify content
            content = json.loads(manifest_file.read_text())
            assert content["run_id"] == "run-123"
            assert content["engine_version"] == "0.1.0"

    def test_validate_manifest_static(self):
        """Test validating manifest using static method."""
        artifacts_dict = {
            "run_id": "run-123",
            "created_at": "2024-01-01T00:00:00",
            "engine_version": "0.1.0",
            "inputs": {},
            "outputs": {},
            "metadata": {},
        }
        
        assert ArtifactManifest.validate(artifacts_dict) is True

    def test_validate_manifest_invalid(self):
        """Test validating invalid manifest."""
        invalid_dict = {
            "run_id": "run-123",
            # Missing required fields
        }
        
        assert ArtifactManifest.validate(invalid_dict) is False

    def test_load_manifest(self):
        """Test loading manifest from file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manifest = ArtifactManifest("run-123", "0.1.0", tmpdir)
            manifest_file = manifest.write()
            
            loaded = ArtifactManifest.load(manifest_file)
            
            assert loaded["run_id"] == "run-123"
            assert loaded["engine_version"] == "0.1.0"

    def test_set_runspec_hash(self):
        """Test setting RunSpec hash."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manifest = ArtifactManifest("run-123", "0.1.0", tmpdir)
            
            manifest.set_runspec_hash("abc123")
            
            assert manifest.artifacts["runspec_hash"] == "abc123"

