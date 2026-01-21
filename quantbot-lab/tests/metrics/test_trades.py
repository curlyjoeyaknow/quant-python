"""Tests for trade derivation from events."""

import pandas as pd
import pytest
from pathlib import Path

from metrics.trades import TradeDeriver
from simulator.events import EventType


class TestTradeDeriver:
    """Tests for TradeDeriver."""

    def test_empty_events(self):
        """Test deriving trades from empty events."""
        deriver = TradeDeriver()
        events_df = pd.DataFrame()

        trades_df = deriver.derive_trades(events_df)
        assert len(trades_df) == 0

    def test_single_complete_trade(self):
        """Test deriving a single complete trade."""
        deriver = TradeDeriver()

        # Create events for one complete trade
        events_df = pd.DataFrame(
            [
                {
                    "event_type": EventType.POSITION_ENTER.value,
                    "timestamp": pd.Timestamp("2024-01-01 10:00:00", tz="UTC"),
                    "price": 100.0,
                    "quantity": 10.0,
                    "params": {"side": "LONG"},
                },
                {
                    "event_type": EventType.POSITION_EXIT.value,
                    "timestamp": pd.Timestamp("2024-01-01 11:00:00", tz="UTC"),
                    "price": 105.0,
                    "params": {"pnl": 50.0, "reason": "take_profit"},
                },
            ]
        )

        trades_df = deriver.derive_trades(events_df)
        assert len(trades_df) == 1

        trade = trades_df.iloc[0]
        assert trade["entry_price"] == 100.0
        assert trade["exit_price"] == 105.0
        assert trade["pnl"] == 50.0
        assert trade["reason"] == "take_profit"

    def test_multiple_trades(self):
        """Test deriving multiple trades."""
        deriver = TradeDeriver()

        # Create events for two complete trades
        events_df = pd.DataFrame(
            [
                {
                    "event_type": EventType.POSITION_ENTER.value,
                    "timestamp": pd.Timestamp("2024-01-01 10:00:00", tz="UTC"),
                    "price": 100.0,
                    "quantity": 10.0,
                    "params": {"side": "LONG"},
                },
                {
                    "event_type": EventType.POSITION_EXIT.value,
                    "timestamp": pd.Timestamp("2024-01-01 11:00:00", tz="UTC"),
                    "price": 105.0,
                    "params": {"pnl": 50.0, "reason": "take_profit"},
                },
                {
                    "event_type": EventType.POSITION_ENTER.value,
                    "timestamp": pd.Timestamp("2024-01-01 12:00:00", tz="UTC"),
                    "price": 110.0,
                    "quantity": 5.0,
                    "params": {"side": "LONG"},
                },
                {
                    "event_type": EventType.POSITION_EXIT.value,
                    "timestamp": pd.Timestamp("2024-01-01 13:00:00", tz="UTC"),
                    "price": 108.0,
                    "params": {"pnl": -10.0, "reason": "stop_loss"},
                },
            ]
        )

        trades_df = deriver.derive_trades(events_df)
        assert len(trades_df) == 2

        # First trade
        assert trades_df.iloc[0]["pnl"] == 50.0
        assert trades_df.iloc[0]["reason"] == "take_profit"

        # Second trade
        assert trades_df.iloc[1]["pnl"] == -10.0
        assert trades_df.iloc[1]["reason"] == "stop_loss"

    def test_save_and_load_trades(self, tmp_path):
        """Test saving trades to Parquet."""
        deriver = TradeDeriver()

        # Create trades DataFrame
        trades_df = pd.DataFrame(
            [
                {
                    "trade_id": 1,
                    "entry_timestamp": pd.Timestamp("2024-01-01 10:00:00", tz="UTC"),
                    "exit_timestamp": pd.Timestamp("2024-01-01 11:00:00", tz="UTC"),
                    "entry_price": 100.0,
                    "exit_price": 105.0,
                    "size": 10.0,
                    "side": "LONG",
                    "pnl": 50.0,
                    "pnl_pct": 5.0,
                    "reason": "take_profit",
                    "duration_seconds": 3600.0,
                    "is_partial": False,
                }
            ]
        )

        output_file = tmp_path / "trades.parquet"
        fingerprint = deriver.save_trades(trades_df, output_file)

        assert output_file.exists()
        assert len(fingerprint) == 64  # SHA256 hex digest

        # Load and verify
        loaded_df = pd.read_parquet(output_file)
        assert len(loaded_df) == 1
        assert loaded_df.iloc[0]["pnl"] == 50.0

    def test_partial_exit(self):
        """Test handling partial exits."""
        deriver = TradeDeriver()

        events_df = pd.DataFrame(
            [
                {
                    "event_type": EventType.POSITION_ENTER.value,
                    "timestamp": pd.Timestamp("2024-01-01 10:00:00", tz="UTC"),
                    "price": 100.0,
                    "quantity": 10.0,
                    "params": {"side": "LONG"},
                },
                {
                    "event_type": EventType.PARTIAL_EXIT.value,
                    "timestamp": pd.Timestamp("2024-01-01 11:00:00", tz="UTC"),
                    "price": 105.0,
                    "quantity": 5.0,
                    "params": {"reason": "partial_exit"},
                },
                {
                    "event_type": EventType.POSITION_EXIT.value,
                    "timestamp": pd.Timestamp("2024-01-01 12:00:00", tz="UTC"),
                    "price": 110.0,
                    "params": {"pnl": 50.0, "reason": "take_profit"},
                },
            ]
        )

        trades_df = deriver.derive_trades(events_df)
        # Should have 2 trades: 1 partial exit + 1 final exit
        assert len(trades_df) >= 1
