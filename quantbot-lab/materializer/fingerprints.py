"""Fingerprint generation for Parquet files.

This module provides SHA256 fingerprint calculation for Parquet files
to ensure data integrity and enable reproducibility.
"""

import hashlib
import json
from pathlib import Path

import pyarrow.parquet as pq


def calculate_file_fingerprint(file_path: Path) -> str:
    """Calculate SHA256 fingerprint of a Parquet file.

    Args:
        file_path: Path to Parquet file

    Returns:
        SHA256 hex digest of file contents

    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If file is not a valid Parquet file
    """
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    # Read file in chunks to handle large files efficiently
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            sha256_hash.update(chunk)

    return sha256_hash.hexdigest()


def calculate_parquet_fingerprint(file_path: Path) -> str:
    """Calculate SHA256 fingerprint of Parquet file contents (data only).

    This reads the Parquet file and hashes the actual data, which is more
    robust than hashing the file bytes (which can change with compression).

    Args:
        file_path: Path to Parquet file

    Returns:
        SHA256 hex digest of Parquet data

    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If file is not a valid Parquet file
    """
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    try:
        # Read Parquet file
        parquet_file = pq.ParquetFile(file_path)

        # Hash the data by reading all row groups
        sha256_hash = hashlib.sha256()

        # Hash schema
        schema_bytes = str(parquet_file.schema_arrow).encode("utf-8")
        sha256_hash.update(schema_bytes)

        # Hash data from each row group
        for i in range(parquet_file.num_row_groups):
            row_group = parquet_file.read_row_group(i)
            # Convert to bytes representation using deterministic JSON serialization
            df = row_group.to_pandas()
            # Use json.dumps with sort_keys=True for deterministic ordering
            records = df.to_dict(orient="records")
            batch_bytes = json.dumps(records, sort_keys=True, default=str).encode("utf-8")
            sha256_hash.update(batch_bytes)

        return sha256_hash.hexdigest()
    except Exception as e:
        raise ValueError(f"Invalid Parquet file {file_path}: {e}") from e


def verify_fingerprint(file_path: Path, expected_fingerprint: str) -> bool:
    """Verify file fingerprint matches expected value.

    Args:
        file_path: Path to Parquet file
        expected_fingerprint: Expected SHA256 fingerprint

    Returns:
        True if fingerprints match, False otherwise

    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If file is not a valid Parquet file
    """
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    actual_fingerprint = calculate_parquet_fingerprint(file_path)
    return actual_fingerprint == expected_fingerprint

