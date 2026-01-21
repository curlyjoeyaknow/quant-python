"""Explicit floating point rounding rules for determinism.

This module provides utilities for deterministic floating point operations
to ensure byte-identical results across runs.

All floating point operations should use these utilities to maintain determinism.
"""

import decimal
from typing import Optional

# Default rounding precision (matches PRD requirement)
DEFAULT_PRECISION = 9  # 1e-9 tolerance for floating point differences


def round_price(price: float, precision: int = 8) -> float:
    """Round price to specified decimal places (deterministic).
    
    Prices are typically rounded to 8 decimal places for cryptocurrencies.
    
    Args:
        price: Price to round
        precision: Number of decimal places (default: 8)
        
    Returns:
        Rounded price
        
    Example:
        >>> round_price(123.456789012345, precision=8)
        123.45678901
    """
    return float(decimal.Decimal(str(price)).quantize(
        decimal.Decimal(10) ** -precision,
        rounding=decimal.ROUND_HALF_UP
    ))


def round_quantity(quantity: float, precision: int = 8) -> float:
    """Round quantity to specified decimal places (deterministic).
    
    Quantities are typically rounded to 8 decimal places for cryptocurrencies.
    
    Args:
        quantity: Quantity to round
        precision: Number of decimal places (default: 8)
        
    Returns:
        Rounded quantity
    """
    return float(decimal.Decimal(str(quantity)).quantize(
        decimal.Decimal(10) ** -precision,
        rounding=decimal.ROUND_HALF_UP
    ))


def round_metric(metric: float, precision: int = DEFAULT_PRECISION) -> float:
    """Round metric to specified decimal places (deterministic).
    
    Metrics (P&L, returns, etc.) are rounded to DEFAULT_PRECISION (9) places
    to match PRD tolerance requirements.
    
    Args:
        metric: Metric value to round
        precision: Number of decimal places (default: DEFAULT_PRECISION)
        
    Returns:
        Rounded metric
    """
    return float(decimal.Decimal(str(metric)).quantize(
        decimal.Decimal(10) ** -precision,
        rounding=decimal.ROUND_HALF_UP
    ))


def round_pnl(pnl: float, precision: int = 6) -> float:
    """Round P&L to specified decimal places (deterministic).
    
    P&L values are typically rounded to 6 decimal places.
    
    Args:
        pnl: P&L value to round
        precision: Number of decimal places (default: 6)
        
    Returns:
        Rounded P&L
    """
    return float(decimal.Decimal(str(pnl)).quantize(
        decimal.Decimal(10) ** -precision,
        rounding=decimal.ROUND_HALF_UP
    ))


def round_percentage(percentage: float, precision: int = 4) -> float:
    """Round percentage to specified decimal places (deterministic).
    
    Percentages (returns, ratios, etc.) are typically rounded to 4 decimal places.
    
    Args:
        percentage: Percentage value to round
        precision: Number of decimal places (default: 4)
        
    Returns:
        Rounded percentage
    """
    return float(decimal.Decimal(str(percentage)).quantize(
        decimal.Decimal(10) ** -precision,
        rounding=decimal.ROUND_HALF_UP
    ))


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Safely divide two floats with deterministic rounding.
    
    Args:
        numerator: Numerator
        denominator: Denominator
        default: Value to return if denominator is zero (default: 0.0)
        
    Returns:
        Rounded result of division
    """
    if denominator == 0.0:
        return default
    
    result = numerator / denominator
    return round_metric(result)


def compare_floats(a: float, b: float, tolerance: float = 1e-9) -> bool:
    """Compare two floats within tolerance (deterministic).
    
    Used for byte-identical reproducibility checks.
    
    Args:
        a: First float
        b: Second float
        tolerance: Tolerance for comparison (default: 1e-9, matches PRD)
        
    Returns:
        True if floats are within tolerance
    """
    return abs(a - b) < tolerance

