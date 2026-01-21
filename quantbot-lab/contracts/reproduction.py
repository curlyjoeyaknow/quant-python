"""RunSpec reproduction logic.

This module handles loading runspec.json and reconstructing the complete
pipeline for reproducible backtest execution.

Implements T7.4 from the TODO.md:
- Load runspec.json from run folder
- Reconstruct entire pipeline from spec
- Verify reproducibility (same results)
- Handle version compatibility
"""

import json
import logging
from pathlib import Path
from typing import Any, Optional

from contracts.run_folder import load_runspec_json
from contracts.schemas import (
    ExecutionPolicyConfig,
    FillModelConfig,
    PluginConfig,
    RunSpec,
)

logger = logging.getLogger(__name__)


class RunSpecReproducer:
    """Reproduces backtest runs from RunSpec.

    Loads a runspec.json and reconstructs all pipeline components
    (features, signals, execution policies, fill model, metrics)
    for reproducible execution.
    """

    def __init__(self, runspec: RunSpec):
        """Initialize RunSpecReproducer.

        Args:
            runspec: RunSpec to reproduce
        """
        self.runspec = runspec
        self._feature_plugins: list[Any] = []
        self._signal_plugins: list[Any] = []
        self._execution_policies: list[Any] = []
        self._fill_model: Any = None
        self._metric_plugins: list[Any] = []

    @classmethod
    def from_run_folder(cls, run_folder: Path) -> "RunSpecReproducer":
        """Create reproducer from run folder.

        Args:
            run_folder: Path to run folder containing runspec.json

        Returns:
            RunSpecReproducer instance

        Raises:
            FileNotFoundError: If runspec.json not found
            ValueError: If runspec is invalid
        """
        runspec_path = Path(run_folder) / "runspec.json"
        runspec = load_runspec_json(runspec_path)
        logger.info(f"Loaded RunSpec from {runspec_path}: run_id={runspec.run_meta.run_id}")
        return cls(runspec)

    @classmethod
    def from_file(cls, runspec_path: Path) -> "RunSpecReproducer":
        """Create reproducer from runspec.json file.

        Args:
            runspec_path: Path to runspec.json file

        Returns:
            RunSpecReproducer instance
        """
        runspec = load_runspec_json(runspec_path)
        return cls(runspec)

    def build_feature_plugins(self) -> list[Any]:
        """Build feature plugins from RunSpec configuration.

        Returns:
            List of instantiated FeaturePlugin objects
        """
        from features.base import FeaturePluginRegistry

        plugins = []
        for config in self.runspec.feature_pipeline:
            try:
                plugin = FeaturePluginRegistry.create(
                    name=config.plugin,
                    version=config.params.get("version", "1.0.0"),
                    params=config.params,
                )
                plugins.append(plugin)
                logger.debug(f"Created feature plugin: {config.plugin}")
            except Exception as e:
                logger.error(f"Failed to create feature plugin '{config.plugin}': {e}")
                raise RuntimeError(f"Failed to create feature plugin '{config.plugin}': {e}") from e

        self._feature_plugins = plugins
        logger.info(f"Built {len(plugins)} feature plugins")
        return plugins

    def build_signal_plugins(self) -> list[Any]:
        """Build signal plugins from RunSpec configuration.

        Returns:
            List of instantiated SignalPlugin objects
        """
        from signals.base import SignalPluginRegistry

        plugins = []
        for config in self.runspec.signal_pipeline:
            try:
                plugin = SignalPluginRegistry.create(
                    name=config.plugin,
                    version=config.params.get("version", "1.0.0"),
                    params=config.params,
                )
                plugins.append(plugin)
                logger.debug(f"Created signal plugin: {config.plugin}")
            except Exception as e:
                logger.error(f"Failed to create signal plugin '{config.plugin}': {e}")
                raise RuntimeError(f"Failed to create signal plugin '{config.plugin}': {e}") from e

        self._signal_plugins = plugins
        logger.info(f"Built {len(plugins)} signal plugins")
        return plugins

    def build_execution_policies(self) -> list[Any]:
        """Build execution policy plugins from RunSpec configuration.

        Returns:
            List of instantiated ExecutionPolicyPlugin objects (sorted by priority)
        """
        from simulator.execution.base import ExecutionPolicyPluginRegistry

        plugins = []
        # Sort by priority (lower = higher priority)
        sorted_configs = sorted(self.runspec.execution_policy, key=lambda c: c.priority)

        for config in sorted_configs:
            try:
                plugin = ExecutionPolicyPluginRegistry.create(
                    name=config.plugin,
                    version=config.params.get("version", "1.0.0"),
                    params=config.params,
                )
                plugins.append(plugin)
                logger.debug(f"Created execution policy: {config.plugin} (priority={config.priority})")
            except Exception as e:
                logger.error(f"Failed to create execution policy '{config.plugin}': {e}")
                raise RuntimeError(f"Failed to create execution policy '{config.plugin}': {e}") from e

        self._execution_policies = plugins
        logger.info(f"Built {len(plugins)} execution policies")
        return plugins

    def build_fill_model(self) -> Any:
        """Build fill model from RunSpec configuration.

        Returns:
            Instantiated FillModel object
        """
        from simulator.fills.base import FillModelPluginRegistry

        fill_config = self.runspec.fill_model
        try:
            fill_model = FillModelPluginRegistry.create(
                name=fill_config.plugin,
                version=fill_config.params.get("version", "1.0.0"),
                params=fill_config.params,
            )
            self._fill_model = fill_model
            logger.info(f"Built fill model: {fill_config.plugin}")
            return fill_model
        except Exception as e:
            logger.error(f"Failed to create fill model '{fill_config.plugin}': {e}")
            raise RuntimeError(f"Failed to create fill model '{fill_config.plugin}': {e}") from e

    def build_metric_plugins(self, metric_configs: Optional[list[PluginConfig]] = None) -> list[Any]:
        """Build metric plugins.

        Args:
            metric_configs: Optional list of metric plugin configs.
                           If None, uses default metrics.

        Returns:
            List of instantiated MetricPlugin objects
        """
        from metrics.base import MetricPluginRegistry
        from reports.summary import SummaryGenerator

        if metric_configs is None:
            # Use default metrics
            generator = SummaryGenerator()
            metric_configs = generator.get_default_metric_configs()

        plugins = []
        for config in metric_configs:
            try:
                plugin = MetricPluginRegistry.create(
                    name=config.plugin,
                    version=config.params.get("version", "1.0.0"),
                    params=config.params,
                )
                plugins.append(plugin)
                logger.debug(f"Created metric plugin: {config.plugin}")
            except Exception as e:
                logger.warning(f"Failed to create metric plugin '{config.plugin}': {e}")
                # Continue with other plugins

        self._metric_plugins = plugins
        logger.info(f"Built {len(plugins)} metric plugins")
        return plugins

    def build_all(self) -> dict[str, Any]:
        """Build all pipeline components from RunSpec.

        Returns:
            Dictionary with all built components:
            - feature_plugins: List of FeaturePlugin
            - signal_plugins: List of SignalPlugin
            - execution_policies: List of ExecutionPolicyPlugin
            - fill_model: FillModel
            - metric_plugins: List of MetricPlugin
        """
        logger.info(f"Building pipeline from RunSpec: {self.runspec.run_meta.run_id}")

        return {
            "feature_plugins": self.build_feature_plugins(),
            "signal_plugins": self.build_signal_plugins(),
            "execution_policies": self.build_execution_policies(),
            "fill_model": self.build_fill_model(),
            "metric_plugins": self.build_metric_plugins(),
        }

    def get_seed(self) -> Optional[int]:
        """Get random seed from RunSpec for deterministic execution.

        Returns:
            Seed value or None if not set
        """
        return self.runspec.run_meta.seed

    def get_time_range(self) -> tuple:
        """Get time range from RunSpec.

        Returns:
            Tuple of (start_ts, end_ts)
        """
        return (self.runspec.time_range.start_ts, self.runspec.time_range.end_ts)

    def get_universe(self) -> dict[str, Any]:
        """Get universe configuration from RunSpec.

        Returns:
            Dictionary with universe settings
        """
        return {
            "chains": self.runspec.universe.chains,
            "mints": self.runspec.universe.mints,
            "callers": self.runspec.universe.callers,
        }

    def get_data_config(self) -> dict[str, Any]:
        """Get data configuration from RunSpec.

        Returns:
            Dictionary with data configuration
        """
        return {
            "candle_interval": self.runspec.data.candle_interval,
            "lookback_windows": self.runspec.data.lookback_windows,
        }

    def get_constraints(self) -> dict[str, Any]:
        """Get simulation constraints from RunSpec.

        Returns:
            Dictionary with constraints
        """
        return {
            "max_concurrent_trades": self.runspec.constraints.max_concurrent_trades,
            "max_drawdown": self.runspec.constraints.max_drawdown,
            "capital_model": self.runspec.constraints.capital_model,
        }

    def verify_version_compatibility(self, current_version: str) -> bool:
        """Verify version compatibility between RunSpec and current engine.

        Args:
            current_version: Current engine version

        Returns:
            True if compatible, False otherwise

        Note:
            Currently checks major version only. Future versions may
            implement more sophisticated compatibility checking.
        """
        runspec_version = self.runspec.run_meta.engine_version

        # Parse versions (simple major.minor.patch format)
        try:
            runspec_major = int(runspec_version.split(".")[0])
            current_major = int(current_version.split(".")[0])

            if runspec_major != current_major:
                logger.warning(
                    f"Major version mismatch: runspec={runspec_version}, current={current_version}"
                )
                return False

            return True
        except (ValueError, IndexError):
            logger.warning(f"Could not parse versions: runspec={runspec_version}, current={current_version}")
            return False

    def to_summary(self) -> dict[str, Any]:
        """Generate summary of RunSpec configuration.

        Returns:
            Dictionary summarizing the RunSpec
        """
        return {
            "run_id": str(self.runspec.run_meta.run_id),
            "engine_version": self.runspec.run_meta.engine_version,
            "seed": self.runspec.run_meta.seed,
            "time_range": {
                "start": self.runspec.time_range.start_ts.isoformat(),
                "end": self.runspec.time_range.end_ts.isoformat(),
            },
            "universe": self.get_universe(),
            "feature_count": len(self.runspec.feature_pipeline),
            "signal_count": len(self.runspec.signal_pipeline),
            "execution_policy_count": len(self.runspec.execution_policy),
            "fill_model": self.runspec.fill_model.plugin,
        }


