"""Extended tests for contract validation module."""

import tempfile
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from contracts.schemas import DataConfig, RunMeta, RunSpec, TimeRange, Universe
from contracts.validation import (
    ContractValidationError,
    validate_fingerprint_match,
    validate_input_contracts,
    validate_parquet_schema,
    validate_runspec_completeness,
)
from datetime import datetime, timezone
from materializer.fingerprints import calculate_parquet_fingerprint


class TestValidateParquetSchema:
    """Tests for validate_parquet_schema function."""

    def test_validate_alerts_schema(self):
        """Test validating alerts schema."""
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "alerts.parquet"

            # Create valid alerts parquet file
            schema = pa.schema([
                ("id", pa.string()),
                ("caller_name", pa.string()),
                ("mint", pa.string()),
                ("alert_timestamp", pa.timestamp("ns", tz="UTC")),
                ("side", pa.string()),
            ])
            table = pa.table({
                "id": ["1"],
                "caller_name": ["test"],
                "mint": ["token1"],
                "alert_timestamp": [pd.Timestamp.now(tz=timezone.utc)],
                "side": ["buy"],
            }, schema=schema)
            pq.write_table(table, file_path)

            result = validate_parquet_schema(file_path, "alerts")
            assert result is True

    def test_validate_ohlcv_schema(self):
        """Test validating ohlcv schema."""
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "ohlcv.parquet"

            # Create valid ohlcv parquet file
            schema = pa.schema([
                ("timestamp", pa.timestamp("ns", tz="UTC")),
                ("open", pa.float64()),
                ("high", pa.float64()),
                ("low", pa.float64()),
                ("close", pa.float64()),
                ("volume", pa.float64()),
                ("interval", pa.string()),
                ("mint", pa.string()),
            ])
            table = pa.table({
                "timestamp": [pd.Timestamp.now(tz=timezone.utc)],
                "open": [100.0],
                "high": [101.0],
                "low": [99.0],
                "close": [100.5],
                "volume": [1000.0],
                "interval": ["5m"],
                "mint": ["token1"],
            }, schema=schema)
            pq.write_table(table, file_path)

            result = validate_parquet_schema(file_path, "ohlcv")
            assert result is True

    def test_validate_schema_file_not_found(self):
        """Test validation raises error when file not found."""
        with pytest.raises(FileNotFoundError):
            validate_parquet_schema(Path("nonexistent.parquet"), "alerts")

    def test_validate_schema_unknown_schema_name(self):
        """Test validation raises error for unknown schema name."""
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "test.parquet"
            table = pa.table({"col1": [1]})
            pq.write_table(table, file_path)

            with pytest.raises(ValueError, match="Unknown schema name"):
                validate_parquet_schema(file_path, "unknown")


class TestValidateFingerprintMatch:
    """Tests for validate_fingerprint_match function."""

    def test_validate_fingerprint_match_success(self):
        """Test successful fingerprint validation."""
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "test.parquet"
            table = pa.table({"col1": [1, 2, 3]})
            pq.write_table(table, file_path)

            fingerprint = calculate_parquet_fingerprint(file_path)

            result = validate_fingerprint_match(file_path, fingerprint)
            assert result is True

    def test_validate_fingerprint_match_mismatch(self):
        """Test fingerprint validation raises error on mismatch."""
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "test.parquet"
            table = pa.table({"col1": [1, 2, 3]})
            pq.write_table(table, file_path)

            wrong_fingerprint = "wrong_fingerprint" * 8

            with pytest.raises(ContractValidationError, match="Fingerprint mismatch"):
                validate_fingerprint_match(file_path, wrong_fingerprint)

    def test_validate_fingerprint_match_no_raise(self):
        """Test fingerprint validation returns False without raising."""
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "test.parquet"
            table = pa.table({"col1": [1, 2, 3]})
            pq.write_table(table, file_path)

            wrong_fingerprint = "wrong_fingerprint" * 8

            result = validate_fingerprint_match(file_path, wrong_fingerprint, raise_on_mismatch=False)
            assert result is False

    def test_validate_fingerprint_match_file_not_found(self):
        """Test validation raises error when file not found."""
        with pytest.raises(FileNotFoundError):
            validate_fingerprint_match(Path("nonexistent.parquet"), "fingerprint")


