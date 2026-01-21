"""Tests for materializer schemas."""

import pytest
import pyarrow as pa

from materializer.schemas import (
    ALERTS_SCHEMA_VERSION,
    OHLCV_SCHEMA_VERSION,
    get_alerts_schema,
    get_ohlcv_schema,
    get_schema_by_version,
    get_schema_version,
    validate_schema_compatibility,
)


class TestSchemas:
    """Tests for schema definitions."""

    def test_get_alerts_schema(self):
        """Test getting alerts schema."""
        schema = get_alerts_schema()
        assert isinstance(schema, pa.Schema)
        assert schema.metadata[b"schema_version"].decode() == ALERTS_SCHEMA_VERSION

        # Check fields
        field_names = [f.name for f in schema]
        assert "id" in field_names
        assert "caller_name" in field_names
        assert "mint" in field_names
        assert "alert_timestamp" in field_names
        assert "side" in field_names
        assert "raw_payload" in field_names

    def test_get_ohlcv_schema(self):
        """Test getting OHLCV schema."""
        schema = get_ohlcv_schema()
        assert isinstance(schema, pa.Schema)
        assert schema.metadata[b"schema_version"].decode() == OHLCV_SCHEMA_VERSION

        # Check fields
        field_names = [f.name for f in schema]
        assert "timestamp" in field_names
        assert "mint" in field_names
        assert "open" in field_names
        assert "high" in field_names
        assert "low" in field_names
        assert "close" in field_names
        assert "volume" in field_names
        assert "interval" in field_names

    def test_get_schema_version(self):
        """Test getting schema version from schema."""
        schema = get_alerts_schema()
        version = get_schema_version(schema)
        assert version == ALERTS_SCHEMA_VERSION

    def test_get_schema_version_no_metadata(self):
        """Test getting schema version from schema without metadata."""
        schema = pa.schema([pa.field("test", pa.string())])
        version = get_schema_version(schema)
        assert version == "unknown"

    def test_get_schema_version_empty_metadata(self):
        """Test getting schema version from schema with empty metadata."""
        schema = pa.schema([pa.field("test", pa.string())], metadata={})
        version = get_schema_version(schema)
        assert version == "unknown"

    def test_validate_schema_compatibility_same(self):
        """Test validating compatible schemas."""
        schema1 = get_alerts_schema()
        schema2 = get_alerts_schema()
        assert validate_schema_compatibility(schema1, schema2) is True

    def test_validate_schema_compatibility_different_version(self):
        """Test validating schemas with different versions."""
        schema1 = get_alerts_schema()
        # Create schema with different version
        schema2 = pa.schema(
            [
                pa.field("id", pa.string(), nullable=False),
                pa.field("caller_name", pa.string(), nullable=False),
                pa.field("mint", pa.string(), nullable=False),
                pa.field("alert_timestamp", pa.timestamp("us", tz="UTC"), nullable=False),
                pa.field("side", pa.string(), nullable=False),
                pa.field("raw_payload", pa.map_(pa.string(), pa.string()), nullable=True),
            ],
            metadata={b"schema_version": b"2.0"},
        )
        assert validate_schema_compatibility(schema1, schema2) is False

    def test_validate_schema_compatibility_different_fields(self):
        """Test validating schemas with different fields."""
        schema1 = get_alerts_schema()
        schema2 = pa.schema([pa.field("different", pa.string())])
        assert validate_schema_compatibility(schema1, schema2) is False

    def test_validate_schema_compatibility_different_types(self):
        """Test validating schemas with different field types."""
        schema1 = get_alerts_schema()
        schema2 = pa.schema(
            [
                pa.field("id", pa.int64()),  # Different type
                pa.field("caller_name", pa.string()),
                pa.field("mint", pa.string()),
                pa.field("alert_timestamp", pa.timestamp("us", tz="UTC")),
                pa.field("side", pa.string()),
                pa.field("raw_payload", pa.map_(pa.string(), pa.string())),
            ],
            metadata={b"schema_version": ALERTS_SCHEMA_VERSION.encode()},
        )
        assert validate_schema_compatibility(schema1, schema2) is False

    def test_validate_schema_compatibility_nullable_mismatch(self):
        """Test validating schemas with nullable mismatch."""
        schema1 = get_alerts_schema()
        schema2 = pa.schema(
            [
                pa.field("id", pa.string(), nullable=True),  # Should be False
                pa.field("caller_name", pa.string()),
                pa.field("mint", pa.string()),
                pa.field("alert_timestamp", pa.timestamp("us", tz="UTC")),
                pa.field("side", pa.string()),
                pa.field("raw_payload", pa.map_(pa.string(), pa.string())),
            ],
            metadata={b"schema_version": ALERTS_SCHEMA_VERSION.encode()},
        )
        assert validate_schema_compatibility(schema1, schema2) is False

    def test_validate_schema_compatibility_missing_field(self):
        """Test validating schemas with missing field."""
        schema1 = get_alerts_schema()
        schema2 = pa.schema(
            [
                pa.field("id", pa.string()),
                # Missing caller_name
                pa.field("mint", pa.string()),
                pa.field("alert_timestamp", pa.timestamp("us", tz="UTC")),
                pa.field("side", pa.string()),
                pa.field("raw_payload", pa.map_(pa.string(), pa.string())),
            ],
            metadata={b"schema_version": ALERTS_SCHEMA_VERSION.encode()},
        )
        assert validate_schema_compatibility(schema1, schema2) is False

    def test_get_schema_by_version_alerts(self):
        """Test getting alerts schema by version."""
        schema = get_schema_by_version("alerts", "1.0")
        assert isinstance(schema, pa.Schema)
        assert schema.metadata[b"schema_version"].decode() == "1.0"

    def test_get_schema_by_version_ohlcv(self):
        """Test getting OHLCV schema by version."""
        schema = get_schema_by_version("ohlcv", "1.0")
        assert isinstance(schema, pa.Schema)
        assert schema.metadata[b"schema_version"].decode() == "1.0"

    def test_get_schema_by_version_invalid_table(self):
        """Test getting schema with invalid table name."""
        with pytest.raises(ValueError, match="Unknown table name"):
            get_schema_by_version("invalid_table", "1.0")

    def test_get_schema_by_version_invalid_version(self):
        """Test getting schema with invalid version."""
        with pytest.raises(ValueError, match="Unknown schema version"):
            get_schema_by_version("alerts", "2.0")

