"""Constraint definitions and validation for optimization.

This module provides constraint definitions, validation logic, and constraint
checking utilities for optimization workflows. Constraints ensure that
optimization candidates meet minimum requirements before being considered.
"""

import logging
from typing import Any, Dict, List, Optional

import pandas as pd

logger = logging.getLogger(__name__)


class Constraint:
    """Represents a single constraint with validation logic."""

    def __init__(
        self,
        name: str,
        constraint_type: str,
        value: Any,
        operator: str = ">=",
        description: Optional[str] = None,
    ):
        """Initialize Constraint.

        Args:
            name: Constraint name (e.g., "min_trades", "max_drawdown")
            constraint_type: Type of constraint ("min", "max", "range", "equals")
            value: Constraint value
            operator: Comparison operator (">=", "<=", "==", "!=", ">", "<")
            description: Optional description of the constraint
        """
        self.name = name
        self.constraint_type = constraint_type
        self.value = value
        self.operator = operator
        self.description = description or f"{name} {operator} {value}"

    def check(self, metric_value: Any) -> bool:
        """Check if metric value satisfies constraint.

        Args:
            metric_value: Value to check against constraint

        Returns:
            True if constraint is satisfied
        """
        if metric_value is None:
            return False

        try:
            if self.operator == ">=":
                return metric_value >= self.value
            elif self.operator == "<=":
                return metric_value <= self.value
            elif self.operator == "==":
                return metric_value == self.value
            elif self.operator == "!=":
                return metric_value != self.value
            elif self.operator == ">":
                return metric_value > self.value
            elif self.operator == "<":
                return metric_value < self.value
            else:
                logger.warning(f"Unknown operator: {self.operator}")
                return False
        except (TypeError, ValueError) as e:
            logger.warning(f"Error checking constraint {self.name}: {e}")
            return False

    def __repr__(self) -> str:
        """String representation."""
        return f"Constraint(name={self.name}, {self.operator} {self.value})"


class ConstraintSet:
    """Set of constraints for optimization validation."""

    def __init__(self, constraints: Optional[List[Constraint]] = None):
        """Initialize ConstraintSet.

        Args:
            constraints: Optional list of Constraint objects
        """
        self.constraints: List[Constraint] = constraints or []

    def add(self, constraint: Constraint) -> None:
        """Add a constraint to the set.

        Args:
            constraint: Constraint to add
        """
        self.constraints.append(constraint)

    def check_all(self, metrics: Dict[str, Any]) -> tuple[bool, List[str]]:
        """Check all constraints against metrics.

        Args:
            metrics: Dictionary of metric name → value

        Returns:
            Tuple of (all_passed, failed_constraints)
        """
        failed = []
        for constraint in self.constraints:
            metric_value = metrics.get(constraint.name)
            if not constraint.check(metric_value):
                failed.append(constraint.name)
                logger.debug(
                    f"Constraint failed: {constraint.name} = {metric_value}, "
                    f"required: {constraint.operator} {constraint.value}"
                )

        all_passed = len(failed) == 0
        return all_passed, failed

    def check_dataframe(self, results_df: pd.DataFrame) -> pd.Series:
        """Check constraints against DataFrame rows.

        Args:
            results_df: DataFrame with metrics (one row per candidate)

        Returns:
            Series of boolean values (True if all constraints passed)
        """
        if results_df.empty:
            return pd.Series([False] * len(results_df))

        passed = pd.Series([True] * len(results_df))

        for constraint in self.constraints:
            if constraint.name not in results_df.columns:
                logger.warning(f"Constraint metric {constraint.name} not in DataFrame")
                passed = pd.Series([False] * len(results_df))
                continue

            values = results_df[constraint.name]
            constraint_passed = self._apply_operator(values, constraint.operator, constraint.value)
            passed = passed & constraint_passed

        return passed

    def _apply_operator(
        self, values: pd.Series, operator: str, constraint_value: Any
    ) -> pd.Series:
        """Apply operator to Series values.

        Args:
            values: Series of values
            operator: Comparison operator
            constraint_value: Value to compare against

        Returns:
            Series of boolean values
        """
        if operator == ">=":
            return values >= constraint_value
        elif operator == "<=":
            return values <= constraint_value
        elif operator == "==":
            return values == constraint_value
        elif operator == "!=":
            return values != constraint_value
        elif operator == ">":
            return values > constraint_value
        elif operator == "<":
            return values < constraint_value
        else:
            logger.warning(f"Unknown operator: {operator}")
            return pd.Series([False] * len(values))

    def filter_dataframe(self, results_df: pd.DataFrame) -> pd.DataFrame:
        """Filter DataFrame to only rows that pass all constraints.

        Args:
            results_df: DataFrame with metrics

        Returns:
            Filtered DataFrame with only passing rows
        """
        passed = self.check_dataframe(results_df)
        return results_df[passed].copy()

    def get_constraint_dict(self) -> Dict[str, Any]:
        """Get constraints as dictionary for compatibility.

        Returns:
            Dictionary mapping constraint names to values
        """
        result = {}
        for constraint in self.constraints:
            # For compatibility, use constraint name and value
            # Note: This loses operator information, assumes >= for min, <= for max
            if constraint.constraint_type == "min":
                result[constraint.name] = constraint.value
            elif constraint.constraint_type == "max":
                result[constraint.name] = constraint.value
            else:
                result[constraint.name] = constraint.value
        return result

    def __repr__(self) -> str:
        """String representation."""
        return f"ConstraintSet({len(self.constraints)} constraints)"