class TestValidateRunSpecCompleteness:
    """Tests for validate_runspec_completeness function."""

    def test_validate_runspec_completeness_success(self):
        """Test successful RunSpec validation."""
        runspec = RunSpec(
            run_meta=RunMeta(engine_version="0.1.0", seed=42),
            universe=Universe(),
            time_range=TimeRange(
                start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
                end_ts=datetime(2024, 1, 31, tzinfo=timezone.utc),
            ),
            data=DataConfig(),
        )

        result = validate_runspec_completeness(runspec)
        assert result is True

    def test_validate_runspec_completeness_missing_seed(self):
        """Test validation raises error when seed is missing."""
        runspec = RunSpec(
            run_meta=RunMeta(engine_version="0.1.0", seed=None),
            universe=Universe(),
            time_range=TimeRange(
                start_ts=datetime(2024, 1, 1, tzinfo=timezone.utc),
                end_ts=datetime(2024, 1, 31, tzinfo=timezone.utc),
            ),
            data=DataConfig(),
        )

        with pytest.raises(ContractValidationError, match="missing seed"):
            validate_runspec_completeness(runspec)

    def test_validate_runspec_completeness_invalid_type(self):
        """Test validation raises error for invalid type."""
        with pytest.raises(ContractValidationError, match="Invalid RunSpec type"):
            validate_runspec_completeness("not_a_runspec")


class TestValidateInputContracts:
    """Tests for validate_input_contracts function."""

    def test_validate_input_contracts_success(self):
        """Test successful input contract validation."""
        with tempfile.TemporaryDirectory() as tmpdir:
            alerts_path = Path(tmpdir) / "alerts.parquet"
            ohlcv_path = Path(tmpdir) / "ohlcv.parquet"

            # Create valid parquet files
            alerts_schema = pa.schema([
                ("id", pa.string()),
                ("caller_name", pa.string()),
                ("mint", pa.string()),
                ("alert_timestamp", pa.timestamp("ns", tz="UTC")),
                ("side", pa.string()),
            ])
            alerts_table = pa.table({
                "id": ["1"],
                "caller_name": ["test"],
                "mint": ["token1"],
                "alert_timestamp": [pd.Timestamp.now(tz=timezone.utc)],
                "side": ["buy"],
            }, schema=alerts_schema)
            pq.write_table(alerts_table, alerts_path)

            ohlcv_schema = pa.schema([
                ("timestamp", pa.timestamp("ns", tz="UTC")),
                ("open", pa.float64()),
                ("high", pa.float64()),
                ("low", pa.float64()),
                ("close", pa.float64()),
                ("volume", pa.float64()),
                ("interval", pa.string()),
                ("mint", pa.string()),
            ])
            ohlcv_table = pa.table({
                "timestamp": [pd.Timestamp.now(tz=timezone.utc)],
                "open": [100.0],
                "high": [101.0],
                "low": [99.0],
                "close": [100.5],
                "volume": [1000.0],
                "interval": ["5m"],
                "mint": ["token1"],
            }, schema=ohlcv_schema)
            pq.write_table(ohlcv_table, ohlcv_path)

            result = validate_input_contracts(alerts_path, ohlcv_path)
            assert result is True

    def test_validate_input_contracts_with_fingerprints(self):
        """Test input contract validation with fingerprints."""
        with tempfile.TemporaryDirectory() as tmpdir:
            alerts_path = Path(tmpdir) / "alerts.parquet"
            ohlcv_path = Path(tmpdir) / "ohlcv.parquet"

            # Create valid parquet files
            alerts_table = pa.table({"id": ["1"], "caller_name": ["test"]})
            pq.write_table(alerts_table, alerts_path)

            ohlcv_table = pa.table({"timestamp": [pd.Timestamp.now()], "close": [100.0]})
            pq.write_table(ohlcv_table, ohlcv_path)

            alerts_fp = calculate_parquet_fingerprint(alerts_path)
            ohlcv_fp = calculate_parquet_fingerprint(ohlcv_path)

            result = validate_input_contracts(
                alerts_path, ohlcv_path, alerts_fp, ohlcv_fp
            )
            assert result is True

