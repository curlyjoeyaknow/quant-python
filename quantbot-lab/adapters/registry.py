"""Adapter registry for managing and discovering adapters.

This module provides a registry pattern for adapters, enabling
dynamic discovery and extension of adapter types.
"""

from typing import Dict, Type, Optional

from adapters.base import Reader


class AdapterRegistry:
    """Registry for adapter classes."""

    _registry: Dict[str, Type[Reader]] = {}

    @classmethod
    def register(cls, name: str, adapter_class: Type[Reader]) -> None:
        """Register an adapter class.

        Args:
            name: Adapter name (e.g., 'clickhouse', 'duckdb')
            adapter_class: Adapter class that inherits from Reader
        """
        if not issubclass(adapter_class, Reader):
            raise TypeError(f"Adapter {name} must inherit from Reader")
        cls._registry[name] = adapter_class

    @classmethod
    def get(cls, name: str) -> Optional[Type[Reader]]:
        """Get an adapter class by name.

        Args:
            name: Adapter name

        Returns:
            Adapter class or None if not found
        """
        return cls._registry.get(name)

    @classmethod
    def list_adapters(cls) -> list[str]:
        """List all registered adapter names.

        Returns:
            List of adapter names
        """
        return list(cls._registry.keys())

    @classmethod
    def create(cls, name: str, **kwargs) -> Reader:
        """Create an adapter instance.

        Args:
            name: Adapter name
            **kwargs: Arguments to pass to adapter constructor

        Returns:
            Adapter instance

        Raises:
            ValueError: If adapter not found
        """
        adapter_class = cls.get(name)
        if adapter_class is None:
            raise ValueError(f"Adapter '{name}' not found. Available: {cls.list_adapters()}")
        return adapter_class(**kwargs)


# Auto-register built-in adapters
from adapters.clickhouse_reader import ClickHouseReader
from adapters.duckdb_reader import DuckDBReader

AdapterRegistry.register("clickhouse", ClickHouseReader)
AdapterRegistry.register("duckdb", DuckDBReader)

