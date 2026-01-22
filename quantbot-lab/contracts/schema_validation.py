"""Schema validation utilities for cross-layer consistency.

This module provides utilities to validate DataFrame schemas against canonical schemas
across all storage layers (ClickHouse, DuckDB, Parquet).
"""

import logging
from typing import Any, Dict, List, Optional, Set

import pandas as pd
import pyarrow as pa

from contracts.exceptions import SchemaError

logger = logging.getLogger(__name__)


def validate_parquet_schema(
    df: pd.DataFrame,
    canonical_schema: pa.Schema,
    strict: bool = False,
) -> None:
    """Validate DataFrame schema against canonical Parquet schema.
    
    Args:
        df: DataFrame to validate
        canonical_schema: Canonical PyArrow schema
        strict: If True, require exact match. If False, allow extra columns.
        
    Raises:
        SchemaError: If schema validation fails
    """
    # Convert DataFrame to PyArrow table to get schema
    actual_schema = pa.Schema.from_pandas(df)
    
    # Get field names
    canonical_fields = {field.name: field.type for field in canonical_schema}
    actual_fields = {field.name: field.type for field in actual_schema}
    
    # Check for missing required fields
    missing_fields = set(canonical_fields.keys()) - set(actual_fields.keys())
    if missing_fields:
        raise SchemaError(
            f"Missing required fields in DataFrame: {missing_fields}",
            context={
                "missing_fields": list(missing_fields),
                "expected_schema": str(canonical_schema),
                "actual_schema": str(actual_schema),
            }
        )
    
    # Check for type mismatches
    type_mismatches = []
    for field_name in canonical_fields:
        if field_name in actual_fields:
            expected_type = canonical_fields[field_name]
            actual_type = actual_fields[field_name]
            # Allow compatible types (e.g., int64 vs int32, float64 vs float32)
            if not _types_compatible(expected_type, actual_type):
                type_mismatches.append({
                    "field": field_name,
                    "expected": str(expected_type),
                    "actual": str(actual_type),
                })
    
    if type_mismatches:
        raise SchemaError(
            f"Type mismatches in DataFrame: {len(type_mismatches)} fields",
            context={
                "type_mismatches": type_mismatches,
                "expected_schema": str(canonical_schema),
                "actual_schema": str(actual_schema),
            }
        )
    
    # Check for extra fields (if strict mode)
    if strict:
        extra_fields = set(actual_fields.keys()) - set(canonical_fields.keys())
        if extra_fields:
            raise SchemaError(
                f"Unexpected fields in DataFrame (strict mode): {extra_fields}",
                context={
                    "extra_fields": list(extra_fields),
                    "expected_schema": str(canonical_schema),
                    "actual_schema": str(actual_schema),
                }
            )
    
    logger.debug(f"Schema validation passed: {len(canonical_fields)} fields validated")


def _types_compatible(expected: pa.DataType, actual: pa.DataType) -> bool:
    """Check if two PyArrow types are compatible.
    
    Args:
        expected: Expected type
        actual: Actual type
        
    Returns:
        True if types are compatible, False otherwise
    """
    # Exact match
    if expected == actual:
        return True
    
    # Integer types are compatible
    int_types = {pa.int8(), pa.int16(), pa.int32(), pa.int64()}
    if expected in int_types and actual in int_types:
        return True
    
    # Float types are compatible
    float_types = {pa.float16(), pa.float32(), pa.float64()}
    if expected in float_types and actual in float_types:
        return True
    
    # Timestamp types are compatible (with different resolutions)
    if pa.types.is_timestamp(expected) and pa.types.is_timestamp(actual):
        return True
    
    # String types are compatible
    string_types = {pa.string(), pa.large_string(), pa.utf8()}
    if expected in string_types and actual in string_types:
        return True
    
    return False


def compare_schemas(
    schema1: pa.Schema,
    schema2: pa.Schema,
) -> Dict[str, Any]:
    """Compare two PyArrow schemas and return differences.
    
    Args:
        schema1: First schema
        schema2: Second schema
        
    Returns:
        Dictionary with comparison results:
        - identical: bool
        - missing_in_schema2: List[str]
        - missing_in_schema1: List[str]
        - type_differences: List[Dict]
    """
    fields1 = {field.name: field.type for field in schema1}
    fields2 = {field.name: field.type for field in schema2}
    
    # Find missing fields
    missing_in_schema2 = set(fields1.keys()) - set(fields2.keys())
    missing_in_schema1 = set(fields2.keys()) - set(fields1.keys())
    
    # Find type differences
    type_differences = []
    common_fields = set(fields1.keys()) & set(fields2.keys())
    for field_name in common_fields:
        if not _types_compatible(fields1[field_name], fields2[field_name]):
            type_differences.append({
                "field": field_name,
                "schema1_type": str(fields1[field_name]),
                "schema2_type": str(fields2[field_name]),
            })
    
    identical = (
        len(missing_in_schema2) == 0 and
        len(missing_in_schema1) == 0 and
        len(type_differences) == 0
    )
    
    return {
        "identical": identical,
        "missing_in_schema2": list(missing_in_schema2),
        "missing_in_schema1": list(missing_in_schema1),
        "type_differences": type_differences,
    }


