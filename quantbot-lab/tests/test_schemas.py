"""Tests for core domain types and schemas."""

import pytest
from datetime import datetime, timezone
from uuid import UUID

from contracts.schemas import (
    Alert,
    ArtifactPlan,
    Candle,
    Constraints,
    CoverageReport,
    DataConfig,
    ExecutionPolicyConfig,
    FillEvent,
    FillModelConfig,
    PluginConfig,
    PositionUpdateEvent,
    RunMeta,
    RunSpec,
    SignalFireEvent,
    StopChangeEvent,
    TimeRange,
    Universe,
)


class TestAlert:
    """Tests for Alert model."""

    def test_alert_creation(self):
        """Test creating a valid alert."""
        alert = Alert(
            id="test-1",
            caller_name="test_caller",
            mint="So11111111111111111111111111111111111111112",
            alert_timestamp=datetime.now(timezone.utc),
            side="buy",
        )
        assert alert.id == "test-1"
        assert alert.side == "buy"

    def test_alert_side_validation(self):
        """Test alert side validation."""
        with pytest.raises(ValueError, match="side must be 'buy' or 'sell'"):
            Alert(
                id="test-1",
                caller_name="test_caller",
            mint="So11111111111111111111111111111111111111112",
            alert_timestamp=datetime.now(timezone.utc),
            side="invalid",
            )


class TestCandle:
    """Tests for Candle model."""

    def test_candle_creation(self):
        """Test creating a valid candle."""
        candle = Candle(
            timestamp=datetime.now(timezone.utc),
            open=100.0,
            high=105.0,
            low=95.0,
            close=102.0,
            volume=1000.0,
            interval="5m",
            mint="So11111111111111111111111111111111111111112",
        )
        assert candle.open == 100.0
        assert candle.high == 105.0

    def test_candle_price_validation(self):
        """Test candle price range validation."""
        with pytest.raises(ValueError):
            Candle(
                timestamp=datetime.now(timezone.utc),
                open=100.0,
                high=95.0,  # high < low
                low=105.0,
                close=102.0,
                volume=1000.0,
                interval="5m",
                mint="So11111111111111111111111111111111111111112",
            )


class TestRunSpec:
    """Tests for RunSpec model."""

    def test_runspec_creation(self):
        """Test creating a valid RunSpec."""
        runspec = RunSpec(
            run_meta=RunMeta(engine_version="0.1.0"),
            universe=Universe(),
            time_range=TimeRange(
                start_ts=datetime(2024, 1, 1),
                end_ts=datetime(2024, 1, 31),
            ),
            data=DataConfig(),
        )
        assert isinstance(runspec.run_meta.run_id, UUID)
        assert runspec.data.candle_interval == "5m"

    def test_time_range_validation(self):
        """Test time range validation."""
        with pytest.raises(ValueError, match="end_ts must be > start_ts"):
            TimeRange(
                start_ts=datetime(2024, 1, 31),
                end_ts=datetime(2024, 1, 1),  # end < start
            )

    def test_runspec_with_pipelines(self):
        """Test RunSpec with pipeline configurations."""
        runspec = RunSpec(
            run_meta=RunMeta(engine_version="0.1.0", seed=12345),
            universe=Universe(),
            time_range=TimeRange(
                start_ts=datetime(2024, 1, 1),
                end_ts=datetime(2024, 1, 31),
            ),
            data=DataConfig(),
            feature_pipeline=[
                PluginConfig(plugin="SMA", params={"window": 20}),
                PluginConfig(plugin="RSI", params={"window": 14}),
            ],
            signal_pipeline=[
                PluginConfig(plugin="CrossAboveVWAP", params={}),
            ],
            execution_policy=[
                ExecutionPolicyConfig(plugin="TrailingStop", params={"trail_pct": 0.05}, priority=1),
            ],
            fill_model=FillModelConfig(plugin="ClosePriceFill", params={}),
            constraints=Constraints(max_concurrent_trades=5),
            artifact_plan=ArtifactPlan(write_features=True),
        )
        assert len(runspec.feature_pipeline) == 2
        assert len(runspec.signal_pipeline) == 1
        assert runspec.run_meta.seed == 12345


class TestEvents:
    """Tests for event models."""

    def test_fill_event(self):
        """Test creating a fill event."""
        event = FillEvent(
            timestamp=datetime.now(timezone.utc),
            fill_price=100.0,
            fill_quantity=1.0,
            side="buy",
            mint="So11111111111111111111111111111111111111112",
        )
        assert event.event_type == "fill"
        assert event.fill_price == 100.0

    def test_stop_change_event(self):
        """Test creating a stop change event."""
        event = StopChangeEvent(
            timestamp=datetime.now(timezone.utc),
            stop_type="stop_loss",
            stop_price=95.0,
            mint="So11111111111111111111111111111111111111112",
        )
        assert event.event_type == "stop_change"

    def test_position_update_event(self):
        """Test creating a position update event."""
        event = PositionUpdateEvent(
            timestamp=datetime.now(timezone.utc),
            position_state="long",
            position_size=1.0,
            entry_price=100.0,
            mint="So11111111111111111111111111111111111111112",
        )
        assert event.event_type == "position_update"

    def test_signal_fire_event(self):
        """Test creating a signal fire event."""
        event = SignalFireEvent(
            timestamp=datetime.now(timezone.utc),
            signal_type="ENTER",
            mint="So11111111111111111111111111111111111111112",
        )
        assert event.event_type == "signal_fire"


class TestCoverageReport:
    """Tests for CoverageReport model."""

    def test_coverage_report_creation(self):
        """Test creating a coverage report."""
        report = CoverageReport(
            tokens=["token1", "token2"],
            start_ts=datetime(2024, 1, 1),
            end_ts=datetime(2024, 1, 31),
            coverage_percentage=95.5,
        )
        assert report.coverage_percentage == 95.5

    def test_coverage_validation(self):
        """Test coverage percentage validation."""
        with pytest.raises(ValueError, match="coverage_percentage must be between 0 and 100"):
            CoverageReport(
                tokens=["token1"],
                start_ts=datetime(2024, 1, 1),
                end_ts=datetime(2024, 1, 31),
                coverage_percentage=150.0,  # Invalid
            )

