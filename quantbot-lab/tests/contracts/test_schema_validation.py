"""Tests for schema validation utilities."""

import pandas as pd
import pyarrow as pa
import pytest

from contracts.exceptions import SchemaError
from contracts.schema_validation import (
    validate_parquet_schema,
    validate_dataframe_columns,
    validate_column_types,
    compare_schemas,
    SchemaValidator,
)
from materializer.schemas import get_alerts_schema, get_ohlcv_schema


class TestSchemaValidation:
    """Tests for schema validation functions."""
    
    def test_validate_parquet_schema_success(self):
        """Test successful schema validation."""
        # Create DataFrame matching alerts schema
        canonical_schema = get_alerts_schema()
        
        df = pd.DataFrame({
            "id": ["alert_1", "alert_2"],
            "caller_name": ["Gidion", "Austic"],
            "mint": ["SOL", "WIF"],
            "alert_timestamp": pd.to_datetime(["2024-01-01", "2024-01-02"]),
            "side": ["buy", "sell"],
            "raw_payload": ["{}", "{}"],
        })
        
        # Should pass
        validate_parquet_schema(df, canonical_schema, strict=False)
    
    def test_validate_parquet_schema_missing_field(self):
        """Test schema validation with missing required field."""
        canonical_schema = get_alerts_schema()
        
        # Missing 'mint' column
        df = pd.DataFrame({
            "id": ["alert_1"],
            "caller_name": ["Gidion"],
            # "mint" missing
            "alert_timestamp": pd.to_datetime(["2024-01-01"]),
            "side": ["buy"],
            "raw_payload": ["{}"],
        })
        
        # Should fail
        with pytest.raises(SchemaError) as exc_info:
            validate_parquet_schema(df, canonical_schema, strict=True)
        
        assert "mint" in str(exc_info.value)
        assert "missing_fields" in exc_info.value.context
    
    def test_validate_parquet_schema_type_mismatch(self):
        """Test schema validation with type mismatch."""
        canonical_schema = get_alerts_schema()
        
        # Wrong type for 'alert_timestamp' (string instead of datetime)
        df = pd.DataFrame({
            "id": ["alert_1"],
            "caller_name": ["Gidion"],
            "mint": ["SOL"],
            "alert_timestamp": ["2024-01-01"],  # String instead of datetime
            "side": ["buy"],
            "raw_payload": ["{}"],
        })
        
        # Should fail
        with pytest.raises(SchemaError) as exc_info:
            validate_parquet_schema(df, canonical_schema, strict=False)
        
        assert "type_mismatches" in exc_info.value.context
    
    def test_validate_parquet_schema_extra_columns_allowed(self):
        """Test schema validation allows extra columns in non-strict mode."""
        canonical_schema = get_alerts_schema()
        
        # Extra column 'extra_field'
        df = pd.DataFrame({
            "id": ["alert_1"],
            "caller_name": ["Gidion"],
            "mint": ["SOL"],
            "alert_timestamp": pd.to_datetime(["2024-01-01"]),
            "side": ["buy"],
            "raw_payload": ["{}"],
            "extra_field": ["extra_value"],  # Extra column
        })
        
        # Should pass in non-strict mode
        validate_parquet_schema(df, canonical_schema, strict=False)
    
    def test_validate_parquet_schema_extra_columns_rejected_strict(self):
        """Test schema validation rejects extra columns in strict mode."""
        canonical_schema = get_alerts_schema()
        
        # Extra column 'extra_field'
        df = pd.DataFrame({
            "id": ["alert_1"],
            "caller_name": ["Gidion"],
            "mint": ["SOL"],
            "alert_timestamp": pd.to_datetime(["2024-01-01"]),
            "side": ["buy"],
            "raw_payload": ["{}"],
            "extra_field": ["extra_value"],  # Extra column
        })
        
        # Should fail in strict mode
        with pytest.raises(SchemaError) as exc_info:
            validate_parquet_schema(df, canonical_schema, strict=True)
        
        assert "extra_field" in str(exc_info.value)


