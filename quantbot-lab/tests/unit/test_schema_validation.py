"""Tests for stable schemas contract.

Contract: Inputs validated at boundaries; schema versions explicit
and backward compatible where required.
"""

import pytest
from datetime import datetime

from contracts.schemas import (
    Alert,
    Candle,
    CoverageReport,
    RunSpec,
    TimeRange,
    Universe,
)


class TestSchemaValidation:
    """Tests for schema validation at boundaries."""

    def test_alert_validation_at_boundary(self):
        """Test that alerts are validated at input boundary."""
        # Valid alert
        valid_alert = Alert(
            id="test-1",
            caller_name="test_caller",
            mint="So11111111111111111111111111111111111111112",
            alert_timestamp=datetime.utcnow(),
            side="buy",
        )
        assert valid_alert.side == "buy"

        # Invalid side should fail validation
        with pytest.raises(ValueError, match="side must be 'buy' or 'sell'"):
            Alert(
                id="test-1",
                caller_name="test_caller",
                mint="So11111111111111111111111111111111111111112",
                alert_timestamp=datetime.utcnow(),
                side="invalid",
            )

    def test_candle_validation_at_boundary(self):
        """Test that candles are validated at input boundary."""
        # Valid candle
        valid_candle = Candle(
            timestamp=datetime.utcnow(),
            open=100.0,
            high=105.0,
            low=95.0,
            close=102.0,
            volume=1000.0,
            interval="5m",
            mint="So11111111111111111111111111111111111111112",
        )
        assert valid_candle.high >= valid_candle.low

        # Invalid price range should fail validation
        with pytest.raises(ValueError):
            Candle(
                timestamp=datetime.utcnow(),
                open=100.0,
                high=95.0,  # high < low
                low=105.0,
                close=102.0,
                volume=1000.0,
                interval="5m",
                mint="So11111111111111111111111111111111111111112",
            )

    def test_time_range_validation(self):
        """Test that time ranges are validated."""
        # Valid time range
        valid_range = TimeRange(
            start_ts=datetime(2024, 1, 1),
            end_ts=datetime(2024, 1, 31),
        )
        assert valid_range.end_ts > valid_range.start_ts

        # Invalid time range should fail
        with pytest.raises(ValueError, match="end_ts must be > start_ts"):
            TimeRange(
                start_ts=datetime(2024, 1, 31),
                end_ts=datetime(2024, 1, 1),  # end < start
            )

    def test_coverage_report_validation(self):
        """Test that coverage reports are validated."""
        # Valid coverage report
        valid_report = CoverageReport(
            tokens=["token1", "token2"],
            start_ts=datetime(2024, 1, 1),
            end_ts=datetime(2024, 1, 31),
            coverage_percentage=95.5,
        )
        assert 0 <= valid_report.coverage_percentage <= 100

        # Invalid coverage should fail
        with pytest.raises(ValueError, match="coverage_percentage must be between 0 and 100"):
            CoverageReport(
                tokens=["token1"],
                start_ts=datetime(2024, 1, 1),
                end_ts=datetime(2024, 1, 31),
                coverage_percentage=150.0,  # Invalid
            )

    def test_runspec_validation(self):
        """Test that RunSpec is validated."""
        from contracts.schemas import DataConfig, RunMeta

        # Valid RunSpec
        valid_runspec = RunSpec(
            run_meta=RunMeta(engine_version="0.1.0"),
            universe=Universe(),
            time_range=TimeRange(
                start_ts=datetime(2024, 1, 1),
                end_ts=datetime(2024, 1, 31),
            ),
            data=DataConfig(),
        )
        assert valid_runspec.run_meta.engine_version == "0.1.0"

        # Invalid RunSpec (invalid time range) should fail
        with pytest.raises(ValueError):
            RunSpec(
                run_meta=RunMeta(engine_version="0.1.0"),
                universe=Universe(),
                time_range=TimeRange(
                    start_ts=datetime(2024, 1, 31),
                    end_ts=datetime(2024, 1, 1),  # Invalid
                ),
                data=DataConfig(),
            )

    def test_schema_version_explicit(self):
        """Test that schema versions are explicit."""
        from contracts.schemas import RunMeta, DataConfig

        runspec = RunSpec(
            run_meta=RunMeta(engine_version="0.1.0"),  # Explicit version
            universe=Universe(),
            time_range=TimeRange(
                start_ts=datetime(2024, 1, 1),
                end_ts=datetime(2024, 1, 31),
            ),
            data=DataConfig(),
        )

        # Engine version should be explicit and not empty
        assert runspec.run_meta.engine_version is not None
        assert isinstance(runspec.run_meta.engine_version, str)
        assert len(runspec.run_meta.engine_version) > 0

    def test_missing_required_fields_fails(self):
        """Test that missing required fields fail validation."""
        # Missing required field should fail
        with pytest.raises(Exception):  # Pydantic validation error
            Alert(
                # Missing id
                caller_name="test_caller",
                mint="So11111111111111111111111111111111111111112",
                alert_timestamp=datetime.utcnow(),
                side="buy",
            )

    def test_type_validation(self):
        """Test that types are validated."""
        # Invalid type should fail
        with pytest.raises(Exception):  # Pydantic type validation
            Alert(
                id="test-1",
                caller_name="test_caller",
                mint="So11111111111111111111111111111111111111112",
                alert_timestamp="invalid",  # Should be datetime
                side="buy",
            )

