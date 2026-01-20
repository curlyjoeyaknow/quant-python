"""Feature pipeline executor.

This module provides the FeaturePipelineExecutor which executes
FeaturePlugins in order and accumulates feature columns.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from contracts.schemas import PluginConfig, RunSpec
from features.base import FeaturePlugin, FeaturePluginRegistry
from features.time_fence import TimeFenceContext, TimeFenceError
from materializer.fingerprints import calculate_parquet_fingerprint

logger = logging.getLogger(__name__)


class FeaturePipelineExecutor:
    """Executes FeaturePlugins in order and accumulates feature columns."""

    def __init__(self, registry: Optional[FeaturePluginRegistry] = None):
        """Initialize FeaturePipelineExecutor.

        Args:
            registry: Optional FeaturePluginRegistry (default: use global registry)
        """
        self.registry = registry or FeaturePluginRegistry
        self._plugins: List[FeaturePlugin] = []

    def load_plugins(self, plugin_configs: List[PluginConfig]) -> None:
        """Load plugins from RunSpec configuration.

        Args:
            plugin_configs: List of PluginConfig from RunSpec.feature_pipeline

        Raises:
            ValueError: If plugin not found or invalid
        """
        self._plugins = []
        for config in plugin_configs:
            try:
                plugin = self.registry.create(
                    name=config.plugin,
                    version=config.params.get("version", "1.0.0"),
                    params=config.params,
                )
                self._plugins.append(plugin)
                logger.info(f"Loaded FeaturePlugin: {plugin.name} v{plugin.version}")
            except Exception as e:
                raise ValueError(f"Failed to load plugin '{config.plugin}': {e}") from e

    def execute(
        self,
        candles_df: pd.DataFrame,
        features_df: Optional[pd.DataFrame] = None,
        validate_immutability: bool = True,
    ) -> pd.DataFrame:
        """Execute feature pipeline on candles.

        Args:
            candles_df: Input candles DataFrame
            features_df: Optional existing features DataFrame
            validate_immutability: If True, validate no column mutations

        Returns:
            DataFrame with candles + accumulated feature columns

        Raises:
            ValueError: If execution fails or immutability violated
        """
        if candles_df.empty:
            logger.warning("Empty candles DataFrame provided")
            return candles_df.copy()

        # Start with candles copy
        result_df = candles_df.copy()

        # Track original columns to detect mutations
        original_columns = set(result_df.columns)
        if features_df is not None:
            original_columns.update(features_df.columns)
            # Merge existing features
            for col in features_df.columns:
                if col not in result_df.columns:
                    result_df[col] = features_df[col].values

        logger.info(f"Executing {len(self._plugins)} FeaturePlugins on {len(result_df)} rows")

        # Execute each plugin row by row (to enforce Time Fence API)
        for plugin_idx, plugin in enumerate(self._plugins):
            logger.debug(f"Executing plugin {plugin_idx + 1}/{len(self._plugins)}: {plugin.name}")

            # Collect new columns from plugin
            new_columns_data: Dict[str, List] = {col: [] for col in plugin.get_output_columns()}

            # Process each row
            for idx in range(len(result_df)):
                try:
                    # Create Time Fence Context for this row
                    context = TimeFenceContext(
                        candles_df=candles_df,
                        current_index=idx,
                        features_df=result_df if idx > 0 else None,
                    )

                    # Compute features for this row
                    feature_row = plugin.compute(context)

                    # Validate output
                    if not isinstance(feature_row, pd.DataFrame):
                        raise ValueError(f"Plugin {plugin.name} returned {type(feature_row)}, expected DataFrame")

                    # Extract new columns
                    # Check all columns returned by plugin (not just declared ones)
                    for col in feature_row.columns:
                        # Check if plugin is trying to mutate existing column
                        if col in result_df.columns:
                            raise ValueError(
                                f"Plugin {plugin.name} attempted to mutate existing column '{col}' "
                                "(immutability violation)"
                            )
                        # Validate column is in declared outputs (warn if not)
                        if col not in plugin.get_output_columns():
                            logger.warning(
                                f"Plugin {plugin.name} returned undeclared column '{col}' "
                                "(not in get_output_columns())"
                            )
                        new_columns_data.setdefault(col, []).append(feature_row[col].iloc[0])
                    
                    # Verify all declared columns are present
                    for col in plugin.get_output_columns():
                        if col not in feature_row.columns:
                            raise ValueError(f"Plugin {plugin.name} did not produce expected column '{col}'")

                except TimeFenceError as e:
                    raise ValueError(f"Plugin {plugin.name} violated Time Fence API at row {idx}: {e}") from e
                except Exception as e:
                    raise ValueError(f"Plugin {plugin.name} failed at row {idx}: {e}") from e

            # Add new columns to result
            for col, values in new_columns_data.items():
                # Validate column doesn't already exist (immutability check)
                if validate_immutability and col in result_df.columns:
                    if not result_df[col].equals(pd.Series(values, index=result_df.index)):
                        raise ValueError(
                            f"Plugin {plugin.name} attempted to mutate existing column '{col}' "
                            "(immutability violation)"
                        )
                result_df[col] = values

            logger.debug(f"Plugin {plugin.name} added columns: {plugin.get_output_columns()}")

        # Final immutability check
        if validate_immutability:
            final_columns = set(result_df.columns)
            mutated_columns = final_columns - original_columns - set(
                col for plugin in self._plugins for col in plugin.get_output_columns()
            )
            if mutated_columns:
                raise ValueError(f"Detected column mutations: {mutated_columns}")

        logger.info(f"Feature pipeline complete: {len(result_df.columns)} total columns")
        return result_df

    def write_features(
        self,
        features_df: pd.DataFrame,
        output_file: Path,
        schema_version: str = "1.0",
    ) -> Dict[str, any]:
        """Write features DataFrame to Parquet file with fingerprint.

        Args:
            features_df: DataFrame with features
            output_file: Output Parquet file path
            schema_version: Schema version string

        Returns:
            Dictionary with file metadata (path, fingerprint, row_count, etc.)
        """
        output_file = Path(output_file)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        logger.info(f"Writing features to {output_file}")

        # Convert DataFrame to PyArrow Table
        # Note: Features schema is dynamic (depends on plugins), so we infer it
        table = pa.Table.from_pandas(features_df)

        # Add schema version metadata
        metadata = table.schema.metadata or {}
        metadata[b"schema_version"] = schema_version.encode("utf-8")
        metadata[b"description"] = b"Feature-enhanced candles with computed indicators"
        table = table.replace_schema_metadata(metadata)

        # Write to Parquet
        pq.write_table(table, output_file, compression="snappy", write_statistics=True)

        # Calculate fingerprint
        fingerprint = calculate_parquet_fingerprint(output_file)

        logger.info(f"Features written: {len(features_df)} rows, {len(features_df.columns)} columns, fingerprint: {fingerprint[:16]}...")

        return {
            "file_path": str(output_file),
            "fingerprint": fingerprint,
            "row_count": len(features_df),
            "column_count": len(features_df.columns),
            "schema_version": schema_version,
        }

    def get_plugin_metadata(self) -> List[Dict]:
        """Get metadata for all loaded plugins.

        Returns:
            List of plugin metadata dictionaries
        """
        return [plugin.get_metadata() for plugin in self._plugins]

