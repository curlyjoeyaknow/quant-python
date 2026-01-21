# Integration Tests

This directory contains integration tests that require actual database instances.

## Setup

Integration tests use Docker Compose to spin up test databases. To run integration tests:

```bash
# Start test databases
docker-compose -f docker-compose.test.yml up -d

# Wait for databases to be ready
sleep 10

# Run integration tests
pytest tests/integration/ -v

# Stop test databases
docker-compose -f docker-compose.test.yml down -v
```

## Test Databases

### ClickHouse
- Host: localhost
- Port: 8123 (HTTP), 9000 (Native)
- Database: test_db
- User: test_user
- Password: test_password

### DuckDB
- File-based database
- Test files created in `/data` volume

## Writing Integration Tests

Integration tests should:
1. Use `pytest.mark.integration` decorator
2. Clean up test data after execution
3. Be idempotent (can run multiple times)
4. Not depend on execution order

Example:

```python
import pytest

@pytest.mark.integration
def test_clickhouse_connection():
    reader = ClickHouseReader(
        host="localhost",
        port=8123,
        database="test_db",
        username="test_user",
        password="test_password"
    )
    with reader:
        # Test operations
        pass
```

## Running Integration Tests

```bash
# Run only integration tests
pytest tests/integration/ -v -m integration

# Skip integration tests (for CI without Docker)
pytest tests/ -v -m "not integration"
```

