"""Trade derivation from events.

This module derives trades.parquet from events.parquet by matching
entry/exit pairs and calculating trade-by-trade P&L.
"""

import logging
from pathlib import Path
from typing import Any, Optional

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from simulator.events import EventLedger, EventType

logger = logging.getLogger(__name__)


class TradeDeriver:
    """Derives trades from event ledger.

    Processes events.parquet to create trades.parquet by:
    1. Matching POSITION_ENTER and POSITION_EXIT events
    2. Calculating trade-by-trade P&L
    3. Tracking position size, entry price, exit price, timestamps
    """

    SCHEMA_VERSION = "1.0.0"

    def __init__(self):
        """Initialize TradeDeriver."""
        pass

    def derive_trades(self, events_df: pd.DataFrame) -> pd.DataFrame:
        """Derive trades from events DataFrame.

        Args:
            events_df: DataFrame with events from EventLedger

        Returns:
            DataFrame with trades (entry/exit pairs with P&L)
        """
        if events_df.empty:
            logger.warning("Empty events DataFrame provided")
            return self._empty_trades_df()

        # Sort events by timestamp
        events_df = events_df.sort_values("timestamp").reset_index(drop=True)

        trades = []
        current_position = None

        for _, event in events_df.iterrows():
            event_type = event.get("event_type")

            if event_type == EventType.POSITION_ENTER.value:
                # Start new position
                if current_position is not None:
                    logger.warning(
                        f"Position enter event at {event['timestamp']} but position already open. "
                        f"Closing previous position."
                    )
                    # Close previous position (edge case)
                    trades.append(
                        self._create_trade_from_position(
                            current_position,
                            trade_id=len(trades) + 1,
                            exit_timestamp=event["timestamp"],
                            exit_price=event.get("price", 0.0),
                            exit_reason="overlap_exit",
                            mae=None,
                            mfe=None,
                        )
                    )

                current_position = {
                    "entry_timestamp": event["timestamp"],
                    "entry_price": event.get("price", 0.0),
                    "size": self._get_event_value(event, "quantity", 0.0),
                    "side": self._get_event_value(event, "side", "LONG"),
                }

            elif event_type == EventType.POSITION_EXIT.value:
                # Close position
                if current_position is None:
                    logger.warning(f"Position exit event at {event['timestamp']} but no open position")
                    continue

                # Create trade record
                exit_price = event.get("price", 0.0)
                exit_timestamp = event["timestamp"]
                pnl = self._get_event_value(event, "pnl", None)
                reason = self._get_event_value(event, "reason", "unknown")

                # Calculate P&L if not provided
                if pnl is None:
                    pnl = self._calculate_pnl(
                        current_position["side"],
                        current_position["entry_price"],
                        exit_price,
                        current_position["size"],
                    )

                mae, mfe = self._compute_mae_mfe(
                    events_df=events_df,
                    entry_timestamp=current_position["entry_timestamp"],
                    exit_timestamp=exit_timestamp,
                    side=current_position["side"],
                    entry_price=current_position["entry_price"],
                )

                trade = {
                    "trade_id": len(trades) + 1,
                    "entry_timestamp": current_position["entry_timestamp"],
                    "exit_timestamp": exit_timestamp,
                    "entry_price": current_position["entry_price"],
                    "exit_price": exit_price,
                    "size": current_position["size"],
                    "side": current_position["side"],
                    "pnl": pnl,
                    "pnl_pct": (pnl / (current_position["entry_price"] * abs(current_position["size"]))) * 100 if current_position["entry_price"] > 0 else 0.0,
                    "reason": reason,
                    "exit_reason": reason,
                    "duration_seconds": (exit_timestamp - current_position["entry_timestamp"]).total_seconds() if isinstance(exit_timestamp, pd.Timestamp) and isinstance(current_position["entry_timestamp"], pd.Timestamp) else 0.0,
                    "mae": mae,
                    "mfe": mfe,
                    "is_partial": False,
                }

                trades.append(trade)
                current_position = None

            elif event_type == EventType.PARTIAL_EXIT.value:
                # Partial exit - reduce position size
                if current_position is None:
                    logger.warning(f"Partial exit event at {event['timestamp']} but no open position")
                    continue

                # Reduce position size
                exit_quantity = self._get_event_value(event, "quantity", 0.0)
                if current_position["side"] == "LONG":
                    current_position["size"] -= exit_quantity
                else:  # SHORT
                    current_position["size"] += exit_quantity  # Reduce short size

                # Create partial trade record
                exit_price = event.get("price", 0.0)
                exit_timestamp = event["timestamp"]
                reason = self._get_event_value(event, "reason", "partial_exit")

                # Calculate P&L for partial exit
                pnl = self._calculate_pnl(
                    current_position["side"],
                    current_position["entry_price"],
                    exit_price,
                    exit_quantity,
                )

                mae, mfe = self._compute_mae_mfe(
                    events_df=events_df,
                    entry_timestamp=current_position["entry_timestamp"],
                    exit_timestamp=exit_timestamp,
                    side=current_position["side"],
                    entry_price=current_position["entry_price"],
                )

                trade = {
                    "trade_id": len(trades) + 1,
                    "entry_timestamp": current_position["entry_timestamp"],
                    "exit_timestamp": exit_timestamp,
                    "entry_price": current_position["entry_price"],
                    "exit_price": exit_price,
                    "size": exit_quantity,
                    "side": current_position["side"],
                    "pnl": pnl,
                    "pnl_pct": (pnl / (current_position["entry_price"] * abs(exit_quantity))) * 100 if current_position["entry_price"] > 0 else 0.0,
                    "reason": reason,
                    "exit_reason": reason,
                    "duration_seconds": (exit_timestamp - current_position["entry_timestamp"]).total_seconds() if isinstance(exit_timestamp, pd.Timestamp) and isinstance(current_position["entry_timestamp"], pd.Timestamp) else 0.0,
                    "mae": mae,
                    "mfe": mfe,
                    "is_partial": True,
                }

                trades.append(trade)

        # Close any remaining open position at end
        if current_position is not None:
            logger.warning("Simulation ended with open position. Creating final trade.")
            last_timestamp = events_df.iloc[-1]["timestamp"]
            last_price = events_df[events_df["event_type"] == EventType.FILL.value].iloc[-1].get("price", current_position["entry_price"]) if len(events_df[events_df["event_type"] == EventType.FILL.value]) > 0 else current_position["entry_price"]
            mae, mfe = self._compute_mae_mfe(
                events_df=events_df,
                entry_timestamp=current_position["entry_timestamp"],
                exit_timestamp=last_timestamp,
                side=current_position["side"],
                entry_price=current_position["entry_price"],
            )
            trades.append(
                self._create_trade_from_position(
                    current_position,
                    trade_id=len(trades) + 1,
                    exit_timestamp=last_timestamp,
                    exit_price=last_price,
                    exit_reason="simulation_end",
                    mae=mae,
                    mfe=mfe,
                )
            )

        if not trades:
            return self._empty_trades_df()

        trades_df = pd.DataFrame(trades)
        return trades_df

    def _create_trade_from_position(
        self,
        position: dict[str, Any],
        trade_id: int,
        exit_timestamp: pd.Timestamp,
        exit_price: float,
        exit_reason: str,
        mae: Optional[float],
        mfe: Optional[float],
    ) -> dict[str, Any]:
        """Create trade record from position.

        Args:
            position: Current position dict
            exit_timestamp: Exit timestamp
            exit_price: Exit price

        Returns:
            Trade record dict
        """
        # Calculate P&L
        pnl = self._calculate_pnl(
            position["side"],
            position["entry_price"],
            exit_price,
            position["size"],
        )

        return {
            "trade_id": trade_id,
            "entry_timestamp": position["entry_timestamp"],
            "exit_timestamp": exit_timestamp,
            "entry_price": position["entry_price"],
            "exit_price": exit_price,
            "size": position["size"],
            "side": position["side"],
            "pnl": pnl,
            "pnl_pct": (pnl / (position["entry_price"] * abs(position["size"]))) * 100 if position["entry_price"] > 0 else 0.0,
            "reason": exit_reason,
            "exit_reason": exit_reason,
            "duration_seconds": (exit_timestamp - position["entry_timestamp"]).total_seconds() if isinstance(exit_timestamp, pd.Timestamp) and isinstance(position["entry_timestamp"], pd.Timestamp) else 0.0,
            "mae": mae,
            "mfe": mfe,
            "is_partial": False,
        }

    def _empty_trades_df(self) -> pd.DataFrame:
        """Create empty trades DataFrame with schema.

        Returns:
            Empty DataFrame with trade schema
        """
        return pd.DataFrame(
            columns=[
                "trade_id",
                "entry_timestamp",
                "exit_timestamp",
                "entry_price",
                "exit_price",
                "size",
                "side",
                "pnl",
                "pnl_pct",
                "reason",
                "exit_reason",
                "duration_seconds",
                "mae",
                "mfe",
                "is_partial",
            ]
        )

    def save_trades(
        self,
        trades_df: pd.DataFrame,
        output_path: Path,
        metadata: Optional[dict[str, Any]] = None,
    ) -> str:
        """Save trades to Parquet file with fingerprint.

        Args:
            trades_df: DataFrame with trades
            output_path: Path to output Parquet file
            metadata: Additional metadata to include

        Returns:
            SHA256 fingerprint of the file
        """
        import hashlib

        # Create metadata
        file_metadata = {
            "schema_version": self.SCHEMA_VERSION,
            "trade_count": str(len(trades_df)),
            "created_at": pd.Timestamp.now(tz="UTC").isoformat(),
            **(metadata or {}),
        }

        # Convert to PyArrow table
        table = pa.Table.from_pandas(trades_df)

        # Add metadata
        existing_metadata = table.schema.metadata or {}
        for key, value in file_metadata.items():
            existing_metadata[key.encode("utf-8")] = str(value).encode("utf-8")
        table = table.replace_schema_metadata(existing_metadata)

        # Write to Parquet
        output_path.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(table, output_path, compression="snappy")

        # Calculate fingerprint
        sha256 = hashlib.sha256()
        with open(output_path, "rb") as f:
            while chunk := f.read(8192):
                sha256.update(chunk)
        fingerprint = sha256.hexdigest()

        logger.info(f"Saved {len(trades_df)} trades to {output_path} (fingerprint: {fingerprint[:16]}...)")

        return fingerprint

    @staticmethod
    def _get_event_value(event: pd.Series, key: str, default: Any) -> Any:
        """Get event value from top-level or nested params."""
        if key in event and pd.notna(event.get(key)):
            return event.get(key)
        params = event.get("params")
        if isinstance(params, dict) and key in params:
            return params.get(key)
        return default

    @staticmethod
    def _calculate_pnl(side: str, entry_price: float, exit_price: float, size: float) -> float:
        """Calculate P&L for a trade or partial exit."""
        if side == "SHORT":
            return (entry_price - exit_price) * abs(size)
        return (exit_price - entry_price) * size

    @staticmethod
    def _compute_mae_mfe(
        events_df: pd.DataFrame,
        entry_timestamp: pd.Timestamp,
        exit_timestamp: pd.Timestamp,
        side: str,
        entry_price: float,
    ) -> tuple[Optional[float], Optional[float]]:
        """Compute MAE/MFE using event prices within the trade window."""
        if events_df.empty or "timestamp" not in events_df.columns or "price" not in events_df.columns:
            return None, None

        window = events_df[
            (events_df["timestamp"] >= entry_timestamp)
            & (events_df["timestamp"] <= exit_timestamp)
        ]
        prices = window["price"].dropna()
        if prices.empty:
            return None, None

        min_price = prices.min()
        max_price = prices.max()

        if side == "SHORT":
            mae = entry_price - max_price
            mfe = entry_price - min_price
        else:
            mae = min_price - entry_price
            mfe = max_price - entry_price

        return float(mae), float(mfe)

    @classmethod
    def from_ledger(cls, ledger: EventLedger) -> pd.DataFrame:
        """Derive trades from EventLedger.

        Args:
            ledger: EventLedger instance

        Returns:
            DataFrame with trades
        """
        deriver = cls()
        events_df = ledger.to_dataframe()
        return deriver.derive_trades(events_df)

    @classmethod
    def from_events_file(cls, events_path: Path) -> pd.DataFrame:
        """Derive trades from events.parquet file.

        Args:
            events_path: Path to events.parquet file

        Returns:
            DataFrame with trades
        """
        deriver = cls()
        events_df = pd.read_parquet(events_path)
        return deriver.derive_trades(events_df)
