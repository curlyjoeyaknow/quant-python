"""Base classes and interfaces for data adapters.

This module provides abstract base classes and common utilities
for read-only data adapters.
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional

import pandas as pd
from datetime import datetime

from contracts.schemas import CoverageReport


class Reader(ABC):
    """Abstract base class for read-only data adapters."""

    @abstractmethod
    def connect(self) -> None:
        """Establish connection to data source."""
        pass

    @abstractmethod
    def close(self) -> None:
        """Close connection to data source."""
        pass

    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()


def retry_on_error(max_retries: int = 3, delay: float = 1.0):
    """Decorator for retrying operations on error.

    Args:
        max_retries: Maximum number of retry attempts
        delay: Delay between retries in seconds
    """
    import time
    from functools import wraps

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_retries - 1:
                        time.sleep(delay * (2 ** attempt))  # Exponential backoff
                    else:
                        raise last_exception
            return None

        return wrapper

    return decorator


