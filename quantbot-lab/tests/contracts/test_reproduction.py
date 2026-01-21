"""Tests for RunSpec reproduction module.

Tests T7.4: RunSpec reproduction logic.
"""

import json
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest

from contracts.reproduction import (
    RunSpecReproducer,
    compare_runspecs,
    reproduce_from_run_folder,
)
from contracts.run_folder import create_runspec_json
from contracts.schemas import (
    ArtifactPlan,
    Constraints,
    DataConfig,
    ExecutionPolicyConfig,
    FillModelConfig,
    PluginConfig,
    RunMeta,
    RunSpec,
    TimeRange,
    Universe,
)


@pytest.fixture
def temp_dir():
    """Create temporary directory for test files."""
    temp_path = Path(tempfile.mkdtemp())
    yield temp_path
    shutil.rmtree(temp_path, ignore_errors=True)


@pytest.fixture
def sample_runspec() -> RunSpec:
    """Create sample RunSpec for testing."""
    return RunSpec(
        run_meta=RunMeta(
            run_id=uuid4(),
            created_at=datetime.now(timezone.utc),
            engine_version="1.0.0",
            seed=42,
        ),
        universe=Universe(
            chains=["solana"],
            mints=["SOL"],
            callers=["pump_fun"],
        ),
        time_range=TimeRange(
            start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_ts=datetime(2024, 1, 31, tzinfo=timezone.utc),
        ),
        data=DataConfig(
            candle_interval="5m",
            lookback_windows={"sma": 20, "ema": 12},
        ),
        feature_pipeline=[
            PluginConfig(plugin="SMA", params={"window": 20}),
            PluginConfig(plugin="EMA", params={"window": 12}),
            PluginConfig(plugin="RSI", params={"window": 14}),
        ],
        signal_pipeline=[
            PluginConfig(plugin="CrossAboveVWAP", params={}),
        ],
        execution_policy=[
            ExecutionPolicyConfig(plugin="TrailingStop", priority=1, params={"trail_pct": 0.02}),
            ExecutionPolicyConfig(plugin="PositionSizing", priority=2, params={"risk_pct": 0.01}),
        ],
        fill_model=FillModelConfig(plugin="ClosePriceFill", params={}),
        constraints=Constraints(
            max_concurrent_trades=5,
            max_drawdown=0.15,
            capital_model="fixed",
        ),
        artifact_plan=ArtifactPlan(
            write_features=True,
            write_signals=True,
            write_events=True,
            write_trades=True,
            write_metrics=True,
        ),
    )


@pytest.fixture
def run_folder_with_runspec(temp_dir, sample_runspec) -> Path:
    """Create a run folder with runspec.json."""
    run_folder = temp_dir / "run_test"
    run_folder.mkdir(parents=True)
    
    # Create runspec.json
    runspec_path = run_folder / "runspec.json"
    create_runspec_json(sample_runspec, runspec_path)
    
    # Create empty artifacts.json
    artifacts_path = run_folder / "artifacts.json"
    with open(artifacts_path, "w") as f:
        json.dump({"inputs": {}, "outputs": {}}, f)
    
    return run_folder


class TestRunSpecReproducer:
    """Tests for RunSpecReproducer class."""

    def test_init_with_runspec(self, sample_runspec):
        """Test initialization with RunSpec."""
        reproducer = RunSpecReproducer(sample_runspec)
        
        assert reproducer.runspec == sample_runspec
        assert reproducer._feature_plugins == []
        assert reproducer._signal_plugins == []

    def test_from_run_folder(self, run_folder_with_runspec, sample_runspec):
        """Test creating reproducer from run folder."""
        reproducer = RunSpecReproducer.from_run_folder(run_folder_with_runspec)
        
        assert reproducer.runspec is not None
        assert reproducer.runspec.run_meta.seed == sample_runspec.run_meta.seed

    def test_from_file(self, temp_dir, sample_runspec):
        """Test creating reproducer from runspec.json file."""
        runspec_path = temp_dir / "runspec.json"
        create_runspec_json(sample_runspec, runspec_path)
        
        reproducer = RunSpecReproducer.from_file(runspec_path)
        
        assert reproducer.runspec.run_meta.engine_version == "1.0.0"

    def test_from_run_folder_not_found(self, temp_dir):
        """Test error when run folder doesn't have runspec.json."""
        empty_folder = temp_dir / "empty"
        empty_folder.mkdir()
        
        with pytest.raises(FileNotFoundError):
            RunSpecReproducer.from_run_folder(empty_folder)


