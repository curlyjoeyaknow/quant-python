"""Property-based tests for permutation invariance.

Contract: Permutation invariance - shuffle events → same final outputs
(when logically order-independent).
"""

from datetime import datetime, timedelta
from typing import List

import pytest

try:
    from hypothesis import given, strategies as st
    HAS_HYPOTHESIS = True
except ImportError:
    HAS_HYPOTHESIS = False
    # Fallback for when hypothesis is not installed
    def given(*args, **kwargs):
        def decorator(func):
            return func
        return decorator
    st = None

from contracts.schemas import Alert, FillEvent
from tests.fixtures import generate_alerts, generate_fill_event, set_test_seed


class TestPermutationInvariance:
    """Tests for permutation invariance property."""

    @pytest.mark.skipif(not HAS_HYPOTHESIS, reason="hypothesis not installed")
    @given(st.lists(st.integers(min_value=1, max_value=100), min_size=1, max_size=20) if st else None)
    def test_shuffled_alerts_same_deduplication(self, alert_indices: List[int]):
        """Test that shuffled alerts produce same deduplication result."""
        set_test_seed(42)

        # Generate alerts
        alerts = generate_alerts(len(alert_indices), seed=42)

        # Create duplicates
        duplicate_alerts = alerts + alerts[: len(alerts) // 2]

        # Deduplicate original order
        seen_ids_original = set()
        deduplicated_original = []
        for alert in duplicate_alerts:
            if alert.id not in seen_ids_original:
                seen_ids_original.add(alert.id)
                deduplicated_original.append(alert)

        # Shuffle and deduplicate
        import random

        shuffled = duplicate_alerts.copy()
        random.Random(42).shuffle(shuffled)

        seen_ids_shuffled = set()
        deduplicated_shuffled = []
        for alert in shuffled:
            if alert.id not in seen_ids_shuffled:
                seen_ids_shuffled.add(alert.id)
                deduplicated_shuffled.append(alert)

        # Should have same count and same IDs
        assert len(deduplicated_original) == len(deduplicated_shuffled)
        assert seen_ids_original == seen_ids_shuffled

    @pytest.mark.skipif(not HAS_HYPOTHESIS, reason="hypothesis not installed")
    @given(st.lists(st.floats(min_value=0.1, max_value=100.0), min_size=1, max_size=10) if st else None)
    def test_shuffled_events_same_final_state(self, prices: List[float]):
        """Test that shuffled events produce same final state when sorted."""
        set_test_seed(42)
        mint = "Token123"
        base_time = datetime.utcnow()

        # Generate events with prices
        events = [
            generate_fill_event(
                mint, timestamp=base_time + timedelta(minutes=i), price=price, seed=42 + i
            )
            for i, price in enumerate(prices)
        ]

        # Process in order
        ordered_result = [e.fill_price for e in events]

        # Shuffle
        import random

        shuffled = events.copy()
        random.Random(42).shuffle(shuffled)

        # Sort back by timestamp
        sorted_shuffled = sorted(shuffled, key=lambda e: e.timestamp)

        # Should produce same result
        shuffled_result = [e.fill_price for e in sorted_shuffled]
        assert ordered_result == shuffled_result

    @pytest.mark.skipif(not HAS_HYPOTHESIS, reason="hypothesis not installed")
    @given(st.lists(st.integers(min_value=0, max_value=1000), min_size=1, max_size=50) if st else None)
    def test_duplicate_invariance(self, indices: List[int]):
        """Test that duplicates don't change results (idempotency property)."""
        set_test_seed(42)

        # Generate unique alerts
        unique_alerts = generate_alerts(len(set(indices)), seed=42)

        # Create list with duplicates based on indices
        alerts_with_duplicates = [unique_alerts[i % len(unique_alerts)] for i in indices]

        # Deduplicate
        seen_ids = set()
        deduplicated = []
        for alert in alerts_with_duplicates:
            if alert.id not in seen_ids:
                seen_ids.add(alert.id)
                deduplicated.append(alert)

        # Should have same unique count regardless of duplicates
        assert len(deduplicated) == len(unique_alerts)
        assert {a.id for a in deduplicated} == {a.id for a in unique_alerts}