def reproduce_from_run_folder(run_folder: Path) -> dict[str, Any]:
    """Convenience function to reproduce pipeline from run folder.

    Args:
        run_folder: Path to run folder

    Returns:
        Dictionary with all pipeline components
    """
    reproducer = RunSpecReproducer.from_run_folder(run_folder)
    return reproducer.build_all()


def compare_runspecs(spec1: RunSpec, spec2: RunSpec) -> dict[str, Any]:
    """Compare two RunSpecs for differences.

    Args:
        spec1: First RunSpec
        spec2: Second RunSpec

    Returns:
        Dictionary with comparison results
    """
    differences = {}

    # Compare seeds
    if spec1.run_meta.seed != spec2.run_meta.seed:
        differences["seed"] = {
            "spec1": spec1.run_meta.seed,
            "spec2": spec2.run_meta.seed,
        }

    # Compare time ranges
    if spec1.time_range != spec2.time_range:
        differences["time_range"] = {
            "spec1": {
                "start": spec1.time_range.start_ts.isoformat(),
                "end": spec1.time_range.end_ts.isoformat(),
            },
            "spec2": {
                "start": spec2.time_range.start_ts.isoformat(),
                "end": spec2.time_range.end_ts.isoformat(),
            },
        }

    # Compare feature pipelines
    if len(spec1.feature_pipeline) != len(spec2.feature_pipeline):
        differences["feature_pipeline_length"] = {
            "spec1": len(spec1.feature_pipeline),
            "spec2": len(spec2.feature_pipeline),
        }
    else:
        for i, (f1, f2) in enumerate(zip(spec1.feature_pipeline, spec2.feature_pipeline)):
            if f1.plugin != f2.plugin or f1.params != f2.params:
                if "feature_pipeline" not in differences:
                    differences["feature_pipeline"] = []
                differences["feature_pipeline"].append({
                    "index": i,
                    "spec1": {"plugin": f1.plugin, "params": f1.params},
                    "spec2": {"plugin": f2.plugin, "params": f2.params},
                })

    # Compare signal pipelines
    if len(spec1.signal_pipeline) != len(spec2.signal_pipeline):
        differences["signal_pipeline_length"] = {
            "spec1": len(spec1.signal_pipeline),
            "spec2": len(spec2.signal_pipeline),
        }

    # Compare execution policies
    if len(spec1.execution_policy) != len(spec2.execution_policy):
        differences["execution_policy_length"] = {
            "spec1": len(spec1.execution_policy),
            "spec2": len(spec2.execution_policy),
        }

    # Compare fill models
    if spec1.fill_model.plugin != spec2.fill_model.plugin:
        differences["fill_model"] = {
            "spec1": spec1.fill_model.plugin,
            "spec2": spec2.fill_model.plugin,
        }

    return {
        "identical": len(differences) == 0,
        "differences": differences,
        "difference_count": len(differences),
    }