class TestReproducerGetters:
    """Tests for reproducer getter methods."""

    def test_get_seed(self, sample_runspec):
        """Test getting seed from RunSpec."""
        reproducer = RunSpecReproducer(sample_runspec)
        
        assert reproducer.get_seed() == 42

    def test_get_seed_none(self, sample_runspec):
        """Test getting seed when None."""
        sample_runspec.run_meta.seed = None
        reproducer = RunSpecReproducer(sample_runspec)
        
        assert reproducer.get_seed() is None

    def test_get_time_range(self, sample_runspec):
        """Test getting time range from RunSpec."""
        reproducer = RunSpecReproducer(sample_runspec)
        
        start_ts, end_ts = reproducer.get_time_range()
        
        assert start_ts == sample_runspec.time_range.start_ts
        assert end_ts == sample_runspec.time_range.end_ts

    def test_get_universe(self, sample_runspec):
        """Test getting universe from RunSpec."""
        reproducer = RunSpecReproducer(sample_runspec)
        
        universe = reproducer.get_universe()
        
        assert universe["chains"] == ["solana"]
        assert universe["mints"] == ["SOL"]
        assert universe["callers"] == ["pump_fun"]

    def test_get_data_config(self, sample_runspec):
        """Test getting data config from RunSpec."""
        reproducer = RunSpecReproducer(sample_runspec)
        
        data_config = reproducer.get_data_config()
        
        assert data_config["candle_interval"] == "5m"
        assert data_config["lookback_windows"] == {"sma": 20, "ema": 12}

    def test_get_constraints(self, sample_runspec):
        """Test getting constraints from RunSpec."""
        reproducer = RunSpecReproducer(sample_runspec)
        
        constraints = reproducer.get_constraints()
        
        assert constraints["max_concurrent_trades"] == 5
        assert constraints["max_drawdown"] == 0.15
        assert constraints["capital_model"] == "fixed"


class TestVersionCompatibility:
    """Tests for version compatibility checking."""

    def test_same_major_version_compatible(self, sample_runspec):
        """Test that same major version is compatible."""
        reproducer = RunSpecReproducer(sample_runspec)
        
        assert reproducer.verify_version_compatibility("1.0.0") is True
        assert reproducer.verify_version_compatibility("1.1.0") is True
        assert reproducer.verify_version_compatibility("1.2.5") is True

    def test_different_major_version_incompatible(self, sample_runspec):
        """Test that different major version is incompatible."""
        reproducer = RunSpecReproducer(sample_runspec)
        
        assert reproducer.verify_version_compatibility("2.0.0") is False
        assert reproducer.verify_version_compatibility("0.9.0") is False

    def test_invalid_version_format(self, sample_runspec):
        """Test handling of invalid version format."""
        reproducer = RunSpecReproducer(sample_runspec)
        
        # Invalid formats return False
        assert reproducer.verify_version_compatibility("invalid") is False
        assert reproducer.verify_version_compatibility("") is False


class TestToSummary:
    """Tests for RunSpec summary generation."""

    def test_to_summary_structure(self, sample_runspec):
        """Test summary structure."""
        reproducer = RunSpecReproducer(sample_runspec)
        
        summary = reproducer.to_summary()
        
        assert "run_id" in summary
        assert "engine_version" in summary
        assert "seed" in summary
        assert "time_range" in summary
        assert "universe" in summary
        assert "feature_count" in summary
        assert "signal_count" in summary
        assert "execution_policy_count" in summary
        assert "fill_model" in summary

    def test_to_summary_values(self, sample_runspec):
        """Test summary values."""
        reproducer = RunSpecReproducer(sample_runspec)
        
        summary = reproducer.to_summary()
        
        assert summary["seed"] == 42
        assert summary["engine_version"] == "1.0.0"
        assert summary["feature_count"] == 3
        assert summary["signal_count"] == 1
        assert summary["execution_policy_count"] == 2
        assert summary["fill_model"] == "ClosePriceFill"


class TestBuildPlugins:
    """Tests for building plugins from RunSpec."""

    def test_build_metric_plugins(self, sample_runspec):
        """Test building metric plugins with defaults."""
        # Import to register plugins
        import metrics.plugins  # noqa
        
        reproducer = RunSpecReproducer(sample_runspec)
        plugins = reproducer.build_metric_plugins()
        
        # Should have default metrics
        assert len(plugins) >= 5
        
        # Check plugin names
        plugin_names = [p.name for p in plugins]
        assert "BasicStats" in plugin_names
        assert "SharpeRatio" in plugin_names

    def test_build_metric_plugins_custom_configs(self, sample_runspec):
        """Test building metric plugins with custom configs."""
        import metrics.plugins  # noqa
        
        custom_configs = [
            PluginConfig(plugin="BasicStats", params={}),
            PluginConfig(plugin="MaxDrawdown", params={}),
        ]
        
        reproducer = RunSpecReproducer(sample_runspec)
        plugins = reproducer.build_metric_plugins(metric_configs=custom_configs)
        
        assert len(plugins) == 2


