"""Data Access Layer (DAL) for QuantBot Backtesting Lab.

This package implements the Repository Pattern for database access.
All database interactions go through repositories, isolating schema
and backend changes from application logic.

Architecture:
- DAL (Data Access Layer) - The architectural layer
- Repository Pattern - The design pattern used within DAL
- Repositories - Domain-specific data access classes

Usage:
    from dal import CandlesRepository, AlertsRepository
    
    candles_repo = CandlesRepository()
    candles_repo.connect()
    candles = candles_repo.get_candles(...)
"""

from dal.adapters import (
    ResultsRepositoryAdapter,
    ResultsSinkAdapter,
    RunsRepositoryAdapter,
)
from dal.alerts_repository import AlertsRepository
from dal.base import BaseRepository
from dal.candles_repository import CandlesRepository
from dal.connection_pool import ConnectionPool, RetryableConnectionPool, retry_on_failure
from dal.migrations import Migration, MigrationManager  # noqa: F401
from dal.results_repository import ResultsRepository
from dal.runs_repository import RunsRepository
from dal.trials_repository import TrialsRepository

__all__ = [
    # Repositories
    "CandlesRepository",
    "AlertsRepository",
    "RunsRepository",
    "ResultsRepository",
    "TrialsRepository",
    "BaseRepository",
    # Connection Pooling
    "ConnectionPool",
    "RetryableConnectionPool",
    "retry_on_failure",
    # Migrations
    "Migration",
    "MigrationManager",
    # Adapters
    "RunsRepositoryAdapter",
    "ResultsRepositoryAdapter",
    "ResultsSinkAdapter",
]


