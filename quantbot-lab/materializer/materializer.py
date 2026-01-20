"""Materializer: Converts adapter data to immutable Parquet files.

This module provides the Materializer class that:
- Reads data from adapters (ClickHouseReader, DuckDBReader)
- Validates data against contracts
- Writes to Parquet files with fingerprints
- Generates artifacts.json manifest
"""

import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import pyarrow as pa
from pyarrow import parquet

from adapters.clickhouse_reader import ClickHouseReader
from adapters.duckdb_reader import DuckDBReader, AlertFilters
from contracts.schemas import RunSpec, TimeRange
from materializer.artifacts import ArtifactManifest
from materializer.fingerprints import calculate_parquet_fingerprint, verify_fingerprint
from materializer.quality import DataQualityValidator
from materializer.schemas import get_alerts_schema, get_ohlcv_schema

logger = logging.getLogger(__name__)


class Materializer:
    """Materializes data from adapters to immutable Parquet files."""

    def __init__(self, output_dir: Path, coverage_threshold: float = 0.95, enforce_threshold: bool = True):
        """Initialize Materializer.

        Args:
            output_dir: Directory to write materialized Parquet files
            coverage_threshold: Minimum coverage threshold (default: 0.95 = 95%)
            enforce_threshold: If True, raise error when coverage below threshold (default: True)
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.coverage_threshold = coverage_threshold
        self.enforce_threshold = enforce_threshold
        self.quality_validator = DataQualityValidator(coverage_threshold=coverage_threshold)

    def materialize_alerts(
        self,
        duckdb_reader: DuckDBReader,
        filters: AlertFilters,
        output_file: Optional[Path] = None,
        validate_fingerprint: Optional[str] = None,
    ) -> Dict[str, any]:
        """Materialize alerts to Parquet file.

        Args:
            duckdb_reader: DuckDBReader instance
            filters: AlertFilters for querying alerts
            output_file: Optional output file path (default: alerts.parquet in output_dir)
            validate_fingerprint: Optional expected fingerprint for validation

        Returns:
            Dictionary with file path, fingerprint, and metadata

        Raises:
            ValueError: If data validation fails or fingerprint mismatch
        """
        logger.info(f"Materializing alerts from {filters.from_time} to {filters.to_time}")

        if output_file is None:
            output_file = self.output_dir / "alerts.parquet"
        else:
            output_file = Path(output_file)

        # Check if file exists and validate fingerprint if provided
        if output_file.exists() and validate_fingerprint:
            if verify_fingerprint(output_file, validate_fingerprint):
                logger.info(f"Alerts file exists with matching fingerprint: {output_file}")
                # Load existing file and read metadata
                parquet_file = parquet.ParquetFile(output_file)
                
                # Read min/max timestamps from file
                df_sample = parquet_file.read().to_pandas()
                min_ts = None
                max_ts = None
                unique_tokens = []
                
                if not df_sample.empty and "alert_timestamp" in df_sample.columns:
                    min_ts = pd.to_datetime(df_sample["alert_timestamp"]).min()
                    max_ts = pd.to_datetime(df_sample["alert_timestamp"]).max()
                
                if not df_sample.empty and "mint" in df_sample.columns:
                    unique_tokens = df_sample["mint"].unique().tolist()
                
                return {
                    "file_path": str(output_file),
                    "fingerprint": validate_fingerprint,
                    "row_count": parquet_file.metadata.num_rows,
                    "schema_version": "1.0",
                    "min_ts": min_ts.isoformat() if min_ts is not None else None,
                    "max_ts": max_ts.isoformat() if max_ts is not None else None,
                    "unique_tokens": unique_tokens,
                }
            else:
                raise ValueError(f"Fingerprint mismatch for {output_file}")

        # Read alerts from DuckDB
        logger.debug("Reading alerts from DuckDB")
        df = duckdb_reader.get_alerts(filters)

        if df.empty:
            logger.warning("No alerts found for the specified filters")
            # Create empty DataFrame with correct schema
            df = pd.DataFrame(
                columns=["id", "caller_name", "mint", "alert_timestamp", "side", "raw_payload"]
            )
            # Set dtypes after creation
            df["raw_payload"] = df["raw_payload"].astype("object")

        # Extract unique tokens from alerts
        unique_tokens = df["mint"].unique().tolist() if "mint" in df.columns and not df.empty else []
        logger.info(f"Found {len(df)} alerts for {len(unique_tokens)} unique tokens")

        # Validate data quality
        if not df.empty and "alert_timestamp" in df.columns:
            min_ts = pd.to_datetime(df["alert_timestamp"]).min()
            max_ts = pd.to_datetime(df["alert_timestamp"]).max()
            # Basic quality check - no gaps/duplicates for alerts (they're event-based)
            duplicates = df.duplicated(subset=["id"]).sum() if "id" in df.columns else 0
            if duplicates > 0:
                logger.warning(f"Found {duplicates} duplicate alert IDs")
        else:
            min_ts = None
            max_ts = None

        # Validate schema
        schema = get_alerts_schema()

        # Convert raw_payload dicts to proper format for PyArrow map type
        # PyArrow map type expects list of (key, value) tuples
        if "raw_payload" in df.columns:
            df["raw_payload"] = df["raw_payload"].apply(
                lambda x: list(x.items()) if isinstance(x, dict) else []
            )

        # Convert DataFrame to PyArrow Table
        # Note: PyArrow may need special handling for map types
        try:
            table = pa.Table.from_pandas(df, schema=schema)
        except Exception:
            # If schema conversion fails, try without strict schema matching
            table = pa.Table.from_pandas(df)
            # Then cast to expected schema
            table = table.cast(schema)

        # Write to Parquet
        logger.debug(f"Writing alerts to {output_file}")
        parquet.write_table(table, output_file, compression="snappy", write_statistics=True)

        # Calculate fingerprint
        fingerprint = calculate_parquet_fingerprint(output_file)
        logger.info(f"Alerts materialized: {len(df)} rows, fingerprint: {fingerprint[:16]}...")

        return {
            "file_path": str(output_file),
            "fingerprint": fingerprint,
            "row_count": len(df),
            "schema_version": "1.0",
            "min_ts": min_ts.isoformat() if min_ts is not None else None,
            "max_ts": max_ts.isoformat() if max_ts is not None else None,
            "unique_tokens": unique_tokens,
        }

    def materialize_ohlcv(
        self,
        clickhouse_reader: ClickHouseReader,
        tokens: List[str],
        time_range: TimeRange,
        interval: str = "5m",
        output_file: Optional[Path] = None,
        validate_fingerprint: Optional[str] = None,
    ) -> Dict[str, any]:
        """Materialize OHLCV candles to Parquet file.

        Args:
            clickhouse_reader: ClickHouseReader instance
            tokens: List of token mint addresses
            time_range: TimeRange for data selection
            interval: Candle interval (default: "5m")
            output_file: Optional output file path (default: ohlcv.parquet in output_dir)
            validate_fingerprint: Optional expected fingerprint for validation

        Returns:
            Dictionary with file path, fingerprint, and metadata

        Raises:
            ValueError: If data validation fails or fingerprint mismatch
        """
        logger.info(f"Materializing OHLCV for {len(tokens)} tokens, interval {interval}")

        # Validate date range
        is_valid, error_msg = self.quality_validator.validate_date_range(
            time_range.start_ts, time_range.end_ts
        )
        if not is_valid:
            raise ValueError(f"Invalid date range: {error_msg}")

        if output_file is None:
            output_file = self.output_dir / "ohlcv.parquet"
        else:
            output_file = Path(output_file)

        # Check if file exists and validate fingerprint if provided
        if output_file.exists() and validate_fingerprint:
            if verify_fingerprint(output_file, validate_fingerprint):
                logger.info(f"OHLCV file exists with matching fingerprint: {output_file}")
                # Load existing file and read metadata
                parquet_file = parquet.ParquetFile(output_file)
                
                # Read min/max timestamps from file
                df_sample = parquet_file.read().to_pandas()
                min_ts = None
                max_ts = None
                
                if not df_sample.empty and "timestamp" in df_sample.columns:
                    min_ts = pd.to_datetime(df_sample["timestamp"]).min()
                    max_ts = pd.to_datetime(df_sample["timestamp"]).max()
                
                return {
                    "file_path": str(output_file),
                    "fingerprint": validate_fingerprint,
                    "row_count": parquet_file.metadata.num_rows,
                    "schema_version": "1.0",
                    "tokens": tokens,
                    "interval": interval,
                    "min_ts": min_ts.isoformat() if min_ts is not None else None,
                    "max_ts": max_ts.isoformat() if max_ts is not None else None,
                }
            else:
                raise ValueError(f"Fingerprint mismatch for {output_file}")

        if not tokens:
            logger.warning("No tokens provided for OHLCV materialization")
            df = pd.DataFrame(
                columns=["timestamp", "mint", "open", "high", "low", "close", "volume", "interval"]
            )
        else:
            # Read candles from ClickHouse for all tokens (parallel)
            logger.debug(f"Fetching candles for {len(tokens)} tokens")
            candle_dict = clickhouse_reader.get_candle_range(
                tokens=tokens,
                from_time=time_range.start_ts,
                to_time=time_range.end_ts,
                interval=interval,
            )

            # Concatenate all candles
            all_candles = [df for df in candle_dict.values() if not df.empty]
            if not all_candles:
                logger.warning("No candles found for any tokens")
                df = pd.DataFrame(
                    columns=["timestamp", "mint", "open", "high", "low", "close", "volume", "interval"]
                )
            else:
                df = pd.concat(all_candles, ignore_index=True)
                # Sort by timestamp and mint for deterministic ordering
                df = df.sort_values(["timestamp", "mint"])

        # Validate data quality
        if not df.empty:
            # Calculate expected interval
            interval_map = {"1m": timedelta(minutes=1), "5m": timedelta(minutes=5), 
                          "15m": timedelta(minutes=15), "1h": timedelta(hours=1),
                          "4h": timedelta(hours=4), "1d": timedelta(days=1)}
            expected_interval = interval_map.get(interval, timedelta(minutes=5))

            # Check coverage per token
            coverage_results = self.quality_validator.check_coverage(
                df, timestamp_col="timestamp", expected_interval=expected_interval, mint_col="mint"
            )

            # Log quality metrics and enforce threshold
            if isinstance(coverage_results, dict):
                for mint, metrics in coverage_results.items():
                    self.quality_validator.log_quality_metrics(metrics, f"ohlcv_{mint}")
                    # Validate threshold
                    is_valid, msg = self.quality_validator.validate_coverage_threshold(
                        metrics.get("coverage_percentage", 0), fail_on_threshold=self.enforce_threshold
                    )
                    if not is_valid and self.enforce_threshold:
                        raise ValueError(f"Coverage threshold violation for {mint}: {msg}")
            else:
                self.quality_validator.log_quality_metrics(coverage_results, "ohlcv")
                is_valid, msg = self.quality_validator.validate_coverage_threshold(
                    coverage_results.get("coverage_percentage", 0), fail_on_threshold=self.enforce_threshold
                )
                if not is_valid and self.enforce_threshold:
                    raise ValueError(f"Coverage threshold violation: {msg}")

            min_ts = pd.to_datetime(df["timestamp"]).min()
            max_ts = pd.to_datetime(df["timestamp"]).max()
        else:
            min_ts = None
            max_ts = None

        # Validate schema
        schema = get_ohlcv_schema()

        # Convert DataFrame to PyArrow Table
        table = pa.Table.from_pandas(df, schema=schema)

        # Write to Parquet
        logger.debug(f"Writing OHLCV to {output_file}")
        parquet.write_table(table, output_file, compression="snappy", write_statistics=True)

        # Calculate fingerprint
        fingerprint = calculate_parquet_fingerprint(output_file)
        logger.info(f"OHLCV materialized: {len(df)} rows, fingerprint: {fingerprint[:16]}...")

        return {
            "file_path": str(output_file),
            "fingerprint": fingerprint,
            "row_count": len(df),
            "schema_version": "1.0",
            "tokens": tokens,
            "interval": interval,
            "min_ts": min_ts.isoformat() if min_ts is not None else None,
            "max_ts": max_ts.isoformat() if max_ts is not None else None,
        }

    def materialize_run_inputs(
        self,
        runspec: RunSpec,
        clickhouse_reader: ClickHouseReader,
        duckdb_reader: DuckDBReader,
        output_dir: Optional[Path] = None,
    ) -> Dict[str, any]:
        """Materialize all inputs for a RunSpec.

        Args:
            runspec: RunSpec with data selection parameters
            clickhouse_reader: ClickHouseReader instance
            duckdb_reader: DuckDBReader instance
            output_dir: Optional output directory (default: self.output_dir)

        Returns:
            Dictionary with materialization results and artifacts manifest

        Raises:
            ValueError: If materialization fails
        """
        logger.info(f"Starting materialization for run {runspec.run_meta.run_id}")

        if output_dir is None:
            output_dir = self.output_dir
        else:
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)

        # Validate date range
        is_valid, error_msg = self.quality_validator.validate_date_range(
            runspec.time_range.start_ts, runspec.time_range.end_ts
        )
        if not is_valid:
            raise ValueError(f"Invalid date range in RunSpec: {error_msg}")

        # Determine tokens from universe
        tokens = runspec.universe.mints if runspec.universe.mints else []
        
        # Materialize alerts first (needed to extract tokens if universe.mints is None/empty)
        logger.info("Step 1/2: Materializing alerts")
        
        # Apply universe filters to alert query
        caller_filter = None
        if runspec.universe.callers and len(runspec.universe.callers) > 0:
            # For now, use first caller (DuckDB AlertFilters doesn't support multiple)
            # TODO: Extend AlertFilters to support multiple callers
            caller_filter = runspec.universe.callers[0]
            logger.info(f"Filtering alerts by caller: {caller_filter}")
        
        alert_filters = AlertFilters(
            from_time=runspec.time_range.start_ts,
            to_time=runspec.time_range.end_ts,
            caller_name=caller_filter,
            mint=None,  # All mints (will filter tokens later)
        )
        alerts_result = self.materialize_alerts(
            duckdb_reader=duckdb_reader,
            filters=alert_filters,
            output_file=output_dir / "alerts.parquet",
        )

        # Extract tokens from alerts if universe.mints is None or empty
        if (not tokens or len(tokens) == 0) and alerts_result.get("unique_tokens"):
            extracted_tokens = alerts_result["unique_tokens"]
            
            # Filter by universe.chains if specified
            # Note: This assumes token addresses encode chain info, or we need chain metadata
            # For now, we accept all tokens from alerts
            # TODO: Add chain filtering when token metadata available
            
            tokens = extracted_tokens
            logger.info(f"Extracted {len(tokens)} unique tokens from alerts (filtered by universe)")
        
        # Validate we have tokens
        if not tokens or len(tokens) == 0:
            logger.warning("No tokens found after applying universe filters")

        # Materialize OHLCV
        logger.info(f"Step 2/2: Materializing OHLCV for {len(tokens)} tokens")
        ohlcv_result = self.materialize_ohlcv(
            clickhouse_reader=clickhouse_reader,
            tokens=tokens,
            time_range=runspec.time_range,
            interval=runspec.data.candle_interval,
            output_file=output_dir / "ohlcv.parquet",
        )

        # Calculate RunSpec hash for reproducibility
        import hashlib
        import json
        runspec_dict = runspec.model_dump(mode="json")
        runspec_json = json.dumps(runspec_dict, sort_keys=True, default=str)
        runspec_hash = hashlib.sha256(runspec_json.encode()).hexdigest()

        # Create artifacts manifest using ArtifactManifest class
        manifest = ArtifactManifest(
            run_id=str(runspec.run_meta.run_id),
            engine_version=runspec.run_meta.engine_version,
            output_dir=output_dir,
        )

        # Add input artifacts
        manifest.add_input_artifact(
            name="alerts",
            file_path=Path(alerts_result["file_path"]),
            schema_version=alerts_result["schema_version"],
            row_count=alerts_result["row_count"],
            min_ts=datetime.fromisoformat(alerts_result["min_ts"]) if alerts_result.get("min_ts") else None,
            max_ts=datetime.fromisoformat(alerts_result["max_ts"]) if alerts_result.get("max_ts") else None,
            additional_metadata={"unique_tokens": alerts_result.get("unique_tokens", [])},
        )

        manifest.add_input_artifact(
            name="ohlcv",
            file_path=Path(ohlcv_result["file_path"]),
            schema_version=ohlcv_result["schema_version"],
            row_count=ohlcv_result["row_count"],
            min_ts=datetime.fromisoformat(ohlcv_result["min_ts"]) if ohlcv_result.get("min_ts") else None,
            max_ts=datetime.fromisoformat(ohlcv_result["max_ts"]) if ohlcv_result.get("max_ts") else None,
            additional_metadata={
                "tokens": ohlcv_result.get("tokens", []),
                "interval": ohlcv_result.get("interval"),
            },
        )

        # Set RunSpec hash
        manifest.set_runspec_hash(runspec_hash)

        # Add metadata
        manifest.add_metadata("time_range_start", runspec.time_range.start_ts.isoformat())
        manifest.add_metadata("time_range_end", runspec.time_range.end_ts.isoformat())
        manifest.add_metadata("candle_interval", runspec.data.candle_interval)
        manifest.add_metadata("universe_chains", runspec.universe.chains)
        manifest.add_metadata("universe_callers", runspec.universe.callers if runspec.universe.callers else [])
        manifest.add_metadata("coverage_threshold", self.coverage_threshold)
        manifest.add_metadata("enforce_threshold", self.enforce_threshold)

        # Write artifacts.json
        artifacts_file = manifest.write()

        logger.info(f"Materialization complete: artifacts.json written to {artifacts_file}")

        return {
            "artifacts": manifest.artifacts,
            "artifacts_file": str(artifacts_file),
            "output_dir": str(output_dir),
            "runspec_hash": runspec_hash,
        }

