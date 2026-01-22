"""Parquet schema migration system.

This module provides schema versioning and migration for Parquet files,
allowing the system to evolve schemas while maintaining backward compatibility.
"""

import hashlib
import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from contracts.exceptions import SchemaError

logger = logging.getLogger(__name__)


@dataclass
class SchemaVersion:
    """Schema version information."""
    
    version: str  # Semantic version (e.g., "1.0.0", "2.0.0")
    description: str
    schema: pa.Schema
    created_at: datetime


class SchemaMigration(ABC):
    """Base class for schema migrations."""
    
    from_version: str
    to_version: str
    description: str
    
    @abstractmethod
    def upgrade(self, df: pd.DataFrame) -> pd.DataFrame:
        """Upgrade DataFrame from old schema to new schema.
        
        Args:
            df: DataFrame with old schema
            
        Returns:
            DataFrame with new schema
        """
        pass
    
    @abstractmethod
    def downgrade(self, df: pd.DataFrame) -> pd.DataFrame:
        """Downgrade DataFrame from new schema to old schema.
        
        Args:
            df: DataFrame with new schema
            
        Returns:
            DataFrame with old schema
        """
        pass
    
    def validate_upgrade(self, df: pd.DataFrame) -> None:
        """Validate that upgraded DataFrame matches target schema.
        
        Args:
            df: Upgraded DataFrame
            
        Raises:
            SchemaError: If validation fails
        """
        # Subclasses can override for custom validation
        pass


