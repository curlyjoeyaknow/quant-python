"""Comprehensive tests for ExecutionPolicyExecutor."""

import logging
from datetime import datetime, timezone

import pandas as pd
import pytest

from simulator.execution.base import ExecutionPolicyPlugin, TradeEvent, TradeEventType
from simulator.execution.executor import ExecutionPolicyExecutor
from simulator.state import PositionState, PositionStateType
from signals.base import Signal, SignalType


class TestExecutionPolicyExecutor:
    """Tests for ExecutionPolicyExecutor."""

    @pytest.fixture
    def sample_state(self):
        """Create sample position state."""
        return PositionState(initial_capital=10000.0)

    @pytest.fixture
    def sample_candle(self):
        """Create sample candle."""
        return pd.Series(
            {
                "open": 100.0,
                "high": 105.0,
                "low": 99.0,
                "close": 103.0,
                "volume": 1000.0,
            },
            name=pd.Timestamp("2024-01-01 10:00:00", tz=timezone.utc),
        )

    @pytest.fixture
    def sample_signals(self):
        """Create sample signals."""
        return [
            Signal(
                signal_type=SignalType.ENTER,
                timestamp=pd.Timestamp("2024-01-01 10:00:00", tz=timezone.utc),
                params={"price": 100.0},
            )
        ]

    def test_initialization_empty_plugins(self):
        """Test executor initialization with empty plugin list."""
        executor = ExecutionPolicyExecutor([])
        assert len(executor.plugins) == 0

    def test_initialization_with_plugins(self, sample_state, sample_candle, sample_signals):
        """Test executor initialization with plugins."""
        class TestPlugin(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                return []

        plugin1 = TestPlugin(name="Plugin1", version="1.0.0", priority=10)
        plugin2 = TestPlugin(name="Plugin2", version="1.0.0", priority=20)
        
        executor = ExecutionPolicyExecutor([plugin2, plugin1])  # Out of order
        
        # Should be sorted by priority
        assert len(executor.plugins) == 2
        assert executor.plugins[0].name == "Plugin1"  # Lower priority first
        assert executor.plugins[1].name == "Plugin2"

    def test_execute_empty_plugins(self, sample_state, sample_candle, sample_signals):
        """Test executing with no plugins."""
        executor = ExecutionPolicyExecutor([])
        events = executor.execute(sample_state, sample_candle, sample_signals)
        assert events == []

    def test_execute_single_plugin(self, sample_state, sample_candle, sample_signals):
        """Test executing with single plugin."""
        class TestPlugin(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                return [
                    TradeEvent(
                        event_type=TradeEventType.FILL,
                        timestamp=candle.name,
                        price=candle["close"],
                        quantity=1.0,
                    )
                ]

        plugin = TestPlugin(name="TestPlugin", version="1.0.0", priority=50)
        executor = ExecutionPolicyExecutor([plugin])
        
        events = executor.execute(sample_state, sample_candle, sample_signals)
        assert len(events) == 1
        assert events[0].event_type == TradeEventType.FILL
        assert events[0].price == 103.0

    def test_execute_multiple_plugins_priority_order(self, sample_state, sample_candle, sample_signals):
        """Test that plugins execute in priority order."""
        execution_order = []

        class Plugin1(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                execution_order.append(1)
                return [
                    TradeEvent(
                        event_type=TradeEventType.FILL,
                        timestamp=candle.name,
                        price=100.0,
                        quantity=1.0,
                    )
                ]

        class Plugin2(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                execution_order.append(2)
                return [
                    TradeEvent(
                        event_type=TradeEventType.STOP_CHANGE,
                        timestamp=candle.name,
                        price=99.0,
                    )
                ]

        plugin1 = Plugin1(name="Plugin1", version="1.0.0", priority=10)
        plugin2 = Plugin2(name="Plugin2", version="1.0.0", priority=20)
        
        executor = ExecutionPolicyExecutor([plugin2, plugin1])  # Out of order
        
        events = executor.execute(sample_state, sample_candle, sample_signals)
        
        # Should execute in priority order (lower priority number = higher priority)
        assert execution_order == [1, 2]
        assert len(events) == 2
        assert events[0].event_type == TradeEventType.FILL  # From Plugin1
        assert events[1].event_type == TradeEventType.STOP_CHANGE  # From Plugin2

    def test_execute_plugin_returns_empty_list(self, sample_state, sample_candle, sample_signals):
        """Test executing plugin that returns empty list."""
        class TestPlugin(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                return []

        plugin = TestPlugin(name="TestPlugin", version="1.0.0", priority=50)
        executor = ExecutionPolicyExecutor([plugin])
        
        events = executor.execute(sample_state, sample_candle, sample_signals)
        assert events == []

    def test_execute_plugin_returns_none(self, sample_state, sample_candle, sample_signals):
        """Test executing plugin that returns None (should be handled gracefully)."""
        class TestPlugin(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                return None

        plugin = TestPlugin(name="TestPlugin", version="1.0.0", priority=50)
        executor = ExecutionPolicyExecutor([plugin])
        
        # Should not crash, but may raise error when trying to extend
        events = executor.execute(sample_state, sample_candle, sample_signals)
        # Executor should handle None gracefully
        assert isinstance(events, list)

    def test_execute_plugin_error_handling(self, sample_state, sample_candle, sample_signals, caplog):
        """Test that executor handles plugin errors gracefully."""
        class FailingPlugin(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                raise ValueError("Test error")

        class WorkingPlugin(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                return [
                    TradeEvent(
                        event_type=TradeEventType.FILL,
                        timestamp=candle.name,
                        price=100.0,
                        quantity=1.0,
                    )
                ]

        failing_plugin = FailingPlugin(name="FailingPlugin", version="1.0.0", priority=10)
        working_plugin = WorkingPlugin(name="WorkingPlugin", version="1.0.0", priority=20)
        
        executor = ExecutionPolicyExecutor([failing_plugin, working_plugin])
        
        with caplog.at_level(logging.ERROR):
            events = executor.execute(sample_state, sample_candle, sample_signals)
        
        # Should continue with other plugins despite error
        assert len(events) == 1
        assert events[0].event_type == TradeEventType.FILL
        assert "Error executing plugin FailingPlugin" in caplog.text

    def test_execute_all_plugins_error(self, sample_state, sample_candle, sample_signals, caplog):
        """Test executor when all plugins error."""
        class FailingPlugin1(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                raise ValueError("Error 1")

        class FailingPlugin2(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                raise ValueError("Error 2")

        plugin1 = FailingPlugin1(name="FailingPlugin1", version="1.0.0", priority=10)
        plugin2 = FailingPlugin2(name="FailingPlugin2", version="1.0.0", priority=20)
        
        executor = ExecutionPolicyExecutor([plugin1, plugin2])
        
        with caplog.at_level(logging.ERROR):
            events = executor.execute(sample_state, sample_candle, sample_signals)
        
        # Should return empty list, not crash
        assert events == []
        assert "Error executing plugin" in caplog.text

    def test_get_metadata_empty(self):
        """Test getting metadata with no plugins."""
        executor = ExecutionPolicyExecutor([])
        metadata = executor.get_metadata()
        
        assert metadata["plugin_count"] == 0
        assert metadata["plugins"] == []
        assert metadata["execution_order"] == []

    def test_get_metadata_with_plugins(self):
        """Test getting metadata with plugins."""
        class TestPlugin(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                return []

        plugin1 = TestPlugin(name="Plugin1", version="1.0.0", priority=10, params={"param1": "value1"})
        plugin2 = TestPlugin(name="Plugin2", version="2.0.0", priority=20, params={"param2": "value2"})
        
        executor = ExecutionPolicyExecutor([plugin2, plugin1])
        metadata = executor.get_metadata()
        
        assert metadata["plugin_count"] == 2
        assert len(metadata["plugins"]) == 2
        assert metadata["execution_order"] == ["Plugin1", "Plugin2"]  # Sorted by priority
        assert metadata["plugins"][0]["name"] == "Plugin1"
        assert metadata["plugins"][0]["priority"] == 10

    def test_repr(self):
        """Test string representation."""
        class TestPlugin(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                return []

        plugin1 = TestPlugin(name="Plugin1", version="1.0.0", priority=10)
        plugin2 = TestPlugin(name="Plugin2", version="1.0.0", priority=20)
        
        executor = ExecutionPolicyExecutor([plugin1, plugin2])
        repr_str = repr(executor)
        
        assert "ExecutionPolicyExecutor" in repr_str
        assert "Plugin1" in repr_str
        assert "Plugin2" in repr_str

    def test_repr_empty(self):
        """Test string representation with no plugins."""
        executor = ExecutionPolicyExecutor([])
        repr_str = repr(executor)
        
        assert "ExecutionPolicyExecutor" in repr_str
        assert "plugins=[]" in repr_str

    def test_execute_accumulates_all_events(self, sample_state, sample_candle, sample_signals):
        """Test that executor accumulates events from all plugins."""
        class Plugin1(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                return [
                    TradeEvent(
                        event_type=TradeEventType.FILL,
                        timestamp=candle.name,
                        price=100.0,
                        quantity=1.0,
                    ),
                    TradeEvent(
                        event_type=TradeEventType.STOP_CHANGE,
                        timestamp=candle.name,
                        price=99.0,
                    ),
                ]

        class Plugin2(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                return [
                    TradeEvent(
                        event_type=TradeEventType.POSITION_UPDATE,
                        timestamp=candle.name,
                    )
                ]

        plugin1 = Plugin1(name="Plugin1", version="1.0.0", priority=10)
        plugin2 = Plugin2(name="Plugin2", version="1.0.0", priority=20)
        
        executor = ExecutionPolicyExecutor([plugin1, plugin2])
        events = executor.execute(sample_state, sample_candle, sample_signals)
        
        assert len(events) == 3
        assert events[0].event_type == TradeEventType.FILL
        assert events[1].event_type == TradeEventType.STOP_CHANGE
        assert events[2].event_type == TradeEventType.POSITION_UPDATE

    def test_execute_with_no_signals(self, sample_state, sample_candle):
        """Test executing with empty signals list."""
        class TestPlugin(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                return [
                    TradeEvent(
                        event_type=TradeEventType.FILL,
                        timestamp=candle.name,
                        price=candle["close"],
                        quantity=1.0,
                    )
                ]

        plugin = TestPlugin(name="TestPlugin", version="1.0.0", priority=50)
        executor = ExecutionPolicyExecutor([plugin])
        
        events = executor.execute(sample_state, sample_candle, [])
        assert len(events) == 1

    def test_priority_sorting_stable(self):
        """Test that priority sorting is stable for plugins with same priority."""
        class TestPlugin(ExecutionPolicyPlugin):
            def execute(self, state, candle, signals):
                return []

        plugin1 = TestPlugin(name="Plugin1", version="1.0.0", priority=50)
        plugin2 = TestPlugin(name="Plugin2", version="1.0.0", priority=50)
        plugin3 = TestPlugin(name="Plugin3", version="1.0.0", priority=50)
        
        executor = ExecutionPolicyExecutor([plugin1, plugin2, plugin3])
        
        # With same priority, order should be preserved (stable sort)
        assert executor.plugins[0].name == "Plugin1"
        assert executor.plugins[1].name == "Plugin2"
        assert executor.plugins[2].name == "Plugin3"

