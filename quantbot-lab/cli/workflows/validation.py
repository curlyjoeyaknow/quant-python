"""Input validation utilities for CLI workflows.

This module provides validation functions for CLI inputs
to ensure data quality and prevent errors early.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class ValidationError(Exception):
    """Validation error exception."""

    pass


class InputValidator:
    """Validates CLI inputs before workflow execution."""

    @staticmethod
    def validate_date_range(
        from_date: str,
        to_date: str,
        date_format: str = "%Y-%m-%d",
    ) -> Tuple[datetime, datetime]:
        """Validate and parse date range.

        Args:
            from_date: Start date string
            to_date: End date string
            date_format: Date format string

        Returns:
            Tuple of (start_datetime, end_datetime)

        Raises:
            ValidationError: If dates are invalid
        """
        try:
            start_dt = datetime.strptime(from_date, date_format)
            end_dt = datetime.strptime(to_date, date_format)
        except ValueError as e:
            raise ValidationError(f"Invalid date format: {e}. Expected {date_format}") from e

        if start_dt >= end_dt:
            raise ValidationError(f"Start date ({from_date}) must be before end date ({to_date})")

        # Check if date range is reasonable
        days_diff = (end_dt - start_dt).days
        if days_diff > 365 * 2:
            logger.warning(f"Large date range: {days_diff} days. This may take a long time.")

        return start_dt, end_dt

    @staticmethod
    def validate_param_space(param_space_str: str) -> Dict[str, Tuple[float, float]]:
        """Validate and parse parameter space.

        Args:
            param_space_str: JSON string with parameter space

        Returns:
            Dictionary mapping parameter names to (min, max) tuples

        Raises:
            ValidationError: If parameter space is invalid
        """
        try:
            param_space_dict = json.loads(param_space_str)
        except json.JSONDecodeError as e:
            raise ValidationError(f"Invalid JSON in param-space: {e}") from e

        if not isinstance(param_space_dict, dict):
            raise ValidationError("param-space must be a JSON object")

        if not param_space_dict:
            raise ValidationError("param-space cannot be empty")

        # Convert to (min, max) tuples
        param_space_tuples = {}
        for key, value in param_space_dict.items():
            if not isinstance(value, list) or len(value) != 2:
                raise ValidationError(
                    f"Parameter '{key}' must be [min, max] list, got: {value}"
                )

            try:
                min_val = float(value[0])
                max_val = float(value[1])
            except (ValueError, TypeError) as e:
                raise ValidationError(
                    f"Parameter '{key}' values must be numeric: {e}"
                ) from e

            if min_val >= max_val:
                raise ValidationError(
                    f"Parameter '{key}': min ({min_val}) must be < max ({max_val})"
                )

            param_space_tuples[key] = (min_val, max_val)

        return param_space_tuples

    @staticmethod
    def validate_file_exists(file_path: str, description: str = "File") -> Path:
        """Validate that file exists.

        Args:
            file_path: Path to file
            description: Description for error message

        Returns:
            Path object

        Raises:
            ValidationError: If file doesn't exist
        """
        path = Path(file_path)
        if not path.exists():
            raise ValidationError(f"{description} not found: {file_path}")

        if not path.is_file():
            raise ValidationError(f"{description} is not a file: {file_path}")

        return path

    @staticmethod
    def validate_positive_int(value: int, name: str) -> int:
        """Validate that value is a positive integer.

        Args:
            value: Value to validate
            name: Parameter name for error message

        Returns:
            Validated value

        Raises:
            ValidationError: If value is not positive
        """
        if value <= 0:
            raise ValidationError(f"{name} must be positive, got: {value}")
        return value

    @staticmethod
    def validate_range(
        value: float,
        min_val: float,
        max_val: float,
        name: str,
    ) -> float:
        """Validate that value is in range.

        Args:
            value: Value to validate
            min_val: Minimum value (inclusive)
            max_val: Maximum value (inclusive)
            name: Parameter name for error message

        Returns:
            Validated value

        Raises:
            ValidationError: If value is out of range
        """
        if not min_val <= value <= max_val:
            raise ValidationError(
                f"{name} must be in range [{min_val}, {max_val}], got: {value}"
            )
        return value


# Convenience functions
def validate_date_range(from_date: str, to_date: str) -> Tuple[datetime, datetime]:
    """Validate date range (convenience function)."""
    return InputValidator.validate_date_range(from_date, to_date)


def validate_param_space(param_space_str: str) -> Dict[str, Tuple[float, float]]:
    """Validate parameter space (convenience function)."""
    return InputValidator.validate_param_space(param_space_str)