def create_default_constraints(
    min_trades: int = 10,
    min_win_rate: float = 0.40,
    max_drawdown: float = 0.30,
    min_sharpe: Optional[float] = None,
) -> ConstraintSet:
    """Create default constraint set for optimization.

    Args:
        min_trades: Minimum number of trades required
        min_win_rate: Minimum win rate required (0-1)
        max_drawdown: Maximum drawdown allowed (0-1)
        min_sharpe: Optional minimum Sharpe ratio

    Returns:
        ConstraintSet with default constraints
    """
    constraints = ConstraintSet()

    constraints.add(
        Constraint(
            name="num_trades",
            constraint_type="min",
            value=min_trades,
            operator=">=",
            description=f"Minimum {min_trades} trades required",
        )
    )

    constraints.add(
        Constraint(
            name="win_rate",
            constraint_type="min",
            value=min_win_rate,
            operator=">=",
            description=f"Minimum win rate {min_win_rate:.1%} required",
        )
    )

    constraints.add(
        Constraint(
            name="max_drawdown",
            constraint_type="max",
            value=max_drawdown,
            operator="<=",
            description=f"Maximum drawdown {max_drawdown:.1%} allowed",
        )
    )

    if min_sharpe is not None:
        constraints.add(
            Constraint(
                name="sharpe_ratio",
                constraint_type="min",
                value=min_sharpe,
                operator=">=",
                description=f"Minimum Sharpe ratio {min_sharpe:.2f} required",
            )
        )

    return constraints


def validate_constraints_dict(constraints_dict: Dict[str, Any]) -> ConstraintSet:
    """Convert constraints dictionary to ConstraintSet.

    Args:
        constraints_dict: Dictionary of constraint name → value
                         (e.g., {"min_trades": 10, "max_drawdown": 0.30})

    Returns:
        ConstraintSet object
    """
    constraint_set = ConstraintSet()

    # Map common constraint names
    constraint_mapping = {
        "min_trades": ("num_trades", "min", ">="),
        "min_win_rate": ("win_rate", "min", ">="),
        "max_drawdown": ("max_drawdown", "max", "<="),
        "min_sharpe": ("sharpe_ratio", "min", ">="),
        "max_drawdown_pct": ("max_drawdown", "max", "<="),
    }

    for key, value in sorted(constraints_dict.items()):
        if key in constraint_mapping:
            metric_name, constraint_type, operator = constraint_mapping[key]
            constraint_set.add(
                Constraint(
                    name=metric_name,
                    constraint_type=constraint_type,
                    value=value,
                    operator=operator,
                )
            )
        else:
            # Default: assume minimum constraint with >= operator
            constraint_set.add(
                Constraint(
                    name=key,
                    constraint_type="min",
                    value=value,
                    operator=">=",
                )
            )

    return constraint_set


def check_constraints(
    metrics: Dict[str, Any],
    constraints: Dict[str, Any],
) -> tuple[bool, List[str]]:
    """Convenience function to check constraints.

    Args:
        metrics: Dictionary of metric name → value
        constraints: Dictionary of constraint name → value

    Returns:
        Tuple of (all_passed, failed_constraints)
    """
    constraint_set = validate_constraints_dict(constraints)
    return constraint_set.check_all(metrics)

