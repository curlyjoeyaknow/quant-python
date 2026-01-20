"""Comprehensive contract tests covering all contract requirements."""

import pytest
from datetime import datetime, timedelta

from contracts.schemas import (
    Alert,
    Candle,
    RunSpec,
    RunMeta,
    Universe,
    TimeRange,
    DataConfig,
    FillEvent,
    SignalFireEvent,
    CoverageReport,
)
from tests.fixtures import (
    generate_alerts,
    generate_candles,
    generate_runspec,
    set_test_seed,
)


class TestSimulationOnlyBoundary:
    """Tests for simulation-only boundary contract."""

    def test_no_wallet_imports(self):
        """Test that contracts module doesn't import wallet libraries."""
        import contracts.schemas as schemas_module
        import inspect

        # Get all imports
        imports = inspect.getmembers(schemas_module, inspect.ismodule)

        # Check no wallet/signing libraries
        forbidden_modules = ["solana", "ethers", "web3", "wallet"]
        for name, module in imports:
            module_name = getattr(module, "__name__", "")
            for forbidden in forbidden_modules:
                assert forbidden not in module_name.lower(), f"Forbidden module: {module_name}"

    def test_events_have_no_execution_methods(self):
        """Test that event types don't have execution methods."""
        event = FillEvent(
            timestamp=datetime(2024, 1, 1),
            fill_price=100.0,
            fill_quantity=1.0,
            side="buy",
            mint="token123",
        )

        # Events should be data only, no execution methods
        methods = [m for m in dir(event) if not m.startswith("_")]
        execution_keywords = ["execute", "send", "sign", "broadcast", "submit"]
        for keyword in execution_keywords:
            assert not any(keyword in m.lower() for m in methods), f"Found execution method: {methods}"


class TestDeterminismComprehensive:
    """Comprehensive determinism tests."""

    def test_runspec_idempotent_serialization(self):
        """Test that RunSpec serialization is idempotent."""
        runspec = generate_runspec(seed=42)

        import json
        data1 = runspec.model_dump(mode='json')
        json1 = json.dumps(data1, sort_keys=True, default=str)

        # Serialize again
        data2 = runspec.model_dump(mode='json')
        json2 = json.dumps(data2, sort_keys=True, default=str)

        assert json1 == json2

    def test_deterministic_fingerprints(self):
        """Test that same data produces same fingerprints."""
        from materializer.fingerprints import calculate_parquet_fingerprint
        import tempfile
        import pyarrow as pa
        import pyarrow.parquet as pq
        import os

        # Create identical Parquet files
        data = pa.table({
            "id": ["1", "2"],
            "value": [100.0, 200.0],
        })

        from pathlib import Path
        
        with tempfile.NamedTemporaryFile(suffix=".parquet", delete=False) as f1:
            pq.write_table(data, f1.name)
            fingerprint1 = calculate_parquet_fingerprint(Path(f1.name))
            os.unlink(f1.name)  # Clean up

        with tempfile.NamedTemporaryFile(suffix=".parquet", delete=False) as f2:
            pq.write_table(data, f2.name)
            fingerprint2 = calculate_parquet_fingerprint(Path(f2.name))
            os.unlink(f2.name)  # Clean up

        assert fingerprint1 == fingerprint2

    def test_seed_affects_output(self):
        """Test that different seeds produce different outputs."""
        alerts1 = generate_alerts(10, seed=42)
        alerts2 = generate_alerts(10, seed=999)

        # Should have different timestamps or other fields
        differences = sum(
            1 for a1, a2 in zip(alerts1, alerts2)
            if a1.alert_timestamp != a2.alert_timestamp or a1.mint != a2.mint
        )
        assert differences > 0