class TestDataFrameValidation:
    """Tests for DataFrame column validation."""
    
    def test_validate_dataframe_columns_success(self):
        """Test successful column validation."""
        df = pd.DataFrame({
            "id": [1, 2],
            "name": ["Alice", "Bob"],
            "optional": ["x", "y"],
        })
        
        required = ["id", "name"]
        optional = ["optional"]
        
        # Should pass
        validate_dataframe_columns(df, required, optional)
    
    def test_validate_dataframe_columns_missing_required(self):
        """Test column validation with missing required column."""
        df = pd.DataFrame({
            "id": [1, 2],
            # "name" missing
        })
        
        required = ["id", "name"]
        
        # Should fail
        with pytest.raises(SchemaError) as exc_info:
            validate_dataframe_columns(df, required)
        
        assert "name" in str(exc_info.value)
        assert "missing_columns" in exc_info.value.context
    
    def test_validate_column_types_success(self):
        """Test successful column type validation."""
        df = pd.DataFrame({
            "id": [1, 2],
            "price": [1.5, 2.5],
            "name": ["Alice", "Bob"],
            "timestamp": pd.to_datetime(["2024-01-01", "2024-01-02"]),
        })
        
        column_types = {
            "id": int,
            "price": float,
            "name": str,
            "timestamp": datetime,
        }
        
        # Should pass
        validate_column_types(df, column_types)
    
    def test_validate_column_types_mismatch(self):
        """Test column type validation with type mismatch."""
        df = pd.DataFrame({
            "id": ["1", "2"],  # String instead of int
            "price": [1.5, 2.5],
        })
        
        column_types = {
            "id": int,
            "price": float,
        }
        
        # Should fail
        with pytest.raises(SchemaError) as exc_info:
            validate_column_types(df, column_types)
        
        assert "type_errors" in exc_info.value.context


class TestSchemaComparison:
    """Tests for schema comparison utilities."""
    
    def test_compare_identical_schemas(self):
        """Test comparison of identical schemas."""
        schema1 = pa.schema([
            ("id", pa.int64()),
            ("name", pa.string()),
        ])
        schema2 = pa.schema([
            ("id", pa.int64()),
            ("name", pa.string()),
        ])
        
        result = compare_schemas(schema1, schema2)
        
        assert result["identical"] is True
        assert len(result["missing_in_schema2"]) == 0
        assert len(result["missing_in_schema1"]) == 0
        assert len(result["type_differences"]) == 0
    
    def test_compare_schemas_missing_field(self):
        """Test comparison with missing field."""
        schema1 = pa.schema([
            ("id", pa.int64()),
            ("name", pa.string()),
            ("extra", pa.float64()),
        ])
        schema2 = pa.schema([
            ("id", pa.int64()),
            ("name", pa.string()),
        ])
        
        result = compare_schemas(schema1, schema2)
        
        assert result["identical"] is False
        assert "extra" in result["missing_in_schema2"]
    
    def test_compare_schemas_type_difference(self):
        """Test comparison with type difference."""
        schema1 = pa.schema([
            ("id", pa.int64()),
            ("price", pa.float64()),
        ])
        schema2 = pa.schema([
            ("id", pa.int64()),
            ("price", pa.string()),  # Different type
        ])
        
        result = compare_schemas(schema1, schema2)
        
        assert result["identical"] is False
        assert len(result["type_differences"]) == 1
        assert result["type_differences"][0]["field"] == "price"


class TestSchemaValidator:
    """Tests for SchemaValidator class."""
    
    def test_validator_strict_mode(self):
        """Test SchemaValidator in strict mode."""
        validator = SchemaValidator(strict=True)
        canonical_schema = get_alerts_schema()
        
        # DataFrame with extra column
        df = pd.DataFrame({
            "id": ["alert_1"],
            "caller_name": ["Gidion"],
            "mint": ["SOL"],
            "alert_timestamp": pd.to_datetime(["2024-01-01"]),
            "side": ["buy"],
            "raw_payload": ["{}"],
            "extra": ["value"],  # Extra column
        })
        
        # Should fail in strict mode
        with pytest.raises(SchemaError):
            validator.validate_against_canonical(df, canonical_schema, "test_source")
    
    def test_validator_non_strict_mode(self):
        """Test SchemaValidator in non-strict mode."""
        validator = SchemaValidator(strict=False)
        canonical_schema = get_alerts_schema()
        
        # DataFrame with extra column
        df = pd.DataFrame({
            "id": ["alert_1"],
            "caller_name": ["Gidion"],
            "mint": ["SOL"],
            "alert_timestamp": pd.to_datetime(["2024-01-01"]),
            "side": ["buy"],
            "raw_payload": ["{}"],
            "extra": ["value"],  # Extra column
        })
        
        # Should pass in non-strict mode
        validator.validate_against_canonical(df, canonical_schema, "test_source")

