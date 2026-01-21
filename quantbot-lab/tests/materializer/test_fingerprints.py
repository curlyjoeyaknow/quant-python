"""Tests for fingerprint generation."""

import tempfile
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from materializer.fingerprints import (
    calculate_file_fingerprint,
    calculate_parquet_fingerprint,
    verify_fingerprint,
)


class TestFingerprints:
    """Tests for fingerprint generation."""

    def test_calculate_file_fingerprint(self):
        """Test calculating file fingerprint."""
        with tempfile.NamedTemporaryFile(mode="wb", delete=False, suffix=".parquet") as f:
            f.write(b"test data")
            temp_path = Path(f.name)

        try:
            fingerprint = calculate_file_fingerprint(temp_path)
            assert isinstance(fingerprint, str)
            assert len(fingerprint) == 64  # SHA256 hex digest length
        finally:
            temp_path.unlink()

    def test_calculate_file_fingerprint_not_found(self):
        """Test calculating fingerprint for non-existent file."""
        with pytest.raises(FileNotFoundError):
            calculate_file_fingerprint(Path("/nonexistent/file.parquet"))

    def test_calculate_parquet_fingerprint(self):
        """Test calculating Parquet fingerprint."""
        data = pa.table({"id": ["1", "2"], "value": [100.0, 200.0]})

        with tempfile.NamedTemporaryFile(suffix=".parquet", delete=False) as f:
            pq.write_table(data, f.name)
            temp_path = Path(f.name)

        try:
            fingerprint = calculate_parquet_fingerprint(temp_path)
            assert isinstance(fingerprint, str)
            assert len(fingerprint) == 64  # SHA256 hex digest length
        finally:
            temp_path.unlink()

    def test_calculate_parquet_fingerprint_deterministic(self):
        """Test that same data produces same fingerprint."""
        data = pa.table({"id": ["1", "2"], "value": [100.0, 200.0]})

        with tempfile.NamedTemporaryFile(suffix=".parquet", delete=False) as f1:
            pq.write_table(data, f1.name)
            temp_path1 = Path(f1.name)

        with tempfile.NamedTemporaryFile(suffix=".parquet", delete=False) as f2:
            pq.write_table(data, f2.name)
            temp_path2 = Path(f2.name)

        try:
            fingerprint1 = calculate_parquet_fingerprint(temp_path1)
            fingerprint2 = calculate_parquet_fingerprint(temp_path2)
            assert fingerprint1 == fingerprint2
        finally:
            temp_path1.unlink()
            temp_path2.unlink()

    def test_calculate_parquet_fingerprint_not_found(self):
        """Test calculating fingerprint for non-existent file."""
        with pytest.raises(FileNotFoundError):
            calculate_parquet_fingerprint(Path("/nonexistent/file.parquet"))

    def test_calculate_parquet_fingerprint_invalid_file(self):
        """Test calculating fingerprint for invalid Parquet file."""
        with tempfile.NamedTemporaryFile(mode="wb", delete=False, suffix=".parquet") as f:
            f.write(b"not a parquet file")
            temp_path = Path(f.name)

        try:
            with pytest.raises(ValueError, match="Invalid Parquet file"):
                calculate_parquet_fingerprint(temp_path)
        finally:
            temp_path.unlink()

    def test_verify_fingerprint_match(self):
        """Test verifying matching fingerprint."""
        data = pa.table({"id": ["1", "2"], "value": [100.0, 200.0]})

        with tempfile.NamedTemporaryFile(suffix=".parquet", delete=False) as f:
            pq.write_table(data, f.name)
            temp_path = Path(f.name)

        try:
            fingerprint = calculate_parquet_fingerprint(temp_path)
            assert verify_fingerprint(temp_path, fingerprint) is True
        finally:
            temp_path.unlink()

    def test_verify_fingerprint_mismatch(self):
        """Test verifying mismatched fingerprint."""
        data = pa.table({"id": ["1", "2"], "value": [100.0, 200.0]})

        with tempfile.NamedTemporaryFile(suffix=".parquet", delete=False) as f:
            pq.write_table(data, f.name)
            temp_path = Path(f.name)

        try:
            wrong_fingerprint = "a" * 64  # Wrong fingerprint
            assert verify_fingerprint(temp_path, wrong_fingerprint) is False
        finally:
            temp_path.unlink()

    def test_verify_fingerprint_not_found(self):
        """Test verifying fingerprint for non-existent file."""
        with pytest.raises(FileNotFoundError):
            verify_fingerprint(Path("/nonexistent/file.parquet"), "abc123")

    def test_calculate_parquet_fingerprint_multiple_row_groups(self):
        """Test calculating fingerprint for Parquet file with multiple row groups."""
        # Create data
        df1 = pd.DataFrame({"id": ["1", "2"], "value": [100.0, 200.0]})
        df2 = pd.DataFrame({"id": ["3", "4"], "value": [300.0, 400.0]})

        with tempfile.NamedTemporaryFile(suffix=".parquet", delete=False) as f:
            # Write with row group size to force multiple row groups
            table1 = pa.Table.from_pandas(df1)
            table2 = pa.Table.from_pandas(df2)
            combined_table = pa.concat_tables([table1, table2])
            pq.write_table(combined_table, f.name, row_group_size=1)
            temp_path = Path(f.name)

        try:
            fingerprint = calculate_parquet_fingerprint(temp_path)
            assert isinstance(fingerprint, str)
            assert len(fingerprint) == 64
        finally:
            temp_path.unlink()

