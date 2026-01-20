"""Deterministic test data generators.

All generators use seeded random number generation to ensure
deterministic test data. This is critical for golden tests and
reproducibility.
"""

import random
from datetime import datetime, timedelta
from typing import List, Optional
from uuid import UUID

from contracts.schemas import (
    Alert,
    Candle,
    DataConfig,
    FillEvent,
    RunMeta,
    RunSpec,
    SignalFireEvent,
    TimeRange,
    Universe,
)


# Global test seed for deterministic generation
_TEST_SEED: Optional[int] = None
_rng: random.Random = random.Random()


def set_test_seed(seed: int) -> None:
    """Set the global test seed for deterministic generation."""
    global _TEST_SEED, _rng
    _TEST_SEED = seed
    _rng = random.Random(seed)


def get_rng() -> random.Random:
    """Get the seeded random number generator."""
    if _TEST_SEED is None:
        set_test_seed(42)  # Default seed
    return _rng


def generate_alerts(
    count: int,
    caller_name: str = "test_caller",
    start_date: Optional[datetime] = None,
    seed: Optional[int] = None,
) -> List[Alert]:
    """Generate deterministic alerts.

    Args:
        count: Number of alerts to generate
        caller_name: Caller name for alerts
        start_date: Start date for alert timestamps (default: now - 30 days)
        seed: Optional seed override (uses global seed if None)

    Returns:
        List of Alert objects
    """
    rng = random.Random(seed) if seed is not None else get_rng()

    if start_date is None:
        # Use fixed base date for determinism (not datetime.utcnow())
        start_date = datetime(2024, 1, 1, tzinfo=None)

    alerts = []
    for i in range(count):
        # Deterministic mint address based on index
        mint = f"Token{'A' * (i % 5)}{i:040d}"

        # Deterministic timestamp (spread over time range, rounded to seconds)
        days_offset = rng.uniform(0, 30)
        timestamp = start_date + timedelta(days=days_offset)
        # Round to seconds for determinism (remove microseconds)
        timestamp = timestamp.replace(microsecond=0)

        # Deterministic side (alternating pattern)
        side = "buy" if i % 2 == 0 else "sell"

        alert = Alert(
            id=f"alert-{i:06d}",
            caller_name=caller_name,
            mint=mint,
            alert_timestamp=timestamp,
            side=side,
            raw_payload={"test": True, "index": i},
        )
        alerts.append(alert)

    return alerts


def generate_candles(
    token_mint: str,
    days: int = 30,
    interval: str = "5m",
    start_date: Optional[datetime] = None,
    seed: Optional[int] = None,
) -> List[Candle]:
    """Generate deterministic candles for a token.

    Args:
        token_mint: Token mint address
        days: Number of days of candles
        interval: Candle interval (e.g., '5m', '1h')
        start_date: Start date (default: now - days)
        seed: Optional seed override

    Returns:
        List of Candle objects
    """
    rng = random.Random(seed) if seed is not None else get_rng()

    if start_date is None:
        # Use fixed base date for determinism (not datetime.utcnow())
        start_date = datetime(2024, 1, 1, tzinfo=None)

    # Parse interval to minutes
    interval_minutes = {
        "1m": 1,
        "5m": 5,
        "15m": 15,
        "1h": 60,
        "4h": 240,
        "1d": 1440,
    }.get(interval, 5)

    candles_per_day = 1440 // interval_minutes
    total_candles = days * candles_per_day

    candles = []
    base_price = 100.0  # Starting price

    for i in range(total_candles):
        # Deterministic price movement (random walk)
        price_change = rng.uniform(-0.02, 0.02)  # ±2% per candle
        base_price *= 1 + price_change

        # OHLC generation
        open_price = base_price
        high_price = open_price * rng.uniform(1.0, 1.01)
        low_price = open_price * rng.uniform(0.99, 1.0)
        close_price = rng.uniform(low_price, high_price)

        # Deterministic volume
        volume = rng.uniform(1000, 10000)

        # Timestamp (rounded to seconds for determinism)
        minutes_offset = i * interval_minutes
        timestamp = start_date + timedelta(minutes=minutes_offset)
        timestamp = timestamp.replace(microsecond=0)

        candle = Candle(
            timestamp=timestamp,
            open=open_price,
            high=high_price,
            low=low_price,
            close=close_price,
            volume=volume,
            interval=interval,
            mint=token_mint,
        )
        candles.append(candle)

        # Update base price for next candle
        base_price = close_price

    return candles


