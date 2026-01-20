"""Configuration schema and management."""

import os
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings


class ClickHouseConfig(BaseModel):
    """ClickHouse connection configuration."""

    host: str = Field(default="localhost", description="ClickHouse host")
    port: int = Field(default=8123, description="ClickHouse port")
    database: str = Field(default="default", description="ClickHouse database")
    username: Optional[str] = Field(None, description="ClickHouse username")
    password: Optional[str] = Field(None, description="ClickHouse password")
    secure: bool = Field(default=False, description="Use secure connection")


class DuckDBConfig(BaseModel):
    """DuckDB configuration."""

    database_path: Optional[str] = Field(None, description="Path to DuckDB database file")
    read_only: bool = Field(default=True, description="Read-only mode")


class LoggingConfig(BaseModel):
    """Logging configuration."""

    level: str = Field(default="INFO", description="Log level: DEBUG, INFO, WARNING, ERROR")
    format: str = Field(
        default="json", description="Log format: 'json' for structured, 'text' for human-readable"
    )
    file: Optional[str] = Field(None, description="Log file path (optional)")


class AppConfig(BaseSettings):
    """Application configuration."""

    # Environment
    environment: str = Field(default="dev", description="Environment: dev, prod")

    # Data sources
    clickhouse: ClickHouseConfig = Field(default_factory=ClickHouseConfig)
    duckdb: DuckDBConfig = Field(default_factory=DuckDBConfig)

    # Logging
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    # Paths
    runs_dir: Path = Field(default=Path("./runs"), description="Directory for backtest runs")
    artifacts_dir: Path = Field(
        default=Path("./artifacts"), description="Directory for materialized artifacts"
    )

    class Config:
        """Pydantic settings configuration."""

        env_prefix = "QUANTBOT_"
        env_nested_delimiter = "__"
        case_sensitive = False


def load_config() -> AppConfig:
    """Load configuration from environment variables and defaults."""
    return AppConfig()


def setup_logging(config: LoggingConfig) -> None:
    """Set up logging based on configuration."""
    import logging
    import sys

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, config.level.upper()))

    # Remove existing handlers
    root_logger.handlers.clear()

    # Create formatter
    if config.format == "json":
        import json
        import logging

        class JSONFormatter(logging.Formatter):
            """JSON formatter for structured logging."""

            def format(self, record: logging.LogRecord) -> str:
                log_data = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "level": record.levelname,
                    "logger": record.name,
                    "message": record.getMessage(),
                }
                if record.exc_info:
                    log_data["exception"] = self.formatException(record.exc_info)
                return json.dumps(log_data)

        formatter = JSONFormatter()
    else:
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # File handler (if configured)
    if config.file:
        file_handler = logging.FileHandler(config.file)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)


# Import datetime for JSON formatter
from datetime import datetime, timezone

