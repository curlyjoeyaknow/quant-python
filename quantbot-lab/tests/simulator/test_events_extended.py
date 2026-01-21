"""Extended tests for simulator events module."""

import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from simulator.events import EventLedger, EventType


class TestEventLedger:
    """Extended tests for EventLedger."""

    def test_init(self):
        """Test EventLedger initialization."""
        ledger = EventLedger()
        assert len(ledger.events) == 0
        assert ledger._event_count == 0
        assert ledger.SCHEMA_VERSION == "1.0.0"

    def test_record_fill(self):
        """Test recording fill event."""
        ledger = EventLedger()
        timestamp = pd.Timestamp(datetime.now(timezone.utc))

        ledger.record_fill(timestamp, "buy", 1.0, 100.0)

        assert len(ledger.events) == 1
        assert ledger.events[0]["event_type"] == EventType.FILL.value
        assert ledger.events[0]["side"] == "buy"
        assert ledger.events[0]["quantity"] == 1.0
        assert ledger.events[0]["price"] == 100.0

    def test_record_stop_change(self):
        """Test recording stop change event."""
        ledger = EventLedger()
        timestamp = pd.Timestamp(datetime.now(timezone.utc))

        ledger.record_stop_change(timestamp, 95.0, "trailing_stop_update", params={"old_stop": 90.0})

        assert len(ledger.events) == 1
        assert ledger.events[0]["event_type"] == EventType.STOP_CHANGE.value
        assert ledger.events[0]["price"] == 95.0

    def test_record_position_enter(self):
        """Test recording position enter event."""
        ledger = EventLedger()
        timestamp = pd.Timestamp(datetime.now(timezone.utc))

        ledger.record_position_enter(timestamp, "LONG", 1.0, 100.0)

        assert len(ledger.events) == 1
        assert ledger.events[0]["event_type"] == EventType.POSITION_ENTER.value
        assert ledger.events[0]["side"] == "LONG"
        assert ledger.events[0]["quantity"] == 1.0
        assert ledger.events[0]["price"] == 100.0

    def test_record_position_exit(self):
        """Test recording position exit event."""
        ledger = EventLedger()
        timestamp = pd.Timestamp(datetime.now(timezone.utc))

        ledger.record_position_exit(timestamp, 110.0, 10.0, "take_profit")

        assert len(ledger.events) == 1
        assert ledger.events[0]["event_type"] == EventType.POSITION_EXIT.value
        assert ledger.events[0]["price"] == 110.0
        assert ledger.events[0]["pnl"] == 10.0

    def test_record_signal_fired(self):
        """Test recording signal fired event."""
        ledger = EventLedger()
        timestamp = pd.Timestamp(datetime.now(timezone.utc))

        ledger.record_signal(timestamp, "ENTER", {"mint": "token1", "param": "value"})

        assert len(ledger.events) == 1
        assert ledger.events[0]["event_type"] == EventType.SIGNAL_FIRED.value
        assert ledger.events[0]["signal_type"] == "ENTER"
        assert ledger.events[0]["mint"] == "token1"

    def test_write_to_parquet(self):
        """Test writing events to Parquet file."""
        ledger = EventLedger()
        timestamp = pd.Timestamp(datetime.now(timezone.utc))

        ledger.record_fill(timestamp, "buy", 1.0, 100.0)
        ledger.record_position_enter(timestamp, "long", 1.0, 100.0)

        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "events.parquet"

            metadata = ledger.write_to_parquet(output_file)

            assert output_file.exists()
            assert "fingerprint" in metadata
            assert metadata["row_count"] == 2
            assert "schema_version" in metadata

    def test_write_to_parquet_empty(self):
        """Test writing empty events to Parquet."""
        ledger = EventLedger()

        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "events.parquet"

            metadata = ledger.write_to_parquet(output_file)

            assert output_file.exists()
            assert metadata["row_count"] == 0

    def test_get_events_count(self):
        """Test getting event count."""
        ledger = EventLedger()
        timestamp = pd.Timestamp(datetime.now(timezone.utc))

        ledger.record_fill(timestamp, "buy", 1.0, 100.0)
        ledger.record_fill(timestamp, "sell", 1.0, 110.0)

        assert ledger.get_events_count() == 2

    def test_clear_events(self):
        """Test clearing events."""
        ledger = EventLedger()
        timestamp = pd.Timestamp(datetime.now(timezone.utc))

        ledger.record_fill(timestamp, "buy", 1.0, 100.0)
        assert len(ledger.events) == 1

        ledger.clear()
        assert len(ledger.events) == 0
        assert ledger._event_count == 0

    def test_record_partial_exit(self):
        """Test recording partial exit event."""
        ledger = EventLedger()
        timestamp = pd.Timestamp(datetime.now(timezone.utc))

        ledger.record_partial_exit(timestamp, 0.5, 110.0, "take_profit", params={"remaining": 0.5})

        assert len(ledger.events) == 1
        assert ledger.events[0]["event_type"] == EventType.PARTIAL_EXIT.value
        assert ledger.events[0]["quantity"] == 0.5
        assert ledger.events[0]["price"] == 110.0

    def test_record_stop_hit(self):
        """Test recording stop hit event."""
        ledger = EventLedger()
        timestamp = pd.Timestamp(datetime.now(timezone.utc))

        ledger.record_stop_hit(timestamp, "stop_loss", 95.0, params={"old_stop": 90.0})

        assert len(ledger.events) == 1
        assert ledger.events[0]["event_type"] == EventType.STOP_HIT.value
        assert ledger.events[0]["price"] == 95.0

    def test_record_position_update(self):
        """Test recording position update event."""
        ledger = EventLedger()
        timestamp = pd.Timestamp(datetime.now(timezone.utc))

        ledger.record_position_update(timestamp, {"unrealized_pnl": 10.0})

        assert len(ledger.events) == 1
        assert ledger.events[0]["event_type"] == EventType.POSITION_UPDATE.value

    def test_record_reentry_armed(self):
        """Test recording reentry armed event."""
        ledger = EventLedger()
        timestamp = pd.Timestamp(datetime.now(timezone.utc))

        ledger.record_reentry_armed(timestamp, "token1")

        assert len(ledger.events) == 1
        assert ledger.events[0]["event_type"] == EventType.REENTRY_ARMED.value
        assert ledger.events[0]["mint"] == "token1"

    def test_record_reentry_execute(self):
        """Test recording reentry execute event."""
        ledger = EventLedger()
        timestamp = pd.Timestamp(datetime.now(timezone.utc))

        ledger.record_reentry_execute(timestamp, "buy", 1.0, 100.0)

        assert len(ledger.events) == 1
        assert ledger.events[0]["event_type"] == EventType.REENTRY_EXECUTE.value
        assert ledger.events[0]["side"] == "buy"
        assert ledger.events[0]["quantity"] == 1.0
        assert ledger.events[0]["price"] == 100.0

