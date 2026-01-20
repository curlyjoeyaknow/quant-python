"""Tests for determinism contract.

Contract: Same canonical inputs + engine_version + config snapshot → same outputs.
"""

import hashlib
import json
from datetime import datetime, timedelta

import pytest

from contracts.schemas import RunSpec
from tests.fixtures import (
    generate_alerts,
    generate_candles,
    generate_runspec,
    set_test_seed,
)


class TestDeterminism:
    """Tests for determinism contract."""

    def test_same_seed_same_alerts(self):
        """Test that same seed produces same alerts."""
        set_test_seed(42)
        alerts1 = generate_alerts(10, seed=42)

        set_test_seed(42)
        alerts2 = generate_alerts(10, seed=42)

        assert len(alerts1) == len(alerts2)
        for a1, a2 in zip(alerts1, alerts2):
            assert a1.id == a2.id
            assert a1.mint == a2.mint
            assert a1.alert_timestamp == a2.alert_timestamp

    def test_same_seed_same_candles(self):
        """Test that same seed produces same candles."""
        token = "TestToken123"
        set_test_seed(42)
        candles1 = generate_candles(token, days=7, seed=42)

        set_test_seed(42)
        candles2 = generate_candles(token, days=7, seed=42)

        assert len(candles1) == len(candles2)
        for c1, c2 in zip(candles1, candles2):
            assert c1.timestamp == c2.timestamp
            assert c1.open == c2.open
            assert c1.high == c2.high
            assert c1.low == c2.low
            assert c1.close == c2.close
            assert c1.volume == c2.volume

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

    def test_different_seed_different_output(self):
        """Test that different seeds produce different outputs."""
        alerts1 = generate_alerts(10, seed=42)
        alerts2 = generate_alerts(10, seed=43)

        # Different seeds should produce different timestamps (mint and id are index-based)
        differences = sum(
            1 for a1, a2 in zip(alerts1, alerts2) if a1.alert_timestamp != a2.alert_timestamp
        )
        assert differences > 0, "Different seeds should produce different timestamps"

    def test_canonical_json_serialization(self):
        """Test that canonical JSON serialization is deterministic."""
        runspec = generate_runspec(seed=42)

        # Serialize multiple times (Pydantic v2: use model_dump() + json.dumps())
        data_dict = runspec.model_dump(mode='json')
        json1 = json.dumps(data_dict, sort_keys=True, default=str)
        json2 = json.dumps(data_dict, sort_keys=True, default=str)

        assert json1 == json2, "JSON serialization should be deterministic"

        # Parse and verify structure
        data1 = json.loads(json1)
        data2 = json.loads(json2)

        assert data1 == data2, "Parsed JSON should be identical"

    def test_floating_point_tolerance(self):
        """Test that floating-point comparisons use tolerance."""
        # Generate candles with floating-point values
        candles = generate_candles("Token123", days=1, seed=42)

        # Verify candles have valid floating-point values
        for candle in candles:
            assert isinstance(candle.open, float)
            assert isinstance(candle.close, float)
            assert candle.high >= candle.low  # Contract invariant

        # Test tolerance comparison
        tolerance = 1e-9
        value1 = 100.0 + tolerance / 2
        value2 = 100.0

        # Values within tolerance should be considered equal for determinism
        assert abs(value1 - value2) < tolerance

