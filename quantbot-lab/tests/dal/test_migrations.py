"""Tests for migration system."""

import tempfile
from pathlib import Path

import pytest

from adapters.duckdb_writer import DuckDBWriter
from dal.migrations import Migration, MigrationManager


def test_migration_registration():
    """Test registering migrations."""
    client = DuckDBWriter(database_path=":memory:")
    client.connect()

    manager = MigrationManager(client)

    def up_func(client):
        client.execute("CREATE TABLE test (id INTEGER)")

    def down_func(client):
        client.execute("DROP TABLE test")

    migration = Migration(version=1, name="test", up=up_func, down=down_func)
    manager.register(migration)

    assert len(manager.migrations) == 1
    assert manager.migrations[0].version == 1


def test_migration_duplicate_version():
    """Test that duplicate migration versions are rejected."""
    client = DuckDBWriter(database_path=":memory:")
    client.connect()

    manager = MigrationManager(client)

    def up_func(client):
        pass

    migration1 = Migration(version=1, name="test1", up=up_func)
    migration2 = Migration(version=1, name="test2", up=up_func)

    manager.register(migration1)

    with pytest.raises(ValueError, match="already registered"):
        manager.register(migration2)


def test_migration_apply():
    """Test applying migrations."""
    import os
    fd, db_path = tempfile.mkstemp(suffix=".duckdb")
    os.close(fd)
    os.unlink(db_path)  # Remove file so DuckDB can create it fresh

    try:
        client = DuckDBWriter(database_path=db_path)
        client.connect()

        manager = MigrationManager(client)

        def up_func(client):
            client.execute("CREATE TABLE test (id INTEGER)")

        migration = Migration(version=1, name="test", up=up_func)
        manager.register(migration)

        # Apply migration
        manager.migrate()

        # Verify migration was applied
        assert manager.get_current_version() == 1

        # Verify table was created by querying it
        result = client.query("SELECT * FROM test LIMIT 1")
        # If table exists, query succeeds (even if empty)
        assert result is not None

    finally:
        Path(db_path).unlink(missing_ok=True)


def test_migration_rollback():
    """Test rolling back migrations."""
    import os
    fd, db_path = tempfile.mkstemp(suffix=".duckdb")
    os.close(fd)
    os.unlink(db_path)  # Remove file so DuckDB can create it fresh

    try:
        client = DuckDBWriter(database_path=db_path)
        client.connect()

        manager = MigrationManager(client)

        def up_func(client):
            client.execute("CREATE TABLE test (id INTEGER)")

        def down_func(client):
            client.execute("DROP TABLE test")

        migration = Migration(version=1, name="test", up=up_func, down=down_func)
        manager.register(migration)

        # Apply migration
        manager.migrate()
        assert manager.get_current_version() == 1

        # Rollback migration
        manager.rollback(0)
        assert manager.get_current_version() == 0

        # Verify table was dropped by trying to query it (should fail)
        with pytest.raises(Exception):  # DuckDB will raise an error if table doesn't exist
            client.query("SELECT * FROM test LIMIT 1")

    finally:
        Path(db_path).unlink(missing_ok=True)

