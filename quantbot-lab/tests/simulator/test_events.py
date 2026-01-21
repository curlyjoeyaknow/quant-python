"""Tests for event ledger."""

import tempfile
from pathlib import Path

import pandas as pd
import pytest

from simulator.events import EventLedger, EventType


class TestEventLedger:
    """Tests for EventLedger class."""

    def test_ledger_creation(self):
        """Test ledger creation."""
        ledger = EventLedger()
        assert ledger.get_event_count() == 0
        assert len(ledger.events) == 0

    def test_record_fill(self):
        """Test recording fill event."""
        ledger = EventLedger()
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        ledger.record_fill(
            timestamp=timestamp, side="BUY", quantity=100.0, price=50.0
        )

        assert ledger.get_event_count() == 1
        assert ledger.events[0]["event_type"] == EventType.FILL.value
        assert ledger.events[0]["side"] == "BUY"
        assert ledger.events[0]["quantity"] == 100.0

    def test_record_stop_change(self):
        """Test recording stop change event."""
        ledger = EventLedger()
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        ledger.record_stop_change(
            timestamp=timestamp, stop_price=45.0, reason="trailing_stop"
        )

        assert ledger.get_event_count() == 1
        assert ledger.events[0]["event_type"] == EventType.STOP_CHANGE.value
        assert ledger.events[0]["price"] == 45.0

    def test_record_position_enter(self):
        """Test recording position entry."""
        ledger = EventLedger()
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        ledger.record_position_enter(
            timestamp=timestamp, side="LONG", size=100.0, entry_price=50.0
        )

        assert ledger.get_event_count() == 1
        assert ledger.events[0]["event_type"] == EventType.POSITION_ENTER.value

    def test_record_position_exit(self):
        """Test recording position exit."""
        ledger = EventLedger()
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        ledger.record_position_exit(
            timestamp=timestamp, exit_price=55.0, pnl=500.0, reason="take_profit"
        )

        assert ledger.get_event_count() == 1
        assert ledger.events[0]["event_type"] == EventType.POSITION_EXIT.value
        assert ledger.events[0]["pnl"] == 500.0

    def test_record_signal(self):
        """Test recording signal event."""
        ledger = EventLedger()
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        ledger.record_signal(
            timestamp=timestamp, signal_type="ENTER", signal_params={"price": 50.0}
        )

        assert ledger.get_event_count() == 1
        assert ledger.events[0]["event_type"] == EventType.SIGNAL_FIRED.value

    def test_to_dataframe(self):
        """Test converting events to DataFrame."""
        ledger = EventLedger()
        timestamp1 = pd.Timestamp("2024-01-01 10:00:00")
        timestamp2 = pd.Timestamp("2024-01-01 11:00:00")

        ledger.record_fill(timestamp=timestamp1, side="BUY", quantity=100.0, price=50.0)
        ledger.record_fill(timestamp=timestamp2, side="SELL", quantity=100.0, price=55.0)

        df = ledger.to_dataframe()

        assert len(df) == 2
        assert "event_id" in df.columns
        assert "event_type" in df.columns
        assert "timestamp" in df.columns
        assert df["timestamp"].dtype == "datetime64[ns]"

    def test_to_dataframe_empty(self):
        """Test converting empty ledger to DataFrame."""
        ledger = EventLedger()
        df = ledger.to_dataframe()

        assert len(df) == 0
        assert "event_id" in df.columns

    def test_save_and_load(self):
        """Test saving and loading ledger."""
        ledger = EventLedger()
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        ledger.record_fill(timestamp=timestamp, side="BUY", quantity=100.0, price=50.0)
        ledger.record_position_enter(
            timestamp=timestamp, side="LONG", size=100.0, entry_price=50.0
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "events.parquet"

            # Save
            fingerprint = ledger.save(output_path)
            assert len(fingerprint) == 64  # SHA256 hex length
            assert output_path.exists()

            # Load
            loaded_ledger = EventLedger.load(output_path)
            assert loaded_ledger.get_event_count() == 2
            assert loaded_ledger.events[0]["event_type"] == EventType.FILL.value

    def test_get_events_by_type(self):
        """Test getting events by type."""
        ledger = EventLedger()
        timestamp = pd.Timestamp("2024-01-01 10:00:00")

        ledger.record_fill(timestamp=timestamp, side="BUY", quantity=100.0, price=50.0)
        ledger.record_stop_change(timestamp=timestamp, stop_price=45.0, reason="manual")
        ledger.record_fill(timestamp=timestamp, side="SELL", quantity=100.0, price=55.0)

        fill_events = ledger.get_events_by_type(EventType.FILL)
        stop_events = ledger.get_events_by_type(EventType.STOP_CHANGE)

        assert len(fill_events) == 2
        assert len(stop_events) == 1

    def test_event_ordering(self):
        """Test events are ordered chronologically."""
        ledger = EventLedger()
        timestamp1 = pd.Timestamp("2024-01-01 10:00:00")
        timestamp2 = pd.Timestamp("2024-01-01 09:00:00")  # Earlier
        timestamp3 = pd.Timestamp("2024-01-01 11:00:00")

        ledger.record_fill(timestamp=timestamp1, side="BUY", quantity=100.0, price=50.0)
        ledger.record_fill(timestamp=timestamp2, side="BUY", quantity=50.0, price=45.0)
        ledger.record_fill(timestamp=timestamp3, side="SELL", quantity=150.0, price=55.0)

        df = ledger.to_dataframe()

        # Should be sorted by timestamp
        assert df.iloc[0]["timestamp"] == timestamp2
        assert df.iloc[1]["timestamp"] == timestamp1
        assert df.iloc[2]["timestamp"] == timestamp3

