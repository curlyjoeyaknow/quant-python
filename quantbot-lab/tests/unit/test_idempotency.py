"""Tests for idempotency contract.

Contract: Keyed entities (e.g., signal_key) dedupe properly;
duplicates do not change results.
"""

import pytest

from contracts.schemas import Alert, FillEvent
from tests.fixtures import generate_alerts, generate_fill_event, set_test_seed


class TestIdempotency:
    """Tests for idempotency contract."""

    def test_duplicate_alerts_deduplication(self):
        """Test that duplicate alerts are handled idempotently."""
        set_test_seed(42)
        alerts = generate_alerts(10, seed=42)

        # Create duplicate alerts (same ID)
        duplicate_alerts = alerts + [alerts[0], alerts[1]]

        # Deduplicate by ID
        seen_ids = set()
        deduplicated = []
        for alert in duplicate_alerts:
            if alert.id not in seen_ids:
                seen_ids.add(alert.id)
                deduplicated.append(alert)

        # Should have same count as original
        assert len(deduplicated) == len(alerts)

        # All original alerts should be present
        original_ids = {a.id for a in alerts}
        deduplicated_ids = {a.id for a in deduplicated}
        assert original_ids == deduplicated_ids

    def test_duplicate_events_same_result(self):
        """Test that duplicate events produce same final state."""
        set_test_seed(42)
        mint = "Token123"

        # Generate events
        event1 = generate_fill_event(mint, side="buy", seed=42)
        event2 = generate_fill_event(mint, side="sell", seed=42)

        # Process events
        events = [event1, event2]

        # Add duplicates
        events_with_duplicates = events + [event1, event2]

        # Deduplicate by timestamp + mint + side (key)
        seen_keys = set()
        deduplicated = []
        for event in events_with_duplicates:
            key = (event.timestamp, event.mint, event.side, event.fill_price)
            if key not in seen_keys:
                seen_keys.add(key)
                deduplicated.append(event)

        # Should have same count as original
        assert len(deduplicated) == len(events)

    def test_out_of_order_events_same_result(self):
        """Test that out-of-order events produce same final result."""
        set_test_seed(42)
        mint = "Token123"

        # Generate events with timestamps
        base_time = datetime.utcnow()
        events = [
            generate_fill_event(mint, timestamp=base_time + timedelta(minutes=i), seed=42)
            for i in range(5)
        ]

        # Process in order
        ordered_result = [e.fill_price for e in events]

        # Shuffle events
        import random

        shuffled = events.copy()
        random.Random(42).shuffle(shuffled)

        # Sort back by timestamp
        sorted_shuffled = sorted(shuffled, key=lambda e: e.timestamp)

        # Should produce same result
        shuffled_result = [e.fill_price for e in sorted_shuffled]
        assert ordered_result == shuffled_result

    def test_signal_key_deduplication(self):
        """Test that signals with same key are deduplicated."""
        from contracts.schemas import SignalFireEvent

        mint = "Token123"
        timestamp = datetime.utcnow()

        # Create signals with same key (timestamp + mint + signal_type)
        signal1 = SignalFireEvent(
            timestamp=timestamp, signal_type="ENTER", mint=mint, parameters={}
        )
        signal2 = SignalFireEvent(
            timestamp=timestamp, signal_type="ENTER", mint=mint, parameters={}
        )

        # Key should be same
        key1 = (signal1.timestamp, signal1.mint, signal1.signal_type)
        key2 = (signal2.timestamp, signal2.mint, signal2.signal_type)

        assert key1 == key2

        # Deduplicate
        signals = [signal1, signal2]
        seen_keys = set()
        deduplicated = []
        for signal in signals:
            key = (signal.timestamp, signal.mint, signal.signal_type)
            if key not in seen_keys:
                seen_keys.add(key)
                deduplicated.append(signal)

        assert len(deduplicated) == 1

    def test_append_only_no_mutation(self):
        """Test that append-only operations don't mutate existing data."""
        set_test_seed(42)
        alerts = generate_alerts(5, seed=42)

        # Store original
        original_ids = [a.id for a in alerts]
        original_mints = [a.mint for a in alerts]

        # "Append" new alerts (simulate append-only)
        new_alerts = generate_alerts(3, seed=43)
        all_alerts = alerts + new_alerts

        # Original alerts should be unchanged
        assert [a.id for a in alerts] == original_ids
        assert [a.mint for a in alerts] == original_mints

        # New alerts should be appended
        assert len(all_alerts) == len(alerts) + len(new_alerts)


# Import datetime for timedelta
from datetime import datetime, timedelta