class TestCompareRunspecs:
    """Tests for RunSpec comparison."""

    def test_identical_runspecs(self, sample_runspec):
        """Test comparing identical RunSpecs."""
        spec1 = sample_runspec
        # Create a copy with same values
        spec2 = RunSpec(
            run_meta=RunMeta(
                run_id=spec1.run_meta.run_id,
                created_at=spec1.run_meta.created_at,
                engine_version=spec1.run_meta.engine_version,
                seed=spec1.run_meta.seed,
            ),
            universe=Universe(
                chains=spec1.universe.chains,
                mints=spec1.universe.mints,
                callers=spec1.universe.callers,
            ),
            time_range=TimeRange(
                start_ts=spec1.time_range.start_ts,
                end_ts=spec1.time_range.end_ts,
            ),
            data=DataConfig(
                candle_interval=spec1.data.candle_interval,
                lookback_windows=spec1.data.lookback_windows,
            ),
            feature_pipeline=spec1.feature_pipeline,
            signal_pipeline=spec1.signal_pipeline,
            execution_policy=spec1.execution_policy,
            fill_model=spec1.fill_model,
            constraints=spec1.constraints,
            artifact_plan=spec1.artifact_plan,
        )
        
        result = compare_runspecs(spec1, spec2)
        
        assert result["identical"] is True
        assert result["difference_count"] == 0

    def test_different_seeds(self, sample_runspec):
        """Test comparing RunSpecs with different seeds."""
        spec1 = sample_runspec
        spec2 = RunSpec(
            run_meta=RunMeta(
                run_id=uuid4(),
                engine_version="1.0.0",
                seed=123,  # Different seed
            ),
            universe=spec1.universe,
            time_range=spec1.time_range,
            data=spec1.data,
            feature_pipeline=spec1.feature_pipeline,
            signal_pipeline=spec1.signal_pipeline,
            execution_policy=spec1.execution_policy,
            fill_model=spec1.fill_model,
            constraints=spec1.constraints,
            artifact_plan=spec1.artifact_plan,
        )
        
        result = compare_runspecs(spec1, spec2)
        
        assert result["identical"] is False
        assert "seed" in result["differences"]
        assert result["differences"]["seed"]["spec1"] == 42
        assert result["differences"]["seed"]["spec2"] == 123

    def test_different_time_ranges(self, sample_runspec):
        """Test comparing RunSpecs with different time ranges."""
        spec1 = sample_runspec
        spec2 = RunSpec(
            run_meta=spec1.run_meta,
            universe=spec1.universe,
            time_range=TimeRange(
                start_ts=datetime(2024, 2, 1, tzinfo=timezone.utc),  # Different
                end_ts=datetime(2024, 2, 28, tzinfo=timezone.utc),
            ),
            data=spec1.data,
            feature_pipeline=spec1.feature_pipeline,
            signal_pipeline=spec1.signal_pipeline,
            execution_policy=spec1.execution_policy,
            fill_model=spec1.fill_model,
            constraints=spec1.constraints,
            artifact_plan=spec1.artifact_plan,
        )
        
        result = compare_runspecs(spec1, spec2)
        
        assert result["identical"] is False
        assert "time_range" in result["differences"]

    def test_different_feature_pipeline_length(self, sample_runspec):
        """Test comparing RunSpecs with different feature pipeline lengths."""
        spec1 = sample_runspec
        spec2 = RunSpec(
            run_meta=spec1.run_meta,
            universe=spec1.universe,
            time_range=spec1.time_range,
            data=spec1.data,
            feature_pipeline=[
                PluginConfig(plugin="SMA", params={"window": 20}),
                # Only 1 feature instead of 3
            ],
            signal_pipeline=spec1.signal_pipeline,
            execution_policy=spec1.execution_policy,
            fill_model=spec1.fill_model,
            constraints=spec1.constraints,
            artifact_plan=spec1.artifact_plan,
        )
        
        result = compare_runspecs(spec1, spec2)
        
        assert result["identical"] is False
        assert "feature_pipeline_length" in result["differences"]

    def test_different_fill_model(self, sample_runspec):
        """Test comparing RunSpecs with different fill models."""
        spec1 = sample_runspec
        spec2 = RunSpec(
            run_meta=spec1.run_meta,
            universe=spec1.universe,
            time_range=spec1.time_range,
            data=spec1.data,
            feature_pipeline=spec1.feature_pipeline,
            signal_pipeline=spec1.signal_pipeline,
            execution_policy=spec1.execution_policy,
            fill_model=FillModelConfig(plugin="DifferentFill", params={}),  # Different
            constraints=spec1.constraints,
            artifact_plan=spec1.artifact_plan,
        )
        
        result = compare_runspecs(spec1, spec2)
        
        assert result["identical"] is False
        assert "fill_model" in result["differences"]


class TestReproduceFromRunFolder:
    """Tests for convenience function."""

    def test_reproduce_from_run_folder(self, run_folder_with_runspec):
        """Test convenience function for reproduction."""
        # Import to register all plugins
        import metrics.plugins  # noqa
        import features.plugins  # noqa
        import signals.plugins  # noqa
        import simulator.execution.plugins  # noqa
        import simulator.fills.plugins  # noqa
        
        components = reproduce_from_run_folder(run_folder_with_runspec)
        
        assert "feature_plugins" in components
        assert "signal_plugins" in components
        assert "execution_policies" in components
        assert "fill_model" in components
        assert "metric_plugins" in components
        
        # Metric plugins should be built
        assert len(components["metric_plugins"]) >= 5

