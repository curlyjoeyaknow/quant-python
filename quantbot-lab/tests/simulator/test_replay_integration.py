"""Integration tests for candle replay simulator."""

import tempfile
from pathlib import Path

import pandas as pd
import pytest

from features.plugins.sma import SMA
from features.plugins.vwap import VWAP
from features.time_fence import TimeFenceContext
from signals.base import Signal, SignalType
from signals.executor import SignalPipelineExecutor
from signals.plugins.cross_above_vwap import CrossAboveVWAP
from simulator.events import EventType
from simulator.execution.executor import ExecutionPolicyExecutor
from simulator.execution.plugins.position_sizing import PositionSizing
from simulator.execution.plugins.trailing_stop import TrailingStop
from simulator.fills.plugins.close_price_fill import ClosePriceFill
from simulator.replay import CandleReplaySimulator
from simulator.state import PositionStateType


class TestCandleReplaySimulator:
    """Integration tests for CandleReplaySimulator."""

    @pytest.fixture
    def sample_candles(self):
        """Create sample candle data."""
        timestamps = pd.date_range("2024-01-01 10:00:00", periods=20, freq="5min")
        data = {
            "open": [50.0 + i * 0.5 for i in range(20)],
            "high": [51.0 + i * 0.5 for i in range(20)],
            "low": [49.0 + i * 0.5 for i in range(20)],
            "close": [50.0 + i * 0.5 for i in range(20)],
            "volume": [1000.0] * 20,
        }
        return pd.DataFrame(data, index=timestamps)

    @pytest.fixture
    def sample_features(self, sample_candles):
        """Create sample features with VWAP."""
        # Add VWAP feature
        features_df = sample_candles.copy()
        features_df["vwap_20"] = features_df["close"] * 0.98  # Below close initially
        return features_df

    def test_simulator_initialization(self, sample_candles, sample_features):
        """Test simulator initialization."""
        signal_executor = SignalPipelineExecutor([])
        execution_executor = ExecutionPolicyExecutor([])
        fill_model = ClosePriceFill()

        simulator = CandleReplaySimulator(
            candles_df=sample_candles,
            features_df=sample_features,
            signal_executor=signal_executor,
            execution_executor=execution_executor,
            fill_model=fill_model,
            initial_capital=10000.0,
        )

        assert simulator.initial_capital == 10000.0
        assert simulator.state.state == PositionStateType.NO_POSITION

    def test_simple_buy_and_hold(self, sample_candles, sample_features):
        """Test simple buy and hold strategy."""
        # Create signal plugin that enters on first candle
        class AlwaysEnterSignal:
            def __init__(self, name, version, params=None):
                self.name = name
                self.version = version
                self.params = params or {}
                self._entered = False

            def generate(self, context: TimeFenceContext):
                if not self._entered:
                    self._entered = True
                    current_row = context.current_row
                    return [
                        Signal(
                            signal_type=SignalType.ENTER,
                            timestamp=context.current_timestamp,
                            params={"price": current_row["close"]},
                        )
                    ]
                return []

            def get_metadata(self):
                return {"name": self.name, "version": self.version}

        signal_plugin = AlwaysEnterSignal(name="AlwaysEnter", version="1.0.0")
        signal_executor = SignalPipelineExecutor([signal_plugin])
        execution_executor = ExecutionPolicyExecutor([])
        fill_model = ClosePriceFill()

        simulator = CandleReplaySimulator(
            candles_df=sample_candles,
            features_df=sample_features,
            signal_executor=signal_executor,
            execution_executor=execution_executor,
            fill_model=fill_model,
            initial_capital=10000.0,
        )

        results = simulator.run()

        # Should have entered and exited (at simulation end)
        assert results["trade_count"] == 1
        assert results["final_capital"] > results["initial_capital"]  # Price went up

    def test_with_execution_policies(self, sample_candles, sample_features):
        """Test simulator with execution policies."""
        # Simple signal that enters immediately
        class ImmediateEnter:
            def __init__(self, name, version, params=None):
                self.name = name
                self.version = version
                self.params = params or {}
                self._entered = False

            def generate(self, context: TimeFenceContext):
                if not self._entered and context.current_index == 0:
                    self._entered = True
                    current_row = context.current_row
                    return [
                        Signal(
                            signal_type=SignalType.ENTER,
                            timestamp=context.current_timestamp,
                            params={"price": current_row["close"]},
                        )
                    ]
                return []

            def get_metadata(self):
                return {"name": self.name, "version": self.version}

        signal_executor = SignalPipelineExecutor([ImmediateEnter("Enter", "1.0.0")])

        # Add execution policies
        trailing_stop = TrailingStop(
            params={"distance": 0.02, "activation_profit_pct": 0.01}
        )
        execution_executor = ExecutionPolicyExecutor([trailing_stop])

        fill_model = ClosePriceFill()

        simulator = CandleReplaySimulator(
            candles_df=sample_candles,
            features_df=sample_features,
            signal_executor=signal_executor,
            execution_executor=execution_executor,
            fill_model=fill_model,
            initial_capital=10000.0,
        )

        results = simulator.run()

        # Should have trade events
        assert results["event_count"] > 0

        # Check event ledger
        events_df = simulator.get_events_df()
        assert len(events_df) > 0

    def test_event_ledger_recording(self, sample_candles, sample_features):
        """Test that events are properly recorded."""
        class SimpleEnter:
            def __init__(self, name, version, params=None):
                self.name = name
                self.version = version
                self.params = params or {}

            def generate(self, context: TimeFenceContext):
                if context.current_index == 0:
                    current_row = context.current_row
                    return [
                        Signal(
                            signal_type=SignalType.ENTER,
                            timestamp=context.current_timestamp,
                            params={"price": current_row["close"]},
                        )
                    ]
                return []

            def get_metadata(self):
                return {"name": self.name, "version": self.version}

        signal_executor = SignalPipelineExecutor([SimpleEnter("Enter", "1.0.0")])
        execution_executor = ExecutionPolicyExecutor([])
        fill_model = ClosePriceFill()

        simulator = CandleReplaySimulator(
            candles_df=sample_candles,
            features_df=sample_features,
            signal_executor=signal_executor,
            execution_executor=execution_executor,
            fill_model=fill_model,
            initial_capital=10000.0,
        )

        results = simulator.run()

        # Get events
        events_df = simulator.get_events_df()

        # Should have at least: signal, fill, position_enter, position_exit, fill
        assert len(events_df) >= 4

        # Check event types
        event_types = events_df["event_type"].unique()
        assert EventType.SIGNAL_FIRED.value in event_types
        assert EventType.FILL.value in event_types
        assert EventType.POSITION_ENTER.value in event_types
        assert EventType.POSITION_EXIT.value in event_types

    def test_save_events(self, sample_candles, sample_features):
        """Test saving events to Parquet."""
        signal_executor = SignalPipelineExecutor([])
        execution_executor = ExecutionPolicyExecutor([])
        fill_model = ClosePriceFill()

        simulator = CandleReplaySimulator(
            candles_df=sample_candles,
            features_df=sample_features,
            signal_executor=signal_executor,
            execution_executor=execution_executor,
            fill_model=fill_model,
            initial_capital=10000.0,
        )

        simulator.run()

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "events.parquet"
            fingerprint = simulator.save_events(output_path)

            assert output_path.exists()
            assert len(fingerprint) == 64  # SHA256 hex

            # Load and verify
            loaded_df = pd.read_parquet(output_path)
            assert len(loaded_df) >= 0

    def test_determinism(self, sample_candles, sample_features):
        """Test that simulation is deterministic."""
        class SimpleStrategy:
            def __init__(self, name, version, params=None):
                self.name = name
                self.version = version
                self.params = params or {}

            def generate(self, context: TimeFenceContext):
                if context.current_index == 0:
                    current_row = context.current_row
                    return [
                        Signal(
                            signal_type=SignalType.ENTER,
                            timestamp=context.current_timestamp,
                            params={"price": current_row["close"]},
                        )
                    ]
                return []

            def get_metadata(self):
                return {"name": self.name, "version": self.version}

        # Run simulation twice with same seed
        results1 = self._run_simulation(
            sample_candles, sample_features, SimpleStrategy, seed=42
        )
        results2 = self._run_simulation(
            sample_candles, sample_features, SimpleStrategy, seed=42
        )

        # Results should be identical
        assert results1["final_capital"] == results2["final_capital"]
        assert results1["trade_count"] == results2["trade_count"]

    def _run_simulation(self, candles, features, signal_class, seed=None):
        """Helper to run simulation."""
        signal_executor = SignalPipelineExecutor([signal_class("Strategy", "1.0.0")])
        execution_executor = ExecutionPolicyExecutor([])
        fill_model = ClosePriceFill()

        simulator = CandleReplaySimulator(
            candles_df=candles,
            features_df=features,
            signal_executor=signal_executor,
            execution_executor=execution_executor,
            fill_model=fill_model,
            initial_capital=10000.0,
            seed=seed,
        )

        return simulator.run()

    def test_stop_loss_execution(self, sample_candles):
        """Test that stop loss is executed."""
        # Create candles that go down
        timestamps = pd.date_range("2024-01-01 10:00:00", periods=10, freq="5min")
        data = {
            "open": [50.0 - i * 1.0 for i in range(10)],
            "high": [51.0 - i * 1.0 for i in range(10)],
            "low": [49.0 - i * 1.0 for i in range(10)],
            "close": [50.0 - i * 1.0 for i in range(10)],
            "volume": [1000.0] * 10,
        }
        candles = pd.DataFrame(data, index=timestamps)
        features = candles.copy()

        class EnterWithStop:
            def __init__(self, name, version, params=None):
                self.name = name
                self.version = version
                self.params = params or {}

            def generate(self, context: TimeFenceContext):
                if context.current_index == 0:
                    current_row = context.current_row
                    return [
                        Signal(
                            signal_type=SignalType.ENTER,
                            timestamp=context.current_timestamp,
                            params={
                                "price": current_row["close"],
                                "stop_loss": 45.0,  # Will be hit
                            },
                        )
                    ]
                return []

            def get_metadata(self):
                return {"name": self.name, "version": self.version}

        signal_executor = SignalPipelineExecutor([EnterWithStop("Strategy", "1.0.0")])
        execution_executor = ExecutionPolicyExecutor([])
        fill_model = ClosePriceFill()

        simulator = CandleReplaySimulator(
            candles_df=candles,
            features_df=features,
            signal_executor=signal_executor,
            execution_executor=execution_executor,
            fill_model=fill_model,
            initial_capital=10000.0,
        )

        results = simulator.run()

        # Should have exited via stop loss
        events_df = simulator.get_events_df()
        stop_hits = events_df[events_df["event_type"] == EventType.STOP_HIT.value]
        assert len(stop_hits) > 0

