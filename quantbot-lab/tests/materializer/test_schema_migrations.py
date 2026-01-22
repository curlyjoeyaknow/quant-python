"""Tests for Parquet schema migration system."""

import tempfile
from datetime import datetime
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from materializer.migrations import (
    SchemaMigration,
    SchemaMigrationRegistry,
    read_parquet_with_migration,
    write_parquet_with_version,
    get_schema_version,
    SchemaEvolutionTracker,
    AlertSchemaMigrationV1toV2,
)
from contracts.exceptions import SchemaError


class TestSchemaMigration:
    """Tests for schema migration base class."""
    
    def test_alert_migration_v1_to_v2_upgrade(self):
        """Test upgrading alert schema from v1 to v2."""
        migration = AlertSchemaMigrationV1toV2()
        
        # Create v1 DataFrame (without quote_volume)
        df_v1 = pd.DataFrame({
            "id": ["alert_1"],
            "caller_name": ["Gidion"],
            "mint": ["SOL"],
            "volume": [1000.0],
            "close": [100.0],
        })
        
        # Upgrade to v2
        df_v2 = migration.upgrade(df_v1)
        
        # Should have quote_volume column
        assert "quote_volume" in df_v2.columns
        assert df_v2["quote_volume"].iloc[0] == 100000.0  # 1000 * 100
    
    def test_alert_migration_v2_to_v1_downgrade(self):
        """Test downgrading alert schema from v2 to v1."""
        migration = AlertSchemaMigrationV1toV2()
        
        # Create v2 DataFrame (with quote_volume)
        df_v2 = pd.DataFrame({
            "id": ["alert_1"],
            "caller_name": ["Gidion"],
            "mint": ["SOL"],
            "volume": [1000.0],
            "close": [100.0],
            "quote_volume": [100000.0],
        })
        
        # Downgrade to v1
        df_v1 = migration.downgrade(df_v2)
        
        # Should not have quote_volume column
        assert "quote_volume" not in df_v1.columns
    
    def test_migration_handles_missing_columns(self):
        """Test migration handles missing source columns gracefully."""
        migration = AlertSchemaMigrationV1toV2()
        
        # Create v1 DataFrame without volume/close
        df_v1 = pd.DataFrame({
            "id": ["alert_1"],
            "caller_name": ["Gidion"],
            "mint": ["SOL"],
        })
        
        # Upgrade should add quote_volume as NaN
        df_v2 = migration.upgrade(df_v1)
        
        assert "quote_volume" in df_v2.columns
        assert pd.isna(df_v2["quote_volume"].iloc[0])


class TestMigrationRegistry:
    """Tests for migration registry."""
    
    def test_register_migration(self):
        """Test registering a migration."""
        registry = SchemaMigrationRegistry()
        migration = AlertSchemaMigrationV1toV2()
        
        registry.register("alert", migration)
        
        # Should be able to retrieve migration
        path = registry.get_migration_path("alert", "1.0.0", "2.0.0")
        assert len(path) == 1
        assert path[0] == migration
    
    def test_get_migration_path_not_found(self):
        """Test getting non-existent migration path."""
        registry = SchemaMigrationRegistry()
        
        # No migrations registered
        with pytest.raises(SchemaError) as exc_info:
            registry.get_migration_path("alert", "1.0.0", "2.0.0")
        
        assert "No migrations registered" in str(exc_info.value)
    
    def test_get_migration_path_no_route(self):
        """Test when no route exists between versions."""
        registry = SchemaMigrationRegistry()
        migration = AlertSchemaMigrationV1toV2()
        registry.register("alert", migration)
        
        # Try to migrate from 3.0.0 to 4.0.0 (no such migration)
        with pytest.raises(SchemaError) as exc_info:
            registry.get_migration_path("alert", "3.0.0", "4.0.0")
        
        assert "No migration path" in str(exc_info.value)


