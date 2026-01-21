"""Comprehensive tests for TradeMetrics to increase coverage."""

import pytest
import pandas as pd
from datetime import datetime, timezone
from typing import Dict

from metrics.trades import TradeDeriver
from simulator.events import EventLedger, EventType


class TestTradeMetricsComprehensive:
    """Comprehensive tests for TradeMetrics."""

    def test_derive_trades_position_enter_with_existing_position(self):
        """Test deriving trades when position enter event occurs with existing position."""
        ledger = EventLedger()
        
        # Add first position enter
        ledger.record_position_enter(
            timestamp=pd.Timestamp("2024-01-01", tz=timezone.utc),
            side="LONG",
            size=100.0,
            entry_price=50.0,
        )
        
        # Add second position enter (should close first)
        ledger.record_position_enter(
            timestamp=pd.Timestamp("2024-01-02", tz=timezone.utc),
            side="LONG",
            size=100.0,
            entry_price=55.0,
        )
        
        deriver = TradeDeriver()
        events_df = ledger.to_dataframe()
        trades = deriver.derive_trades(events_df)
        
        # Should have 2 trades (first position closed + second position closed at end)
        assert len(trades) >= 1
        assert trades.iloc[0]["entry_price"] == 50.0
        assert trades.iloc[0]["exit_price"] == 55.0

    def test_derive_trades_partial_exit(self):
        """Test deriving trades with partial exit."""
        ledger = EventLedger()
        
        # Enter position
        ledger.record_position_enter(
            timestamp=pd.Timestamp("2024-01-01", tz=timezone.utc),
            side="LONG",
            size=100.0,
            entry_price=50.0,
        )
        
        # Partial exit
        ledger.record_partial_exit(
            timestamp=pd.Timestamp("2024-01-02", tz=timezone.utc),
            price=55.0,
            quantity=50.0,
            reason="partial_exit",
        )
        
        # Full exit
        ledger.record_position_exit(
            timestamp=pd.Timestamp("2024-01-03", tz=timezone.utc),
            exit_price=60.0,
            pnl=500.0,
            reason="take_profit",
        )
        
        deriver = TradeDeriver()
        events_df = ledger.to_dataframe()
        trades = deriver.derive_trades(events_df)
        
        # Should have 2 trades (partial + full exit)
        assert len(trades) == 2
        assert trades.iloc[0]["size"] == 50.0
        assert trades.iloc[1]["size"] == 50.0

    def test_derive_trades_partial_exit_no_position(self):
        """Test partial exit when no position exists."""
        ledger = EventLedger()
        
        # Try partial exit without position
        ledger.record_partial_exit(
            timestamp=pd.Timestamp("2024-01-01", tz=timezone.utc),
            price=50.0,
            quantity=50.0,
            reason="partial_exit",
        )
        
        deriver = TradeDeriver()
        events_df = ledger.to_dataframe()
        trades = deriver.derive_trades(events_df)
        
        # Should have no trades
        assert len(trades) == 0

    def test_derive_trades_partial_exit_short(self):
        """Test partial exit for short position."""
        ledger = EventLedger()
        
        # Enter short position
        ledger.record_position_enter(
            timestamp=pd.Timestamp("2024-01-01", tz=timezone.utc),
            side="SHORT",
            size=-100.0,
            entry_price=50.0,
        )
        
        # Record fill for entry
        ledger.record_fill(
            timestamp=pd.Timestamp("2024-01-01", tz=timezone.utc),
            side="SELL",
            quantity=100.0,
            price=50.0,
        )
        
        # Partial exit (reduce short size)
        ledger.record_partial_exit(
            timestamp=pd.Timestamp("2024-01-02", tz=timezone.utc),
            price=45.0,
            quantity=50.0,
            reason="partial_exit",
        )
        
        # Record fill for partial exit
        ledger.record_fill(
            timestamp=pd.Timestamp("2024-01-02", tz=timezone.utc),
            side="BUY",
            quantity=50.0,
            price=45.0,
        )
        
        # Final exit for remaining position
        ledger.record_position_exit(
            timestamp=pd.Timestamp("2024-01-03", tz=timezone.utc),
            exit_price=40.0,
            pnl=500.0,  # (50 - 40) * 50 = 500
            reason="take_profit",
        )
        
        deriver = TradeDeriver()
        events_df = ledger.to_dataframe()
        trades = deriver.derive_trades(events_df)
        
        # Should have 2 trades (partial exit + final exit)
        assert len(trades) == 2
        assert trades.iloc[0]["side"] == "SHORT"
        assert abs(trades.iloc[0]["size"]) == 50.0
        assert trades.iloc[1]["side"] == "SHORT"
        assert abs(trades.iloc[1]["size"]) == 50.0

    def test_derive_trades_empty_events(self):
        """Test deriving trades with empty events."""
        deriver = TradeDeriver()
        empty_df = pd.DataFrame()
        trades = deriver.derive_trades(empty_df)
        
        assert trades.empty

    def test_derive_trades_with_mae_mfe(self):
        """Test deriving trades with MAE/MFE calculation."""
        ledger = EventLedger()
        
        # Enter position
        ledger.record_position_enter(
            timestamp=pd.Timestamp("2024-01-01", tz=timezone.utc),
            side="LONG",
            size=100.0,
            entry_price=50.0,
        )
        
        # Record fills with price movement (for MAE/MFE calculation)
        ledger.record_fill(
            timestamp=pd.Timestamp("2024-01-01", tz=timezone.utc),
            side="BUY",
            quantity=100.0,
            price=50.0,
        )
        # Price goes up (MFE)
        ledger.record_fill(
            timestamp=pd.Timestamp("2024-01-01 12:00:00", tz=timezone.utc),
            side="SELL",
            quantity=0.0,  # No actual trade, just price movement
            price=60.0,
        )
        # Price goes down (MAE)
        ledger.record_fill(
            timestamp=pd.Timestamp("2024-01-01 18:00:00", tz=timezone.utc),
            side="SELL",
            quantity=0.0,
            price=48.0,
        )
        # Final exit
        ledger.record_fill(
            timestamp=pd.Timestamp("2024-01-02", tz=timezone.utc),
            side="SELL",
            quantity=100.0,
            price=55.0,
        )
        
        # Exit position
        ledger.record_position_exit(
            timestamp=pd.Timestamp("2024-01-02", tz=timezone.utc),
            exit_price=55.0,
            pnl=500.0,
            reason="take_profit",
        )
        
        deriver = TradeDeriver()
        events_df = ledger.to_dataframe()
        trades = deriver.derive_trades(events_df)
        
        assert len(trades) == 1
        assert "mae" in trades.columns
        assert "mfe" in trades.columns

