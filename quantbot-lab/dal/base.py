"""Base repository for Data Access Layer.

This module provides the base class for all repositories,
implementing common functionality like connection management
and schema discovery.
"""

import logging
from abc import ABC
from typing import Optional

logger = logging.getLogger(__name__)


class BaseRepository(ABC):
    """Base class for all repositories.

    Provides common functionality:
    - Connection management
    - Schema discovery
    - Error handling
    """

    def __init__(self):
        """Initialize base repository."""
        self._connected = False

    def connect(self) -> None:
        """Establish database connections.

        Subclasses should implement connection logic and call
        super().connect() to mark as connected.
        """
        if self._connected:
            return
        self._connected = True
        logger.debug(f"{self.__class__.__name__} connected")

    def close(self) -> None:
        """Close database connections.

        Subclasses should implement cleanup logic and call
        super().close() to mark as disconnected.
        """
        if not self._connected:
            return
        self._connected = False
        logger.debug(f"{self.__class__.__name__} disconnected")

    @property
    def is_connected(self) -> bool:
        """Check if repository is connected."""
        return self._connected

    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()


