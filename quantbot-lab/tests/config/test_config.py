"""Tests for configuration management."""

import os
import pytest

from config.config import (
    AppConfig,
    ClickHouseConfig,
    DuckDBConfig,
    LoggingConfig,
    load_config,
    setup_logging,
)


class TestClickHouseConfig:
    """Tests for ClickHouseConfig."""

    def test_default_values(self):
        """Test default configuration values."""
        config = ClickHouseConfig()
        assert config.host == "localhost"
        assert config.port == 8123
        assert config.database == "default"
        assert config.secure is False

    def test_custom_values(self):
        """Test custom configuration values."""
        config = ClickHouseConfig(
            host="remote.host",
            port=9000,
            database="mydb",
            username="user",
            password="pass",
            secure=True,
        )
        assert config.host == "remote.host"
        assert config.port == 9000
        assert config.username == "user"
        assert config.secure is True


class TestDuckDBConfig:
    """Tests for DuckDBConfig."""

    def test_default_values(self):
        """Test default configuration values."""
        config = DuckDBConfig()
        assert config.database_path is None
        assert config.read_only is True

    def test_custom_values(self):
        """Test custom configuration values."""
        config = DuckDBConfig(database_path="/path/to/db.duckdb", read_only=False)
        assert config.database_path == "/path/to/db.duckdb"
        assert config.read_only is False


class TestLoggingConfig:
    """Tests for LoggingConfig."""

    def test_default_values(self):
        """Test default configuration values."""
        config = LoggingConfig()
        assert config.level == "INFO"
        assert config.format == "json"
        assert config.file is None

    def test_custom_values(self):
        """Test custom configuration values."""
        config = LoggingConfig(level="DEBUG", format="text", file="/tmp/app.log")
        assert config.level == "DEBUG"
        assert config.format == "text"
        assert config.file == "/tmp/app.log"


class TestAppConfig:
    """Tests for AppConfig."""

    def test_default_values(self):
        """Test default configuration values."""
        config = AppConfig()
        assert config.environment == "dev"
        assert isinstance(config.clickhouse, ClickHouseConfig)
        assert isinstance(config.duckdb, DuckDBConfig)
        assert isinstance(config.logging, LoggingConfig)

    def test_load_config(self):
        """Test loading configuration."""
        config = load_config()
        assert isinstance(config, AppConfig)

    def test_env_var_override(self):
        """Test environment variable override."""
        os.environ["QUANTBOT_ENVIRONMENT"] = "prod"
        os.environ["QUANTBOT_CLICKHOUSE__HOST"] = "prod.host"
        
        try:
            config = load_config()
            assert config.environment == "prod"
            assert config.clickhouse.host == "prod.host"
        finally:
            del os.environ["QUANTBOT_ENVIRONMENT"]
            del os.environ["QUANTBOT_CLICKHOUSE__HOST"]


class TestSetupLogging:
    """Tests for setup_logging."""

    def test_setup_logging_json(self):
        """Test setting up JSON logging."""
        config = LoggingConfig(level="DEBUG", format="json")
        setup_logging(config)
        
        import logging
        logger = logging.getLogger()
        assert logger.level == logging.DEBUG

    def test_setup_logging_text(self):
        """Test setting up text logging."""
        config = LoggingConfig(level="INFO", format="text")
        setup_logging(config)
        
        import logging
        logger = logging.getLogger()
        assert logger.level == logging.INFO

    def test_setup_logging_with_file(self, tmp_path):
        """Test setting up logging with file output."""
        log_file = tmp_path / "test.log"
        config = LoggingConfig(level="INFO", format="text", file=str(log_file))
        setup_logging(config)
        
        import logging
        logger = logging.getLogger()
        logger.info("Test message")
        
        # Check file was created
        assert log_file.exists()

