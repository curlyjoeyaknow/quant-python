"""Materializer layer for immutable Parquet file creation.

This module handles data materialization:
- Pull data slices from adapters
- Write immutable Parquet inputs with fingerprints
- Generate artifacts.json manifest
"""