def generate_runspec(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    seed: Optional[int] = None,
    engine_version: str = "0.1.0",
) -> RunSpec:
    """Generate a deterministic RunSpec.

    Args:
        start_date: Start date (default: 30 days ago)
        end_date: End date (default: now)
        seed: Optional seed override
        engine_version: Engine version string

    Returns:
        RunSpec object
    """
    if start_date is None:
        start_date = datetime(2024, 1, 1)  # Fixed date for determinism
    if end_date is None:
        end_date = datetime(2024, 1, 31)  # Fixed date for determinism

    run_meta = RunMeta(
        run_id=UUID(int=seed if seed is not None else 42),
        created_at=datetime(2024, 1, 1),  # Fixed timestamp for determinism
        engine_version=engine_version,
        seed=seed if seed is not None else 42,
    )

    universe = Universe(
        chains=["solana"],
        mints=None,  # All mints
        callers=None,  # All callers
    )

    time_range = TimeRange(start_ts=start_date, end_ts=end_date)

    data = DataConfig(candle_interval="5m", lookback_windows={})

    return RunSpec(
        run_meta=run_meta,
        universe=universe,
        time_range=time_range,
        data=data,
    )


def generate_fill_event(
    mint: str,
    timestamp: Optional[datetime] = None,
    side: str = "buy",
    price: Optional[float] = None,
    quantity: Optional[float] = None,
    seed: Optional[int] = None,
) -> FillEvent:
    """Generate a deterministic fill event.

    Args:
        mint: Token mint address
        timestamp: Event timestamp (default: now)
        side: Trade side ('buy' or 'sell')
        price: Fill price (default: random)
        quantity: Fill quantity (default: random)
        seed: Optional seed override

    Returns:
        FillEvent object
    """
    rng = random.Random(seed) if seed is not None else get_rng()

    if timestamp is None:
        timestamp = datetime(2024, 1, 1)  # Fixed timestamp for determinism
    if price is None:
        price = rng.uniform(50.0, 200.0)
    if quantity is None:
        quantity = rng.uniform(0.1, 10.0)

    return FillEvent(
        timestamp=timestamp,
        fill_price=price,
        fill_quantity=quantity,
        side=side,
        mint=mint,
    )


def generate_signal_event(
    mint: str,
    signal_type: str = "ENTER",
    timestamp: Optional[datetime] = None,
    seed: Optional[int] = None,
) -> SignalFireEvent:
    """Generate a deterministic signal event.

    Args:
        mint: Token mint address
        signal_type: Signal type (default: 'ENTER')
        timestamp: Event timestamp (default: fixed date)
        seed: Optional seed override

    Returns:
        SignalFireEvent object
    """
    if timestamp is None:
        timestamp = datetime(2024, 1, 1)  # Fixed timestamp for determinism

    return SignalFireEvent(
        timestamp=timestamp,
        signal_type=signal_type,
        mint=mint,
        parameters={},
    )


# Canonical fixtures (minimal, normal, maximal)
def get_canonical_minimal_alerts() -> List[Alert]:
    """Get minimal canonical alerts fixture."""
    set_test_seed(1)
    return generate_alerts(1, seed=1)


def get_canonical_normal_alerts() -> List[Alert]:
    """Get normal canonical alerts fixture."""
    set_test_seed(42)
    return generate_alerts(100, seed=42)


def get_canonical_maximal_alerts() -> List[Alert]:
    """Get maximal canonical alerts fixture."""
    set_test_seed(999)
    return generate_alerts(10000, seed=999)


def get_canonical_minimal_candles(token_mint: str) -> List[Candle]:
    """Get minimal canonical candles fixture."""
    set_test_seed(1)
    return generate_candles(token_mint, days=1, seed=1)


def get_canonical_normal_candles(token_mint: str) -> List[Candle]:
    """Get normal canonical candles fixture."""
    set_test_seed(42)
    return generate_candles(token_mint, days=30, seed=42)


def get_canonical_maximal_candles(token_mint: str) -> List[Candle]:
    """Get maximal canonical candles fixture."""
    set_test_seed(999)
    return generate_candles(token_mint, days=365, seed=999)