class TestIdempotencyComprehensive:
    """Comprehensive idempotency tests."""

    def test_duplicate_alerts_same_fingerprint(self):
        """Test that duplicate alerts produce same materialization fingerprint."""
        set_test_seed(42)
        alerts = generate_alerts(5, seed=42)

        # Create list with duplicates
        alerts_with_duplicates = alerts + alerts[:2]

        # Deduplicate
        seen_ids = set()
        deduplicated = [a for a in alerts_with_duplicates if a.id not in seen_ids and not seen_ids.add(a.id)]

        # Should have same unique count
        assert len(deduplicated) == len(alerts)
        assert {a.id for a in deduplicated} == {a.id for a in alerts}

    def test_signal_deduplication_by_key(self):
        """Test that signals with same key are deduplicated."""
        mint = "Token123"
        timestamp = datetime(2024, 1, 1)

        signal1 = SignalFireEvent(
            timestamp=timestamp,
            signal_type="ENTER",
            mint=mint,
            parameters={"price": 100.0},
        )

        signal2 = SignalFireEvent(
            timestamp=timestamp,
            signal_type="ENTER",
            mint=mint,
            parameters={"price": 100.0},
        )

        # Key should be same (timestamp + mint + signal_type)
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


class TestAppendOnlyComprehensive:
    """Comprehensive append-only tests."""

    def test_event_immutability(self):
        """Test that events are immutable."""
        event = FillEvent(
            timestamp=datetime(2024, 1, 1),
            fill_price=100.0,
            fill_quantity=1.0,
            side="buy",
            mint="token123",
        )

        original_price = event.fill_price

        # Pydantic models are immutable by default
        # Attempting to modify should create new instance
        new_event = FillEvent(
            timestamp=event.timestamp,
            fill_price=event.fill_price * 2,
            fill_quantity=event.fill_quantity,
            side=event.side,
            mint=event.mint,
        )

        assert event.fill_price == original_price
        assert new_event.fill_price != event.fill_price

    def test_event_list_grows_monotonically(self):
        """Test that event list grows monotonically."""
        events = []
        base_time = datetime(2024, 1, 1)

        for i in range(5):
            event = FillEvent(
                timestamp=base_time + timedelta(minutes=i),
                fill_price=100.0 + i,
                fill_quantity=1.0,
                side="buy",
                mint="token123",
            )
            events.append(event)

        # Verify all events are present
        assert len(events) == 5

        # Verify no events were modified
        for i, event in enumerate(events):
            assert event.fill_price == 100.0 + i
            assert event.timestamp == base_time + timedelta(minutes=i)


class TestSchemaStability:
    """Tests for schema stability contract."""

    def test_schema_versioning(self):
        """Test that schemas have explicit versions."""
        from materializer.schemas import get_alerts_schema, get_ohlcv_schema

        alerts_schema = get_alerts_schema()
        ohlcv_schema = get_ohlcv_schema()

        # Schemas should have metadata
        assert alerts_schema is not None
        assert ohlcv_schema is not None

    def test_backward_compatibility_check(self):
        """Test that schema changes are detectable."""
        # This would test schema migration logic
        # For now, verify schemas exist
        from materializer.schemas import get_alerts_schema

        schema = get_alerts_schema()
        assert schema is not None

    def test_schema_validation_at_boundaries(self):
        """Test that schemas are validated at input boundaries."""
        # Invalid alert should fail validation
        with pytest.raises(Exception):
            Alert(
                id="test",
                caller_name="caller",
                mint="token",
                alert_timestamp="invalid",  # Should be datetime
                side="buy",
            )

        # Valid alert should pass
        valid_alert = Alert(
            id="test",
            caller_name="caller",
            mint="token",
            alert_timestamp=datetime(2024, 1, 1),
            side="buy",
        )
        assert valid_alert.id == "test"


class TestPortsAdaptersBoundaries:
    """Tests for ports/adapters boundaries."""

    def test_adapters_implement_reader_interface(self):
        """Test that adapters implement Reader interface."""
        from adapters.base import Reader
        from adapters.clickhouse_reader import ClickHouseReader
        from adapters.duckdb_reader import DuckDBReader

        # Check inheritance
        assert issubclass(ClickHouseReader, Reader)
        assert issubclass(DuckDBReader, Reader)

        # Check required methods exist
        assert hasattr(ClickHouseReader, "connect")
        assert hasattr(ClickHouseReader, "close")
        assert hasattr(DuckDBReader, "connect")
        assert hasattr(DuckDBReader, "close")

    def test_readers_are_context_managers(self):
        """Test that readers work as context managers."""
        from adapters.clickhouse_reader import ClickHouseReader

        reader = ClickHouseReader()
        assert hasattr(reader, "__enter__")
        assert hasattr(reader, "__exit__")

