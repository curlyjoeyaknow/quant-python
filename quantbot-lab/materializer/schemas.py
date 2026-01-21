"""Parquet schema definitions for materialized data.

This module defines explicit Parquet schemas for:
- alerts.parquet
- ohlcv.parquet

Schemas are versioned for backward compatibility.
"""

from typing import Dict

import pyarrow as pa

# Schema versions
ALERTS_SCHEMA_VERSION = "1.0"
OHLCV_SCHEMA_VERSION = "1.0"
EVENTS_SCHEMA_VERSION = "1.0"
TRADES_SCHEMA_VERSION = "1.0"
SIGNALS_SCHEMA_VERSION = "1.0"
FEATURES_SCHEMA_VERSION = "1.0"


def get_alerts_schema() -> pa.Schema:
    """Get Parquet schema for alerts.parquet.

    Returns:
        PyArrow schema for alerts table
    """
    return pa.schema(
        [
            pa.field("id", pa.string(), nullable=False),
            pa.field("caller_name", pa.string(), nullable=False),
            pa.field("mint", pa.string(), nullable=False),
            pa.field("alert_timestamp", pa.timestamp("us", tz="UTC"), nullable=False),
            pa.field("side", pa.string(), nullable=False),  # 'buy' or 'sell'
            pa.field("raw_payload", pa.map_(pa.string(), pa.string()), nullable=True),
        ],
        metadata={
            "schema_version": ALERTS_SCHEMA_VERSION,
            "description": "Alert records from callers",
        },
    )


def get_ohlcv_schema() -> pa.Schema:
    """Get Parquet schema for ohlcv.parquet.

    Returns:
        PyArrow schema for OHLCV candles table
    """
    return pa.schema(
        [
            pa.field("timestamp", pa.timestamp("us", tz="UTC"), nullable=False),
            pa.field("mint", pa.string(), nullable=False),
            pa.field("open", pa.float64(), nullable=False),
            pa.field("high", pa.float64(), nullable=False),
            pa.field("low", pa.float64(), nullable=False),
            pa.field("close", pa.float64(), nullable=False),
            pa.field("volume", pa.float64(), nullable=False),
            pa.field("interval", pa.string(), nullable=False),  # '1m', '5m', '1h', etc.
        ],
        metadata={
            "schema_version": OHLCV_SCHEMA_VERSION,
            "description": "OHLCV candle data",
        },
    )


def get_schema_version(schema: pa.Schema) -> str:
    """Get schema version from PyArrow schema metadata.

    Args:
        schema: PyArrow schema

    Returns:
        Schema version string
    """
    metadata = schema.metadata or {}
    return metadata.get(b"schema_version", b"unknown").decode("utf-8")


def validate_schema_compatibility(expected: pa.Schema, actual: pa.Schema) -> bool:
    """Validate that actual schema is compatible with expected schema.

    Args:
        expected: Expected schema
        actual: Actual schema to validate

    Returns:
        True if compatible, False otherwise
    """
    # Check version match
    expected_version = get_schema_version(expected)
    actual_version = get_schema_version(actual)

    if expected_version != actual_version:
        return False

    # Check field names match
    expected_fields = {f.name for f in expected}
    actual_fields = {f.name for f in actual}

    if expected_fields != actual_fields:
        return False

    # Check field types match (allowing some flexibility for nullable)
    for expected_field in expected:
        actual_field = actual.field(expected_field.name)
        if actual_field is None:
            return False
        # Type must match, but nullable can be more permissive (expected nullable=True allows actual nullable=False)
        if expected_field.type != actual_field.type:
            return False
        # If expected is nullable=False, actual must also be nullable=False
        if not expected_field.nullable and actual_field.nullable:
            return False

    return True


def get_events_schema() -> pa.Schema:
    """Get Parquet schema for events.parquet.

    Returns:
        PyArrow schema for events table
    """
    return pa.schema(
        [
            pa.field("timestamp", pa.timestamp("us", tz="UTC"), nullable=False),
            pa.field("event_type", pa.string(), nullable=False),
            pa.field("price", pa.float64(), nullable=True),
            pa.field("quantity", pa.float64(), nullable=True),
            pa.field("side", pa.string(), nullable=True),
            pa.field("params", pa.string(), nullable=True),  # JSON-encoded parameters
        ],
        metadata={
            "schema_version": EVENTS_SCHEMA_VERSION,
            "description": "Simulation events (fills, stops, signals)",
        },
    )


