"""Database migration system for schema versioning.

This module provides a migration framework for managing schema changes
across different versions of the database schema.
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from adapters.duckdb_writer import DuckDBWriter

logger = logging.getLogger(__name__)


class Migration:
    """Represents a single database migration."""

    def __init__(
        self,
        version: int,
        name: str,
        up: Callable[[DuckDBWriter], None],
        down: Optional[Callable[[DuckDBWriter], None]] = None,
    ):
        """Initialize migration.

        Args:
            version: Migration version number (must be unique and sequential)
            name: Human-readable migration name
            up: Function to apply migration (takes DuckDBReader)
            down: Optional function to rollback migration
        """
        self.version = version
        self.name = name
        self.up = up
        self.down = down

    def __repr__(self) -> str:
        """String representation."""
        return f"Migration(version={self.version}, name={self.name})"


class MigrationManager:
    """Manages database migrations."""

    def __init__(self, client: DuckDBWriter, migrations_dir: Optional[Path] = None):
        """Initialize migration manager.

        Args:
            client: DuckDBReader instance
            migrations_dir: Optional directory containing migration files
        """
        self.client = client
        self.migrations_dir = migrations_dir
        self.migrations: List[Migration] = []
        self._ensure_migrations_table()

    def _ensure_migrations_table(self) -> None:
        """Ensure migrations tracking table exists."""
        schema_sql = """
        CREATE SCHEMA IF NOT EXISTS _migrations;
        CREATE TABLE IF NOT EXISTS _migrations.migrations (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            checksum TEXT
        );
        """
        try:
            self.client.execute(schema_sql)
        except Exception as e:
            logger.error(f"Failed to create migrations table: {e}")
            raise

    def register(self, migration: Migration) -> None:
        """Register a migration.

        Args:
            migration: Migration instance
        """
        # Check for duplicate versions
        for existing in self.migrations:
            if existing.version == migration.version:
                raise ValueError(
                    f"Migration version {migration.version} already registered: {existing.name}"
                )
        self.migrations.append(migration)
        # Sort by version
        self.migrations.sort(key=lambda m: m.version)

    def register_from_file(self, file_path: Path) -> None:
        """Register migration from a Python file.

        Args:
            file_path: Path to migration file
        """
        # Migration files should define:
        # - version: int
        # - name: str
        # - up(client: DuckDBReader) -> None
        # - down(client: DuckDBReader) -> None (optional)
        import importlib.util

        spec = importlib.util.spec_from_file_location("migration", file_path)
        if spec is None or spec.loader is None:
            raise ValueError(f"Could not load migration file: {file_path}")

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        if not hasattr(module, "version") or not hasattr(module, "name") or not hasattr(module, "up"):
            raise ValueError(f"Migration file {file_path} missing required attributes: version, name, up")

        migration = Migration(
            version=module.version,
            name=module.name,
            up=module.up,
            down=getattr(module, "down", None),
        )
        self.register(migration)

    def get_current_version(self) -> int:
        """Get current database schema version.

        Returns:
            Current version number, or 0 if no migrations applied
        """
        sql = "SELECT MAX(version) as max_version FROM _migrations.migrations"
        rows = self.client.query(sql, [])
        if rows and rows[0].get("max_version") is not None:
            return rows[0]["max_version"]
        return 0

    def get_applied_migrations(self) -> List[Dict[str, Any]]:
        """Get list of applied migrations.

        Returns:
            List of migration records
        """
        sql = "SELECT * FROM _migrations.migrations ORDER BY version"
        rows = self.client.query(sql, [])
        return [dict(row) for row in rows]

    def migrate(self, target_version: Optional[int] = None) -> None:
        """Apply migrations up to target version.

        Args:
            target_version: Target version (None = apply all pending)
        """
        current_version = self.get_current_version()

        if not self.migrations:
            logger.warning("No migrations registered")
            return

        # Determine target version
        if target_version is None:
            target_version = max(m.version for m in self.migrations)

        if target_version < current_version:
            raise ValueError(
                f"Cannot migrate backwards: current={current_version}, target={target_version}"
            )

        # Find migrations to apply
        pending = [m for m in self.migrations if m.version > current_version and m.version <= target_version]

        if not pending:
            logger.info(f"Database already at version {current_version}, no migrations needed")
            return

        logger.info(f"Applying {len(pending)} migrations: {current_version} -> {target_version}")

        for migration in pending:
            logger.info(f"Applying migration {migration.version}: {migration.name}")
            try:
                # Apply migration
                migration.up(self.client)

                # Record migration
                checksum = self._calculate_checksum(migration)
                sql = """
                INSERT INTO _migrations.migrations (version, name, checksum, applied_at)
                VALUES (?, ?, ?, ?)
                """
                now = datetime.now(timezone.utc).isoformat()
                self.client.execute(sql, [migration.version, migration.name, checksum, now])

                logger.info(f"Migration {migration.version} applied successfully")
            except Exception as e:
                logger.error(f"Failed to apply migration {migration.version}: {e}")
                raise

    def rollback(self, target_version: int) -> None:
        """Rollback migrations to target version.

        Args:
            target_version: Target version to rollback to
        """
        current_version = self.get_current_version()

        if target_version >= current_version:
            logger.info(f"Already at or below target version {target_version}")
            return

        # Find migrations to rollback (in reverse order)
        to_rollback = [
            m for m in reversed(self.migrations)
            if m.version > target_version and m.version <= current_version
        ]

        if not to_rollback:
            logger.info(f"No migrations to rollback")
            return

        logger.info(f"Rolling back {len(to_rollback)} migrations: {current_version} -> {target_version}")

        for migration in to_rollback:
            if migration.down is None:
                raise ValueError(f"Cannot rollback migration {migration.version}: no down function")

            logger.info(f"Rolling back migration {migration.version}: {migration.name}")
            try:
                # Rollback migration
                migration.down(self.client)

                # Remove migration record
                sql = "DELETE FROM _migrations.migrations WHERE version = ?"
                self.client.execute(sql, [migration.version])

                logger.info(f"Migration {migration.version} rolled back successfully")
            except Exception as e:
                logger.error(f"Failed to rollback migration {migration.version}: {e}")
                raise

    def _calculate_checksum(self, migration: Migration) -> str:
        """Calculate checksum for migration.

        Args:
            migration: Migration instance

        Returns:
            Checksum string
        """
        import hashlib

        # Simple checksum based on version and name
        content = f"{migration.version}:{migration.name}"
        return hashlib.md5(content.encode()).hexdigest()