def validate_dataframe_columns(
    df: pd.DataFrame,
    required_columns: List[str],
    optional_columns: Optional[List[str]] = None,
) -> None:
    """Validate DataFrame has required columns.
    
    Args:
        df: DataFrame to validate
        required_columns: List of required column names
        optional_columns: List of optional column names
        
    Raises:
        SchemaError: If required columns are missing
    """
    actual_columns = set(df.columns)
    required = set(required_columns)
    missing = required - actual_columns
    
    if missing:
        raise SchemaError(
            f"Missing required columns: {missing}",
            context={
                "missing_columns": list(missing),
                "required_columns": required_columns,
                "actual_columns": list(df.columns),
            }
        )
    
    logger.debug(f"DataFrame column validation passed: {len(required)} required columns present")


def validate_column_types(
    df: pd.DataFrame,
    column_types: Dict[str, type],
) -> None:
    """Validate DataFrame column types.
    
    Args:
        df: DataFrame to validate
        column_types: Dictionary mapping column names to expected Python types
        
    Raises:
        SchemaError: If column types don't match
    """
    type_errors = []
    
    for column, expected_type in column_types.items():
        if column not in df.columns:
            continue  # Skip missing columns (validated separately)
        
        actual_dtype = df[column].dtype
        
        # Check type compatibility
        if expected_type == float:
            if not pd.api.types.is_float_dtype(actual_dtype):
                type_errors.append({
                    "column": column,
                    "expected": "float",
                    "actual": str(actual_dtype),
                })
        elif expected_type == int:
            if not pd.api.types.is_integer_dtype(actual_dtype):
                type_errors.append({
                    "column": column,
                    "expected": "int",
                    "actual": str(actual_dtype),
                })
        elif expected_type == str:
            if not pd.api.types.is_string_dtype(actual_dtype) and actual_dtype != object:
                type_errors.append({
                    "column": column,
                    "expected": "str",
                    "actual": str(actual_dtype),
                })
        elif expected_type == datetime:
            if not pd.api.types.is_datetime64_any_dtype(actual_dtype):
                type_errors.append({
                    "column": column,
                    "expected": "datetime",
                    "actual": str(actual_dtype),
                })
    
    if type_errors:
        raise SchemaError(
            f"Column type mismatches: {len(type_errors)} columns",
            context={"type_errors": type_errors}
        )
    
    logger.debug(f"Column type validation passed: {len(column_types)} columns validated")


class SchemaValidator:
    """Validates schemas across storage layers."""
    
    def __init__(self, strict: bool = False):
        """Initialize SchemaValidator.
        
        Args:
            strict: If True, require exact schema match. If False, allow extra columns.
        """
        self.strict = strict
    
    def validate_against_canonical(
        self,
        df: pd.DataFrame,
        canonical_schema: pa.Schema,
        source: str,
    ) -> None:
        """Validate DataFrame against canonical schema.
        
        Args:
            df: DataFrame to validate
            canonical_schema: Canonical PyArrow schema
            source: Source name (for error messages)
            
        Raises:
            SchemaError: If validation fails
        """
        try:
            validate_parquet_schema(df, canonical_schema, strict=self.strict)
            logger.debug(f"Schema validation passed for {source}")
        except SchemaError as e:
            logger.error(f"Schema validation failed for {source}: {e}")
            raise
    
    def compare_storage_schemas(
        self,
        clickhouse_df: pd.DataFrame,
        duckdb_df: pd.DataFrame,
        parquet_df: pd.DataFrame,
        canonical_schema: pa.Schema,
    ) -> Dict[str, Any]:
        """Compare schemas across all storage layers.
        
        Args:
            clickhouse_df: DataFrame from ClickHouse
            duckdb_df: DataFrame from DuckDB
            parquet_df: DataFrame from Parquet
            canonical_schema: Canonical schema to compare against
            
        Returns:
            Dictionary with comparison results
        """
        results = {
            "canonical_schema": str(canonical_schema),
            "layers": {}
        }
        
        # Validate each layer
        for name, df in [
            ("clickhouse", clickhouse_df),
            ("duckdb", duckdb_df),
            ("parquet", parquet_df),
        ]:
            if df is not None and not df.empty:
                try:
                    validate_parquet_schema(df, canonical_schema, strict=self.strict)
                    results["layers"][name] = {"valid": True, "schema": str(pa.Schema.from_pandas(df))}
                except SchemaError as e:
                    results["layers"][name] = {
                        "valid": False,
                        "error": str(e),
                        "context": e.context,
                    }
        
        # Check if all layers are consistent
        all_valid = all(
            layer.get("valid", False)
            for layer in results["layers"].values()
        )
        results["all_layers_consistent"] = all_valid
        
        return results