def get_trades_schema() -> pa.Schema:
    """Get Parquet schema for trades.parquet.

    Returns:
        PyArrow schema for trades table
    """
    return pa.schema(
        [
            pa.field("trade_id", pa.int64(), nullable=False),
            pa.field("entry_timestamp", pa.timestamp("us", tz="UTC"), nullable=False),
            pa.field("exit_timestamp", pa.timestamp("us", tz="UTC"), nullable=False),
            pa.field("entry_price", pa.float64(), nullable=False),
            pa.field("exit_price", pa.float64(), nullable=False),
            pa.field("size", pa.float64(), nullable=False),
            pa.field("side", pa.string(), nullable=False),  # 'LONG' or 'SHORT'
            pa.field("pnl", pa.float64(), nullable=False),
            pa.field("pnl_pct", pa.float64(), nullable=False),
            pa.field("reason", pa.string(), nullable=True),
            pa.field("duration_seconds", pa.float64(), nullable=True),
            pa.field("is_partial", pa.bool_(), nullable=True),
            pa.field("mae", pa.float64(), nullable=True),  # Maximum Adverse Excursion
            pa.field("mfe", pa.float64(), nullable=True),  # Maximum Favorable Excursion
        ],
        metadata={
            "schema_version": TRADES_SCHEMA_VERSION,
            "description": "Derived trades from events",
        },
    )


def get_signals_schema() -> pa.Schema:
    """Get Parquet schema for signals.parquet.

    Returns:
        PyArrow schema for signals table
    """
    return pa.schema(
        [
            pa.field("timestamp", pa.timestamp("us", tz="UTC"), nullable=False),
            pa.field("signal_type", pa.string(), nullable=False),
            pa.field("signal_value", pa.float64(), nullable=True),
            pa.field("plugin_name", pa.string(), nullable=False),
            pa.field("params", pa.string(), nullable=True),  # JSON-encoded parameters
        ],
        metadata={
            "schema_version": SIGNALS_SCHEMA_VERSION,
            "description": "Generated trading signals",
        },
    )


def get_features_schema() -> pa.Schema:
    """Get Parquet schema for features.parquet.

    Note: This is a minimal schema. Feature columns are dynamic
    based on the plugins used.

    Returns:
        PyArrow schema for features table (minimal)
    """
    return pa.schema(
        [
            pa.field("timestamp", pa.timestamp("us", tz="UTC"), nullable=False),
            # Additional feature columns are dynamically added by plugins
        ],
        metadata={
            "schema_version": FEATURES_SCHEMA_VERSION,
            "description": "Computed features (dynamic columns)",
        },
    )


# Schema registry for future schema migrations
SCHEMA_REGISTRY: Dict[str, Dict[str, pa.Schema]] = {
    "alerts": {
        "1.0": get_alerts_schema(),
    },
    "ohlcv": {
        "1.0": get_ohlcv_schema(),
    },
    "events": {
        "1.0": get_events_schema(),
    },
    "trades": {
        "1.0": get_trades_schema(),
    },
    "signals": {
        "1.0": get_signals_schema(),
    },
    "features": {
        "1.0": get_features_schema(),
    },
}


def get_schema_by_version(table_name: str, version: str) -> pa.Schema:
    """Get schema by table name and version.

    Args:
        table_name: Table name ('alerts' or 'ohlcv')
        version: Schema version

    Returns:
        PyArrow schema

    Raises:
        ValueError: If table_name or version not found
    """
    if table_name not in SCHEMA_REGISTRY:
        raise ValueError(f"Unknown table name: {table_name}")
    if version not in SCHEMA_REGISTRY[table_name]:
        raise ValueError(f"Unknown schema version for {table_name}: {version}")
    return SCHEMA_REGISTRY[table_name][version]

