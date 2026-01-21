"""Event ledger system for simulator.

This module manages the event ledger (events.parquet) which is the source of truth
for all simulation events (fills, stops, signals, position updates).
"""

import hashlib
import logging
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

logger = logging.getLogger(__name__)


class EventType(Enum):
    """Enumeration of event types in the ledger."""

    # Trade events
    FILL = "FILL"  # Order filled
    PARTIAL_EXIT = "PARTIAL_EXIT"  # Partial position exit
    
    # Stop events
    STOP_CHANGE = "STOP_CHANGE"  # Stop price changed
    STOP_HIT = "STOP_HIT"  # Stop was hit
    
    # Position events
    POSITION_ENTER = "POSITION_ENTER"  # Entered position
    POSITION_EXIT = "POSITION_EXIT"  # Exited position
    POSITION_UPDATE = "POSITION_UPDATE"  # Position state updated
    
    # Signal events
    SIGNAL_FIRED = "SIGNAL_FIRED"  # Signal was generated
    
    # Re-entry events
    REENTRY_ARMED = "REENTRY_ARMED"  # Re-entry armed
    REENTRY_EXECUTE = "REENTRY_EXECUTE"  # Re-entry executed


class EventLedger:
    """Event ledger for recording all simulation events.

    The event ledger is the source of truth for the simulation.
    All events are recorded chronologically and written to events.parquet.
    
    Features:
    - Immutable event log
    - SHA256 fingerprint for reproducibility
    - Parquet storage for efficiency
    - Schema versioning
    """

    SCHEMA_VERSION = "1.0.0"

    def __init__(self):
        """Initialize event ledger."""
        self.events: List[Dict[str, Any]] = []
        self._event_count = 0
        self._seen_keys: set[str] = set()  # Track seen signal_keys for deduplication

    def record_fill(
        self,
        timestamp: pd.Timestamp,
        side: str,
        quantity: float,
        price: float,
        params: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Record a fill event.

        Args:
            timestamp: Event timestamp
            side: "BUY" or "SELL"
            quantity: Quantity filled
            price: Fill price
            params: Additional parameters
        """
        self._add_event(
            event_type=EventType.FILL,
            timestamp=timestamp,
            price=price,
            quantity=quantity,
            params={"side": side, **(params or {})},
        )

    def record_stop_change(
        self,
        timestamp: pd.Timestamp,
        stop_price: float,
        reason: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Record a stop change event.

        Args:
            timestamp: Event timestamp
            stop_price: New stop price
            reason: Reason for stop change
            params: Additional parameters
        """
        self._add_event(
            event_type=EventType.STOP_CHANGE,
            timestamp=timestamp,
            price=stop_price,
            params={"reason": reason, **(params or {})},
        )

    def record_stop_hit(
        self,
        timestamp: pd.Timestamp,
        stop_type: str,
        stop_price: float,
        params: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Record a stop hit event.

        Args:
            timestamp: Event timestamp
            stop_type: Type of stop ("stop_loss", "take_profit", "trailing_stop")
            stop_price: Stop price that was hit
            params: Additional parameters
        """
        self._add_event(
            event_type=EventType.STOP_HIT,
            timestamp=timestamp,
            price=stop_price,
            params={"stop_type": stop_type, **(params or {})},
        )

    def record_position_enter(
        self,
        timestamp: pd.Timestamp,
        side: str,
        size: float,
        entry_price: float,
        params: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Record position entry event.

        Args:
            timestamp: Event timestamp
            side: "LONG" or "SHORT"
            size: Position size
            entry_price: Entry price
            params: Additional parameters
        """
        self._add_event(
            event_type=EventType.POSITION_ENTER,
            timestamp=timestamp,
            price=entry_price,
            quantity=size,
            params={"side": side, **(params or {})},
        )

    def record_position_exit(
        self,
        timestamp: pd.Timestamp,
        exit_price: float,
        pnl: float,
        reason: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Record position exit event.

        Args:
            timestamp: Event timestamp
            exit_price: Exit price
            pnl: Realized P&L
            reason: Exit reason
            params: Additional parameters
        """
        self._add_event(
            event_type=EventType.POSITION_EXIT,
            timestamp=timestamp,
            price=exit_price,
            params={"pnl": pnl, "reason": reason, **(params or {})},
        )

    def record_signal(
        self,
        timestamp: pd.Timestamp,
        signal_type: str,
        signal_params: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Record signal fired event.

        Args:
            timestamp: Event timestamp
            signal_type: Type of signal
            signal_params: Signal parameters (should include 'mint' for signal_key generation)
        """
        signal_params = signal_params or {}
        mint = signal_params.get("mint", "")
        
        # Generate signal_key for deduplication: (timestamp, mint, signal_type)
        signal_key = self._generate_signal_key(timestamp, mint, signal_type)
        
        # Check if this signal_key was already seen (idempotency)
        if signal_key in self._seen_keys:
            logger.debug(f"Skipping duplicate signal: {signal_key}")
            return
        
        # Mark as seen
        self._seen_keys.add(signal_key)
        
        self._add_event(
            event_type=EventType.SIGNAL_FIRED,
            timestamp=timestamp,
            params={"signal_type": signal_type, "signal_key": signal_key, **(signal_params)},
        )

    def record_partial_exit(
        self,
        timestamp: pd.Timestamp,
        quantity: float,
        price: float,
        reason: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Record partial exit event.

        Args:
            timestamp: Event timestamp
            quantity: Quantity exited
            price: Exit price
            reason: Exit reason
            params: Additional parameters
        """
        self._add_event(
            event_type=EventType.PARTIAL_EXIT,
            timestamp=timestamp,
            price=price,
            quantity=quantity,
            params={"reason": reason, **(params or {})},
        )

    def record_position_update(
        self,
        timestamp: pd.Timestamp,
        update_data: Dict[str, Any],
    ) -> None:
        """Record position update event.

        Args:
            timestamp: Event timestamp
            update_data: Position update data (e.g., unrealized_pnl, current_price)
        """
        self._add_event(
            event_type=EventType.POSITION_UPDATE,
            timestamp=timestamp,
            params=update_data,
        )

    def record_reentry_armed(
        self,
        timestamp: pd.Timestamp,
        mint: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Record reentry armed event.

        Args:
            timestamp: Event timestamp
            mint: Token mint address
            params: Additional parameters
        """
        self._add_event(
            event_type=EventType.REENTRY_ARMED,
            timestamp=timestamp,
            params={"mint": mint, **(params or {})},
        )

    def record_reentry_execute(
        self,
        timestamp: pd.Timestamp,
        side: str,
        quantity: float,
        price: float,
        params: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Record reentry execute event.

        Args:
            timestamp: Event timestamp
            side: "BUY" or "SELL"
            quantity: Quantity executed
            price: Execution price
            params: Additional parameters
        """
        self._add_event(
            event_type=EventType.REENTRY_EXECUTE,
            timestamp=timestamp,
            price=price,
            quantity=quantity,
            params={"side": side, **(params or {})},
        )

    def _generate_signal_key(self, timestamp: pd.Timestamp, mint: str, signal_type: str) -> str:
        """Generate signal_key for deduplication.
        
        signal_key = (timestamp, mint, signal_type) encoded as string.
        This ensures idempotency: same inputs produce same key.
        
        Args:
            timestamp: Event timestamp
            mint: Token mint address
            signal_type: Signal type
            
        Returns:
            String representation of signal key
        """
        # Use ISO format for timestamp to ensure deterministic string representation
        timestamp_str = pd.Timestamp(timestamp).isoformat() if isinstance(timestamp, pd.Timestamp) else str(timestamp)
        return f"{timestamp_str}|{mint}|{signal_type}"
    
    def _add_event(
        self,
        event_type: EventType,
        timestamp: pd.Timestamp,
        price: Optional[float] = None,
        quantity: Optional[float] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Add event to ledger.

        Args:
            event_type: Type of event
            timestamp: Event timestamp
            price: Price (if applicable)
            quantity: Quantity (if applicable)
            params: Additional parameters
        """
        self._event_count += 1
        
        event = {
            "event_id": self._event_count,
            "event_type": event_type.value,
            "timestamp": timestamp,
            "price": price,
            "quantity": quantity,
            **(params or {}),
        }
        
        self.events.append(event)
        logger.debug(f"Recorded event #{self._event_count}: {event_type.value}")

    def to_dataframe(self) -> pd.DataFrame:
        """Convert events to DataFrame.

        Returns:
            DataFrame with all events
        """
        if not self.events:
            # Return empty DataFrame with schema
            return pd.DataFrame(
                columns=[
                    "event_id",
                    "event_type",
                    "timestamp",
                    "price",
                    "quantity",
                ]
            )
        
        df = pd.DataFrame(self.events)
        
        # Ensure timestamp is datetime
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"])
        
        # Sort by timestamp
        df = df.sort_values("timestamp").reset_index(drop=True)
        
        return df

    def write_to_parquet(self, output_path: Path) -> Dict[str, Any]:
        """Write events to Parquet file.

        Args:
            output_path: Path to output Parquet file

        Returns:
            Dictionary with metadata including fingerprint, row_count, and schema_version
        """
        fingerprint = self.save(output_path)
        df = self.to_dataframe()
        
        return {
            "fingerprint": fingerprint,
            "row_count": len(df),
            "schema_version": self.SCHEMA_VERSION,
        }

    def save(self, output_path: Path, metadata: Optional[Dict[str, Any]] = None) -> str:
        """Save events to Parquet file with fingerprint.

        Args:
            output_path: Path to output Parquet file
            metadata: Additional metadata to include

        Returns:
            SHA256 fingerprint of the file
        """
        df = self.to_dataframe()
        
        # Create metadata
        file_metadata = {
            "schema_version": self.SCHEMA_VERSION,
            "event_count": str(len(df)),
            "created_at": pd.Timestamp.now(tz="UTC").isoformat(),
            **(metadata or {}),
        }
        
        # Convert to PyArrow table with metadata
        table = pa.Table.from_pandas(df)
        
        # Add metadata to schema
        existing_metadata = table.schema.metadata or {}
        # Sort file_metadata items for deterministic ordering
        combined_metadata = {**existing_metadata, **{k.encode(): v.encode() for k, v in sorted(file_metadata.items())}}
        table = table.replace_schema_metadata(combined_metadata)
        
        # Write to Parquet
        output_path.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(
            table,
            output_path,
            compression="snappy",
        )
        
        # Calculate fingerprint
        fingerprint = self._calculate_fingerprint(output_path)
        
        logger.info(
            f"Saved {len(df)} events to {output_path} (fingerprint: {fingerprint[:16]}...)"
        )
        
        return fingerprint

    def _calculate_fingerprint(self, file_path: Path) -> str:
        """Calculate SHA256 fingerprint of Parquet file.

        Args:
            file_path: Path to Parquet file

        Returns:
            SHA256 fingerprint (hex string)
        """
        sha256 = hashlib.sha256()
        
        with open(file_path, "rb") as f:
            while chunk := f.read(8192):
                sha256.update(chunk)
        
        return sha256.hexdigest()

    @classmethod
    def load(cls, file_path: Path) -> "EventLedger":
        """Load events from Parquet file.

        Args:
            file_path: Path to Parquet file

        Returns:
            EventLedger instance with loaded events
        """
        df = pd.read_parquet(file_path)
        
        ledger = cls()
        ledger.events = df.to_dict("records")
        ledger._event_count = len(ledger.events)
        
        logger.info(f"Loaded {len(ledger.events)} events from {file_path}")
        
        return ledger

    def get_event_count(self) -> int:
        """Get total event count.

        Returns:
            Number of events in ledger
        """
        return len(self.events)

    def get_events_count(self) -> int:
        """Get total event count (alias for get_event_count).

        Returns:
            Number of events in ledger
        """
        return len(self.events)

    def clear(self) -> None:
        """Clear all events from the ledger."""
        self.events.clear()
        self._event_count = 0

    def get_events_by_type(self, event_type: EventType) -> List[Dict[str, Any]]:
        """Get events of specific type.

        Args:
            event_type: Event type to filter

        Returns:
            List of events matching type
        """
        return [e for e in self.events if e["event_type"] == event_type.value]

    def __repr__(self) -> str:
        """String representation of ledger."""
        return f"EventLedger(events={len(self.events)})"
