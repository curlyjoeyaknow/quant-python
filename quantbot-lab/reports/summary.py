"""Summary generation for backtest runs.

This module generates summary.json with all performance metrics.
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from contracts.schemas import PluginConfig
from metrics.base import MetricPluginRegistry

logger = logging.getLogger(__name__)


class SummaryGenerator:
    """Generates summary.json from trades and events."""

    def __init__(self, registry: Optional[MetricPluginRegistry] = None):
        """Initialize SummaryGenerator.

        Args:
            registry: Optional MetricPluginRegistry (default: use global registry)
        """
        self.registry = registry or MetricPluginRegistry

    def generate_summary(
        self,
        trades_df: pd.DataFrame,
        events_df: pd.DataFrame,
        initial_capital: float,
        metric_configs: List[PluginConfig],
        run_metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Generate summary dictionary with all metrics.

        Args:
            trades_df: DataFrame with trades
            events_df: DataFrame with events
            initial_capital: Initial capital
            metric_configs: List of MetricPlugin configurations
            run_metadata: Optional run metadata

        Returns:
            Dictionary with summary data
        """
        logger.info(f"Generating summary with {len(metric_configs)} metric plugins")

        # Initialize summary
        summary = {
            "run_metadata": run_metadata or {},
            "metrics": {},
            "capital": {
                "initial": initial_capital,
                "final": initial_capital + trades_df["pnl"].sum() if not trades_df.empty else initial_capital,
            },
        }

        # Compute metrics from each plugin
        for config in metric_configs:
            try:
                plugin = self.registry.create(
                    name=config.plugin,
                    version=config.params.get("version", "1.0.0"),
                    params=config.params,
                )

                logger.debug(f"Computing metrics with plugin: {plugin.name}")
                metrics = plugin.compute(
                    trades_df=trades_df,
                    events_df=events_df,
                    initial_capital=initial_capital,
                )

                # Add metrics to summary
                summary["metrics"].update(metrics)

            except Exception as e:
                logger.error(f"Failed to compute metrics with plugin '{config.plugin}': {e}")
                # Continue with other plugins

        logger.info(f"Summary generated with {len(summary['metrics'])} metrics")
        return summary

    def write_summary(
        self,
        summary: Dict[str, Any],
        output_file: Path,
    ) -> Dict[str, Any]:
        """Write summary to JSON file.

        Args:
            summary: Summary dictionary
            output_file: Output JSON file path

        Returns:
            Dictionary with file metadata
        """
        output_file = Path(output_file)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        logger.info(f"Writing summary to {output_file}")

        # Write JSON with pretty formatting
        with open(output_file, "w") as f:
            json.dump(summary, f, indent=2, default=str)

        # Get file size
        file_size = output_file.stat().st_size

        logger.info(f"Summary written: {file_size} bytes")

        return {
            "file_path": str(output_file),
            "file_size": file_size,
            "metric_count": len(summary.get("metrics", {})),
        }

    def load_summary(self, summary_file: Path) -> Dict[str, Any]:
        """Load summary from JSON file.

        Args:
            summary_file: Path to summary.json file

        Returns:
            Dictionary with summary data

        Raises:
            FileNotFoundError: If file doesn't exist
        """
        if not summary_file.exists():
            raise FileNotFoundError(f"Summary file not found: {summary_file}")

        logger.info(f"Loading summary from {summary_file}")

        with open(summary_file, "r") as f:
            summary = json.load(f)

        logger.info(f"Loaded summary with {len(summary.get('metrics', {}))} metrics")

        return summary

    def get_default_metric_configs(self) -> List[PluginConfig]:
        """Get default metric plugin configurations.

        Returns:
            List of PluginConfig for standard metrics
        """
        return [
            PluginConfig(plugin="BasicStats", params={"version": "1.0.0"}),
            PluginConfig(
                plugin="SharpeRatio",
                params={"version": "1.0.0", "risk_free_rate": 0.0, "periods_per_year": 252},
            ),
            PluginConfig(
                plugin="SortinoRatio",
                params={"version": "1.0.0", "target_return": 0.0, "periods_per_year": 252},
            ),
            PluginConfig(plugin="MaxDrawdown", params={"version": "1.0.0"}),
            PluginConfig(
                plugin="CalmarRatio", params={"version": "1.0.0", "periods_per_year": 252}
            ),
        ]