class TestParquetMigration:
    """Tests for reading/writing Parquet with migration."""
    
    def test_write_parquet_with_version(self):
        """Test writing Parquet file with schema version."""
        df = pd.DataFrame({
            "id": ["alert_1"],
            "caller_name": ["Gidion"],
        })
        
        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "test.parquet"
            
            write_parquet_with_version(
                df=df,
                file_path=output_file,
                schema_version="1.0.0",
                schema_name="alert",
            )
            
            assert output_file.exists()
            
            # Read back and check metadata
            version = get_schema_version(output_file)
            assert version == "1.0.0"
    
    def test_read_parquet_with_migration_no_migration_needed(self):
        """Test reading Parquet when no migration is needed."""
        df = pd.DataFrame({
            "id": ["alert_1"],
            "caller_name": ["Gidion"],
        })
        
        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "test.parquet"
            
            # Write with version 1.0.0
            write_parquet_with_version(
                df=df,
                file_path=output_file,
                schema_version="1.0.0",
                schema_name="alert",
            )
            
            # Read with same version (no migration)
            df_read = read_parquet_with_migration(
                file_path=output_file,
                schema_name="alert",
                current_version="1.0.0",
            )
            
            assert len(df_read) == len(df)
            assert list(df_read.columns) == list(df.columns)
    
    def test_read_parquet_with_migration_applies_migration(self):
        """Test reading Parquet applies migration when needed."""
        # Register migration
        registry = SchemaMigrationRegistry()
        migration = AlertSchemaMigrationV1toV2()
        registry.register("alert", migration)
        
        # Create v1 data
        df_v1 = pd.DataFrame({
            "id": ["alert_1"],
            "caller_name": ["Gidion"],
            "mint": ["SOL"],
            "volume": [1000.0],
            "close": [100.0],
        })
        
        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "test.parquet"
            
            # Write with version 1.0.0
            write_parquet_with_version(
                df=df_v1,
                file_path=output_file,
                schema_version="1.0.0",
                schema_name="alert",
            )
            
            # Temporarily replace global registry
            import materializer.migrations as migrations_module
            old_registry = migrations_module.MIGRATION_REGISTRY
            migrations_module.MIGRATION_REGISTRY = registry
            
            try:
                # Read with version 2.0.0 (should apply migration)
                df_v2 = read_parquet_with_migration(
                    file_path=output_file,
                    schema_name="alert",
                    current_version="2.0.0",
                )
                
                # Should have quote_volume column
                assert "quote_volume" in df_v2.columns
                assert df_v2["quote_volume"].iloc[0] == 100000.0
            finally:
                # Restore global registry
                migrations_module.MIGRATION_REGISTRY = old_registry
    
    def test_get_schema_version_missing_metadata(self):
        """Test getting schema version when metadata is missing."""
        df = pd.DataFrame({"id": [1, 2]})
        
        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "test.parquet"
            df.to_parquet(output_file)
            
            # Should return None when metadata missing
            version = get_schema_version(output_file)
            assert version is None


class TestSchemaEvolutionTracker:
    """Tests for schema evolution tracking."""
    
    def test_record_schema(self):
        """Test recording a schema version."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tracker = SchemaEvolutionTracker(Path(tmpdir))
            
            schema = pa.schema([
                ("id", pa.int64()),
                ("name", pa.string()),
            ])
            
            tracker.record_schema("test_schema", "1.0.0", schema)
            
            # Should create history file
            assert tracker.history_file.exists()
            
            # Should be able to retrieve history
            history = tracker.get_schema_history("test_schema")
            assert len(history) == 1
            assert history[0]["version"] == "1.0.0"
    
    def test_record_duplicate_version(self):
        """Test recording same version twice (should be idempotent)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tracker = SchemaEvolutionTracker(Path(tmpdir))
            
            schema = pa.schema([("id", pa.int64())])
            
            # Record twice
            tracker.record_schema("test_schema", "1.0.0", schema)
            tracker.record_schema("test_schema", "1.0.0", schema)
            
            # Should only have one entry
            history = tracker.get_schema_history("test_schema")
            assert len(history) == 1
    
    def test_record_multiple_versions(self):
        """Test recording multiple schema versions."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tracker = SchemaEvolutionTracker(Path(tmpdir))
            
            schema_v1 = pa.schema([("id", pa.int64())])
            schema_v2 = pa.schema([("id", pa.int64()), ("name", pa.string())])
            
            tracker.record_schema("test_schema", "1.0.0", schema_v1)
            tracker.record_schema("test_schema", "2.0.0", schema_v2)
            
            # Should have both versions
            history = tracker.get_schema_history("test_schema")
            assert len(history) == 2
            assert history[0]["version"] == "1.0.0"
            assert history[1]["version"] == "2.0.0"

