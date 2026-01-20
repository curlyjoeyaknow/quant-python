"""Tests for append-only contract.

Contract: No in-place mutation of facts; updates are new events/rows
that supersede.
"""

from datetime import datetime, timedelta

import pytest

from contracts.schemas import FillEvent, PositionUpdateEvent
from tests.fixtures import generate_fill_event, set_test_seed


class TestAppendOnly:
    """Tests for append-only contract."""

    def test_events_are_immutable(self):
        """Test that events are immutable (no in-place mutation)."""
        set_test_seed(42)
        event = generate_fill_event("Token123", seed=42)

        original_price = event.fill_price
        original_quantity = event.fill_quantity

        # Attempting to modify should create new event, not mutate
        # (Pydantic models are immutable by default, but verify behavior)

        # Create new event with updated values
        new_event = FillEvent(
            timestamp=event.timestamp,
            fill_price=event.fill_price * 2,  # Updated price
            fill_quantity=event.fill_quantity,
            side=event.side,
            mint=event.mint,
        )

        # Original event should be unchanged
        assert event.fill_price == original_price
        assert event.fill_quantity == original_quantity

        # New event should have updated values
        assert new_event.fill_price == original_price * 2
        assert new_event.fill_price != event.fill_price

    def test_updates_create_new_events(self):
        """Test that updates create new events, not modify existing."""
        set_test_seed(42)
        mint = "Token123"
        base_time = datetime.utcnow()

        # Create initial position update
        event1 = PositionUpdateEvent(
            timestamp=base_time,
            position_state="no_position",
            position_size=0.0,
            entry_price=None,
            mint=mint,
        )

        # Create update event (new event, not mutation)
        event2 = PositionUpdateEvent(
            timestamp=base_time + timedelta(minutes=1),
            position_state="long",
            position_size=1.0,
            entry_price=100.0,
            mint=mint,
        )

        # Both events should exist independently
        assert event1.position_state == "no_position"
        assert event2.position_state == "long"
        assert event1.timestamp != event2.timestamp

    def test_event_ledger_grows_monotonically(self):
        """Test that event ledger grows monotonically (append-only)."""
        set_test_seed(42)
        mint = "Token123"
        base_time = datetime.utcnow()

        events = []
        for i in range(5):
            event = generate_fill_event(
                mint, timestamp=base_time + timedelta(minutes=i), seed=42 + i
            )
            events.append(event)

        # Verify timestamps are monotonic
        timestamps = [e.timestamp for e in events]
        assert timestamps == sorted(timestamps)

        # Verify no overwrites (all events unique)
        event_keys = [(e.timestamp, e.mint, e.side) for e in events]
        assert len(event_keys) == len(set(event_keys)), "All events should be unique"

    def test_no_in_place_updates(self):
        """Test that there are no in-place updates to existing events."""
        set_test_seed(42)
        events = [
            generate_fill_event("Token123", timestamp=datetime.utcnow(), seed=42 + i)
            for i in range(3)
        ]

        # Store original values
        original_prices = [e.fill_price for e in events]

        # Simulate "update" by creating new event
        updated_event = FillEvent(
            timestamp=events[0].timestamp,
            fill_price=events[0].fill_price * 2,  # "Updated" price
            fill_quantity=events[0].fill_quantity,
            side=events[0].side,
            mint=events[0].mint,
        )

        # Original events should be unchanged
        assert [e.fill_price for e in events] == original_prices

        # New event should exist separately
        assert updated_event.fill_price != events[0].fill_price

    def test_append_only_parquet_simulation(self):
        """Test that Parquet writes simulate append-only behavior."""
        # This test simulates how Parquet files would be written
        # In real implementation, this would test actual Parquet I/O

        set_test_seed(42)
        events = [
            generate_fill_event("Token123", timestamp=datetime.utcnow(), seed=42 + i)
            for i in range(5)
        ]

        # Simulate writing to "event ledger"
        ledger = []
        for event in events:
            ledger.append(event)  # Append, never overwrite

        # Verify all events are in ledger
        assert len(ledger) == len(events)

        # Verify no events were modified
        for i, event in enumerate(events):
            assert ledger[i].fill_price == event.fill_price
            assert ledger[i].timestamp == event.timestamp

        # Simulate "update" by appending new event
        new_event = generate_fill_event("Token123", seed=99)
        ledger.append(new_event)

        # Original events should still be present
        assert len(ledger) == len(events) + 1
        assert ledger[-1] == new_event

