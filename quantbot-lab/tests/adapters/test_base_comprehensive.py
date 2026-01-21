"""Comprehensive tests for adapter base classes."""

import pytest
import threading
import time
from unittest.mock import Mock, MagicMock

from adapters.base import Reader, ConnectionPool


class TestReader:
    """Tests for Reader abstract base class."""

    def test_reader_is_abstract(self):
        """Test that Reader cannot be instantiated directly."""
        with pytest.raises(TypeError):
            Reader()

    def test_reader_context_manager(self):
        """Test Reader as context manager."""
        class TestReader(Reader):
            def connect(self):
                self.connected = True
            
            def close(self):
                self.connected = False

        reader = TestReader()
        assert not hasattr(reader, 'connected')
        
        with reader:
            assert reader.connected is True
        
        assert reader.connected is False


class TestConnectionPool:
    """Tests for ConnectionPool."""

    def test_pool_initialization(self):
        """Test pool initialization."""
        factory = Mock(return_value=Mock())
        pool = ConnectionPool(factory, pool_size=5, max_overflow=10, timeout=30.0)
        
        assert pool._pool_size == 5
        assert pool._max_overflow == 10
        assert pool._timeout == 30.0
        assert pool._current_size == 0
        assert pool._closed is False

    def test_get_connection_creates_new(self):
        """Test getting connection creates new connection."""
        factory = Mock(return_value=Mock())
        pool = ConnectionPool(factory, pool_size=2)
        
        conn = pool.get_connection()
        assert conn is not None
        assert factory.call_count == 1
        assert pool._current_size == 1

    def test_return_connection(self):
        """Test returning connection to pool."""
        factory = Mock(return_value=Mock())
        pool = ConnectionPool(factory, pool_size=2)
        
        conn = pool.get_connection()
        pool.return_connection(conn)
        
        # Should be able to get it back
        conn2 = pool.get_connection()
        assert conn2 == conn
        assert factory.call_count == 1  # Reused, not created new

    def test_pool_size_limit(self):
        """Test pool respects size limit."""
        factory = Mock(return_value=Mock())
        pool = ConnectionPool(factory, pool_size=2, max_overflow=0)
        
        conn1 = pool.get_connection()
        conn2 = pool.get_connection()
        
        # Should create 2 connections
        assert pool._current_size == 2
        
        # Return them
        pool.return_connection(conn1)
        pool.return_connection(conn2)
        
        # Get them back - should reuse
        conn3 = pool.get_connection()
        conn4 = pool.get_connection()
        
        assert factory.call_count == 2  # Only 2 created

    def test_max_overflow(self):
        """Test max overflow connections."""
        factory = Mock(return_value=Mock())
        pool = ConnectionPool(factory, pool_size=2, max_overflow=2)
        
        # Get more than pool_size
        conn1 = pool.get_connection()
        conn2 = pool.get_connection()
        conn3 = pool.get_connection()  # Overflow
        conn4 = pool.get_connection()  # Overflow
        
        assert pool._current_size == 4
        assert factory.call_count == 4

    def test_timeout(self):
        """Test connection timeout."""
        factory = Mock(return_value=Mock())
        pool = ConnectionPool(factory, pool_size=1, max_overflow=0, timeout=0.1)
        
        # Fill the pool
        conn1 = pool.get_connection()
        
        # Try to get another - should timeout
        with pytest.raises(RuntimeError, match="timeout"):
            pool.get_connection()

    def test_close_all_pool(self):
        """Test closing pool."""
        factory = Mock(return_value=Mock())
        pool = ConnectionPool(factory, pool_size=2)
        
        conn = pool.get_connection()
        pool.close_all()
        
        assert pool._closed is True
        with pytest.raises(RuntimeError, match="closed"):
            pool.get_connection()

    def test_close_all_with_connections(self):
        """Test closing pool with active connections."""
        factory = Mock(return_value=Mock())
        pool = ConnectionPool(factory, pool_size=2)
        
        conn = pool.get_connection()
        pool.close_all()
        
        # Should close all connections
        assert pool._current_size == 0

    def test_thread_safety(self):
        """Test thread safety of connection pool."""
        factory = Mock(return_value=Mock())
        pool = ConnectionPool(factory, pool_size=5, max_overflow=5)
        
        connections = []
        errors = []
        
        def get_conn():
            try:
                conn = pool.get_connection()
                connections.append(conn)
                time.sleep(0.01)
                pool.return_connection(conn)
            except Exception as e:
                errors.append(e)
        
        # Create multiple threads
        threads = [threading.Thread(target=get_conn) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        # Should have no errors
        assert len(errors) == 0
        assert len(connections) == 10

    def test_return_connection_when_pool_full(self):
        """Test returning connection when pool is full."""
        factory = Mock(return_value=Mock())
        pool = ConnectionPool(factory, pool_size=1, max_overflow=0)
        
        conn1 = pool.get_connection()
        # Pool is full, returning should handle gracefully
        pool.return_connection(conn1)
        
        # Should be able to get it back
        conn2 = pool.get_connection()
        assert conn2 == conn1

