"""Trading fees model."""

import logging
from typing import Dict, Optional

logger = logging.getLogger(__name__)


class TradingFees:
    """Trading fees calculator.
    
    Calculates maker and taker fees for trades.
    """

    def __init__(
        self,
        maker_fee_pct: float = 0.0002,  # 0.02% (2 bps)
        taker_fee_pct: float = 0.0005,  # 0.05% (5 bps)
    ):
        """Initialize TradingFees.

        Args:
            maker_fee_pct: Maker fee percentage (default: 0.02%)
            taker_fee_pct: Taker fee percentage (default: 0.05%)
        """
        self.maker_fee_pct = maker_fee_pct
        self.taker_fee_pct = taker_fee_pct

    def calculate_fee(
        self,
        trade_value: float,
        is_maker: bool = False,
    ) -> float:
        """Calculate trading fee.

        Args:
            trade_value: Trade value (price * quantity)
            is_maker: True if maker order, False if taker

        Returns:
            Fee amount in quote currency
        """
        fee_pct = self.maker_fee_pct if is_maker else self.taker_fee_pct
        return trade_value * fee_pct

    def calculate_entry_fee(self, entry_value: float, is_maker: bool = False) -> float:
        """Calculate entry fee."""
        return self.calculate_fee(entry_value, is_maker)

    def calculate_exit_fee(self, exit_value: float, is_maker: bool = False) -> float:
        """Calculate exit fee."""
        return self.calculate_fee(exit_value, is_maker)

    def calculate_round_trip_fee(
        self,
        trade_value: float,
        entry_is_maker: bool = False,
        exit_is_maker: bool = False,
    ) -> float:
        """Calculate round-trip fee (entry + exit).

        Args:
            trade_value: Trade value
            entry_is_maker: True if entry was maker order
            exit_is_maker: True if exit was maker order

        Returns:
            Total round-trip fee
        """
        entry_fee = self.calculate_entry_fee(trade_value, entry_is_maker)
        exit_fee = self.calculate_exit_fee(trade_value, exit_is_maker)
        return entry_fee + exit_fee

    def adjust_pnl_for_fees(
        self,
        gross_pnl: float,
        entry_value: float,
        exit_value: float,
        entry_is_maker: bool = False,
        exit_is_maker: bool = False,
    ) -> Dict[str, float]:
        """Adjust P&L for trading fees.

        Args:
            gross_pnl: Gross P&L before fees
            entry_value: Entry trade value
            exit_value: Exit trade value
            entry_is_maker: True if entry was maker
            exit_is_maker: True if exit was maker

        Returns:
            Dictionary with gross_pnl, fees, net_pnl
        """
        entry_fee = self.calculate_entry_fee(entry_value, entry_is_maker)
        exit_fee = self.calculate_exit_fee(exit_value, exit_is_maker)
        total_fees = entry_fee + exit_fee
        net_pnl = gross_pnl - total_fees

        return {
            "gross_pnl": gross_pnl,
            "entry_fee": entry_fee,
            "exit_fee": exit_fee,
            "total_fees": total_fees,
            "net_pnl": net_pnl,
        }

