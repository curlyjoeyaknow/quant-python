"""Gate 1: Byte-Identical Reproducibility

Criterion: Can you run the same RunSpec twice and get byte-identical
summary.json (or within a fixed tolerance)?
"""

import hashlib
import json
from datetime import datetime, timedelta

import pytest

from contracts.schemas import RunSpec
from tests.fixtures import generate_runspec, set_test_seed


class TestGate1Reproducibility:
    """Tests for Gate 1: Byte-Identical Reproducibility."""

    def test_same_runspec_same_hash(self):
        """Test that same RunSpec produces same hash."""
        start_date = datetime(2024, 1, 1)
        end_date = datetime(2024, 1, 31)

        runspec1 = generate_runspec(
            start_date=start_date,
            end_date=end_date,
            seed=42,
            engine_version="0.1.0",
        )

        runspec2 = generate_runspec(
            start_date=start_date,
            end_date=end_date,
            seed=42,
            engine_version="0.1.0",
        )

        # Serialize to JSON and hash
        def hash_runspec(rs: RunSpec) -> str:
            # Pydantic v2: model_dump() then json.dumps() for sort_keys
            data_dict = rs.model_dump(mode='json')
            data = json.dumps(data_dict, sort_keys=True, default=str)
            return hashlib.sha256(data.encode()).hexdigest()

        hash1 = hash_runspec(runspec1)
        hash2 = hash_runspec(runspec2)

        assert hash1 == hash2, "Same RunSpec should produce same hash"

    def test_same_inputs_same_outputs(self):
        """Test that same inputs produce same outputs."""
        set_test_seed(42)

        # Generate inputs
        from tests.fixtures import generate_alerts, generate_candles

        alerts1 = generate_alerts(10, seed=42)
        candles1 = generate_candles("Token123", days=7, seed=42)

        # Reset seed and regenerate
        set_test_seed(42)
        alerts2 = generate_alerts(10, seed=42)
        candles2 = generate_candles("Token123", days=7, seed=42)

        # Should be identical
        assert len(alerts1) == len(alerts2)
        assert len(candles1) == len(candles2)

        for a1, a2 in zip(alerts1, alerts2):
            assert a1.id == a2.id
            assert a1.mint == a2.mint

        for c1, c2 in zip(candles1, candles2):
            assert c1.timestamp == c2.timestamp
            assert abs(c1.close - c2.close) < 1e-9  # Floating-point tolerance

    def test_floating_point_tolerance(self):
        """Test that floating-point comparisons use tolerance."""
        tolerance = 1e-9

        # Values within tolerance should be considered equal
        value1 = 100.0
        value2 = 100.0 + tolerance / 2

        assert abs(value1 - value2) < tolerance

        # Values outside tolerance should be considered different
        value3 = 100.0 + tolerance * 2
        assert abs(value1 - value3) >= tolerance

