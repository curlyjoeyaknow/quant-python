"""Tests for run folder validation."""

import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd
import pytest

from contracts.run_folder import (
    RunFolderValidator,
    create_runspec_json,
    load_runspec_json,
    validate_run_folder,
)
from contracts.schemas import (
    DataConfig,
    FillModelConfig,
    PluginConfig,
    RunMeta,
    RunSpec,
    TimeRange,
    Universe,
)
from contracts.validation import ContractValidationError


class TestRunFolderValidator:
    """Tests for RunFolderValidator."""

    def test_validate_nonexistent_folder(self, tmp_path):
        """Test validating non-existent folder."""
        validator = RunFolderValidator(tmp_path / "nonexistent")

        with pytest.raises(ContractValidationError):
            validator.validate(strict=True)

        # Non-strict mode
        assert not validator.validate(strict=False)
        assert len(validator.errors) > 0

    def test_validate_empty_folder(self, tmp_path):
        """Test validating empty folder."""
        run_folder = tmp_path / "run_001"
        run_folder.mkdir()

        validator = RunFolderValidator(run_folder)

        with pytest.raises(ContractValidationError):
            validator.validate(strict=True)

        # Should have errors for missing required files
        assert "runspec.json" in str(validator.errors)
        assert "artifacts.json" in str(validator.errors)

    def test_validate_with_runspec_only(self, tmp_path):
        """Test validating folder with only runspec.json."""
        run_folder = tmp_path / "run_001"
        run_folder.mkdir()

        # Create minimal runspec
        runspec = RunSpec(
            run_meta=RunMeta(engine_version="1.0.0"),
            universe=Universe(),
            time_range=TimeRange(
                start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
                end_ts=datetime(2024, 1, 2, tzinfo=timezone.utc),
            ),
            data=DataConfig(),
        )

        create_runspec_json(runspec, run_folder / "runspec.json")

        validator = RunFolderValidator(run_folder)

        # Should still fail due to missing artifacts.json
        with pytest.raises(ContractValidationError):
            validator.validate(strict=True)

    def test_validate_complete_folder(self, tmp_path):
        """Test validating complete folder."""
        run_folder = tmp_path / "run_001"
        run_folder.mkdir()

        # Create runspec.json
        runspec = RunSpec(
            run_meta=RunMeta(engine_version="1.0.0"),
            universe=Universe(),
            time_range=TimeRange(
                start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
                end_ts=datetime(2024, 1, 2, tzinfo=timezone.utc),
            ),
            data=DataConfig(),
        )
        create_runspec_json(runspec, run_folder / "runspec.json")

        # Create artifacts.json
        artifacts = {
            "run_id": str(uuid4()),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "engine_version": "1.0.0",
            "inputs": {},
            "outputs": {},
            "metadata": {},
        }
        with open(run_folder / "artifacts.json", "w") as f:
            json.dump(artifacts, f)

        # Create output files (empty for now)
        (run_folder / "events.parquet").touch()
        (run_folder / "trades.parquet").touch()
        (run_folder / "summary.json").touch()

        validator = RunFolderValidator(run_folder)

        # Should pass (with warnings about empty files)
        assert validator.validate(strict=False)

    def test_get_validation_report(self, tmp_path):
        """Test getting validation report."""
        run_folder = tmp_path / "run_001"
        run_folder.mkdir()

        validator = RunFolderValidator(run_folder)
        validator.validate(strict=False)

        report = validator.get_validation_report()
        assert "run_folder" in report
        assert "valid" in report
        assert "errors" in report
        assert "warnings" in report
        assert report["valid"] == False  # Should be invalid due to missing files


class TestRunSpecJSON:
    """Tests for runspec.json creation and loading."""

    def test_create_runspec_json(self, tmp_path):
        """Test creating runspec.json."""
        runspec = RunSpec(
            run_meta=RunMeta(engine_version="1.0.0", seed=42),
            universe=Universe(mints=["mint1", "mint2"]),
            time_range=TimeRange(
                start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
                end_ts=datetime(2024, 1, 2, tzinfo=timezone.utc),
            ),
            data=DataConfig(candle_interval="5m"),
            feature_pipeline=[
                PluginConfig(plugin="SMA", params={"window": 20}),
                PluginConfig(plugin="RSI", params={"window": 14}),
            ],
            signal_pipeline=[PluginConfig(plugin="CrossAboveVWAP", params={})],
        )

        output_path = tmp_path / "runspec.json"
        create_runspec_json(runspec, output_path)

        assert output_path.exists()

        # Verify contents
        with open(output_path, "r") as f:
            data = json.load(f)

        assert data["run_meta"]["engine_version"] == "1.0.0"
        assert data["run_meta"]["seed"] == 42
        assert len(data["feature_pipeline"]) == 2
        assert len(data["signal_pipeline"]) == 1

    def test_load_runspec_json(self, tmp_path):
        """Test loading runspec.json."""
        runspec = RunSpec(
            run_meta=RunMeta(engine_version="1.0.0"),
            universe=Universe(),
            time_range=TimeRange(
                start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
                end_ts=datetime(2024, 1, 2, tzinfo=timezone.utc),
            ),
            data=DataConfig(),
        )

        output_path = tmp_path / "runspec.json"
        create_runspec_json(runspec, output_path)

        # Load it back
        loaded_runspec = load_runspec_json(output_path)

        assert loaded_runspec.run_meta.engine_version == "1.0.0"
        assert loaded_runspec.data.candle_interval == "5m"

    def test_load_invalid_runspec(self, tmp_path):
        """Test loading invalid runspec.json."""
        # Create invalid JSON
        output_path = tmp_path / "runspec.json"
        with open(output_path, "w") as f:
            f.write("{invalid json")

        with pytest.raises(json.JSONDecodeError):
            load_runspec_json(output_path)

    def test_load_nonexistent_runspec(self, tmp_path):
        """Test loading non-existent runspec.json."""
        with pytest.raises(FileNotFoundError):
            load_runspec_json(tmp_path / "nonexistent.json")


class TestValidateRunFolder:
    """Tests for validate_run_folder convenience function."""

    def test_validate_run_folder_strict(self, tmp_path):
        """Test validate_run_folder with strict mode."""
        run_folder = tmp_path / "run_001"
        run_folder.mkdir()

        with pytest.raises(ContractValidationError):
            validate_run_folder(run_folder, strict=True)

    def test_validate_run_folder_non_strict(self, tmp_path):
        """Test validate_run_folder with non-strict mode."""
        run_folder = tmp_path / "run_001"
        run_folder.mkdir()

        result = validate_run_folder(run_folder, strict=False)
        assert result == False