class AlertSchemaMigrationV1toV2(SchemaMigration):
    """Example migration: Add quote_volume column to alerts.
    
    This is a placeholder example showing how to add a new column.
    """
    
    from_version = "1.0.0"
    to_version = "2.0.0"
    description = "Add quote_volume column calculated from volume * close"
    
    def upgrade(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add quote_volume column."""
        if "quote_volume" not in df.columns:
            if "volume" in df.columns and "close" in df.columns:
                df["quote_volume"] = df["volume"] * df["close"]
            else:
                # If source columns missing, use NaN
                df["quote_volume"] = pd.NA
        return df
    
    def downgrade(self, df: pd.DataFrame) -> pd.DataFrame:
        """Remove quote_volume column."""
        if "quote_volume" in df.columns:
            df = df.drop(columns=["quote_volume"])
        return df


class SchemaMigrationRegistry:
    """Registry of schema migrations."""
    
    def __init__(self):
        """Initialize migration registry."""
        self.migrations: Dict[str, Dict[str, SchemaMigration]] = {}
    
    def register(self, schema_name: str, migration: SchemaMigration) -> None:
        """Register a migration.
        
        Args:
            schema_name: Name of schema (e.g., "alert", "candle", "event")
            migration: Migration instance
        """
        if schema_name not in self.migrations:
            self.migrations[schema_name] = {}
        
        key = f"{migration.from_version}->{migration.to_version}"
        self.migrations[schema_name][key] = migration
        
        logger.debug(f"Registered migration: {schema_name} {key}")
    
    def get_migration_path(
        self,
        schema_name: str,
        from_version: str,
        to_version: str,
    ) -> List[SchemaMigration]:
        """Get migration path between two versions.
        
        Args:
            schema_name: Name of schema
            from_version: Source version
            to_version: Target version
            
        Returns:
            List of migrations to apply in order
            
        Raises:
            SchemaError: If no migration path exists
        """
        if schema_name not in self.migrations:
            raise SchemaError(
                f"No migrations registered for schema: {schema_name}",
                context={"schema_name": schema_name}
            )
        
        # Simple implementation: direct migration only
        # TODO: Add graph search for multi-hop migrations
        key = f"{from_version}->{to_version}"
        if key in self.migrations[schema_name]:
            return [self.migrations[schema_name][key]]
        
        # No direct migration found
        raise SchemaError(
            f"No migration path from {from_version} to {to_version}",
            context={
                "schema_name": schema_name,
                "from_version": from_version,
                "to_version": to_version,
                "available_migrations": list(self.migrations[schema_name].keys()),
            }
        )


# Global migration registry
MIGRATION_REGISTRY = SchemaMigrationRegistry()


def read_parquet_with_migration(
    file_path: Path,
    schema_name: str,
    current_version: str,
) -> pd.DataFrame:
    """Read Parquet file and apply migrations if needed.
    
    Args:
        file_path: Path to Parquet file
        schema_name: Name of schema (e.g., "alert", "candle")
        current_version: Current schema version
        
    Returns:
        DataFrame with current schema version
        
    Raises:
        SchemaError: If migration fails
    """
    # Read Parquet file
    table = pq.read_table(file_path)
    df = table.to_pandas()
    
    # Get schema version from metadata
    metadata = table.schema.metadata or {}
    file_version = metadata.get(b"schema_version", b"1.0.0").decode("utf-8")
    
    logger.debug(f"Read {file_path}: schema_version={file_version}")
    
    # Check if migration needed
    if file_version == current_version:
        logger.debug(f"Schema version matches: {current_version}")
        return df
    
    logger.info(f"Migrating schema from {file_version} to {current_version}")
    
    # Get migration path
    try:
        migrations = MIGRATION_REGISTRY.get_migration_path(
            schema_name=schema_name,
            from_version=file_version,
            to_version=current_version,
        )
    except SchemaError as e:
        logger.warning(
            f"No migration path available. Returning data as-is. "
            f"Manual intervention may be needed. Error: {e}"
        )
        return df
    
    # Apply migrations
    for migration in migrations:
        logger.info(f"Applying migration: {migration.description}")
        df = migration.upgrade(df)
        migration.validate_upgrade(df)
    
    logger.info(f"Migration complete: {file_version} -> {current_version}")
    return df


def write_parquet_with_version(
    df: pd.DataFrame,
    file_path: Path,
    schema_version: str,
    schema_name: str,
    additional_metadata: Optional[Dict[str, str]] = None,
) -> None:
    """Write Parquet file with schema version metadata.
    
    Args:
        df: DataFrame to write
        file_path: Output file path
        schema_version: Schema version string
        schema_name: Schema name (e.g., "alert", "candle")
        additional_metadata: Optional additional metadata
    """
    # Convert to PyArrow table
    table = pa.Table.from_pandas(df)
    
    # Add schema version to metadata
    metadata = table.schema.metadata or {}
    metadata[b"schema_version"] = schema_version.encode("utf-8")
    metadata[b"schema_name"] = schema_name.encode("utf-8")
    metadata[b"created_at"] = datetime.now().isoformat().encode("utf-8")
    
    if additional_metadata:
        for key, value in additional_metadata.items():
            metadata[key.encode("utf-8")] = str(value).encode("utf-8")
    
    # Update table schema with metadata
    table = table.replace_schema_metadata(metadata)
    
    # Write to Parquet
    file_path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, file_path, compression="snappy")
    
    logger.debug(f"Wrote {file_path} with schema_version={schema_version}")


def get_schema_version(file_path: Path) -> Optional[str]:
    """Get schema version from Parquet file metadata.
    
    Args:
        file_path: Path to Parquet file
        
    Returns:
        Schema version string or None if not found
    """
    try:
        table = pq.read_table(file_path)
        metadata = table.schema.metadata or {}
        version_bytes = metadata.get(b"schema_version")
        if version_bytes:
            return version_bytes.decode("utf-8")
        return None
    except Exception as e:
        logger.warning(f"Failed to read schema version from {file_path}: {e}")
        return None


class SchemaEvolutionTracker:
    """Tracks schema evolution across runs."""
    
    def __init__(self, output_dir: Path):
        """Initialize schema evolution tracker.
        
        Args:
            output_dir: Directory to store schema history
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.history_file = self.output_dir / "schema_history.json"
    
    def record_schema(
        self,
        schema_name: str,
        version: str,
        schema: pa.Schema,
    ) -> None:
        """Record a schema version.
        
        Args:
            schema_name: Name of schema
            version: Version string
            schema: PyArrow schema
        """
        # Load existing history
        if self.history_file.exists():
            with open(self.history_file, "r") as f:
                history = json.load(f)
        else:
            history = {}
        
        # Add schema to history
        if schema_name not in history:
            history[schema_name] = []
        
        # Check if version already exists
        existing = [v for v in history[schema_name] if v["version"] == version]
        if existing:
            logger.debug(f"Schema version already recorded: {schema_name} {version}")
            return
        
        # Record new version
        schema_dict = {
            "version": version,
            "created_at": datetime.now().isoformat(),
            "fields": [
                {"name": field.name, "type": str(field.type)}
                for field in schema
            ],
            "schema_hash": self._hash_schema(schema),
        }
        
        history[schema_name].append(schema_dict)
        
        # Save history
        with open(self.history_file, "w") as f:
            json.dump(history, f, indent=2)
        
        logger.info(f"Recorded schema: {schema_name} {version}")
    
    def _hash_schema(self, schema: pa.Schema) -> str:
        """Calculate hash of schema for change detection.
        
        Args:
            schema: PyArrow schema
            
        Returns:
            SHA256 hex digest
        """
        schema_str = str(schema)
        return hashlib.sha256(schema_str.encode()).hexdigest()
    
    def get_schema_history(self, schema_name: str) -> List[Dict[str, Any]]:
        """Get schema evolution history.
        
        Args:
            schema_name: Name of schema
            
        Returns:
            List of schema versions (chronological order)
        """
        if not self.history_file.exists():
            return []
        
        with open(self.history_file, "r") as f:
            history = json.load(f)
        
        return history.get(schema_name, [])


# Register built-in migrations
# MIGRATION_REGISTRY.register("alert", AlertSchemaMigrationV1toV2())
# Add more migrations as schemas evolve

