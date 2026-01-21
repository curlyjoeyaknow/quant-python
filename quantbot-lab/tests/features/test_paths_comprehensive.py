"""Comprehensive tests for path metrics to increase coverage."""

import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from features.paths import PathMetricsComputer


class TestPathMetricsComputerComprehensive:
    """Comprehensive tests for PathMetricsComputer."""

    def test_compute_drawdown_paths_with_mint(self):
        """Test drawdown paths with mint column."""
        computer = PathMetricsComputer()
        
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc).tolist() * 2,
            "mint": ["token1"] * 10 + ["token2"] * 10,
            "close": [100, 105, 110, 108, 102, 98, 95, 97, 99, 101] * 2,
        })
        
        result = computer.compute_drawdown_paths(df, mint_column="mint")
        
        assert len(result) == 20
        assert "mint" in result.columns

    def test_compute_volatility_paths_with_mint(self):
        """Test volatility paths with mint column."""
        computer = PathMetricsComputer()
        
        timestamps = pd.date_range("2024-01-01", periods=30, freq="5min", tz=timezone.utc)
        df = pd.DataFrame({
            "timestamp": timestamps.tolist() * 2,
            "mint": ["token1"] * 30 + ["token2"] * 30,
            "close": list(range(100, 130)) + list(range(200, 230)),
        })
        
        result = computer.compute_volatility_paths(df, mint_column="mint", window=10)
        
        assert len(result) == 60
        assert "mint" in result.columns

    def test_compute_price_paths_with_mint(self):
        """Test price paths with mint column."""
        computer = PathMetricsComputer()
        
        timestamps = pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc)
        df = pd.DataFrame({
            "timestamp": timestamps.tolist() * 2,
            "mint": ["token1"] * 10 + ["token2"] * 10,
            "close": list(range(100, 110)) + list(range(200, 210)),
        })
        
        result = computer.compute_price_paths(df, mint_column="mint")
        
        assert len(result) == 20
        assert "mint" in result.columns

    def test_compute_all_paths_empty(self):
        """Test computing all paths with empty DataFrame."""
        computer = PathMetricsComputer()
        
        df = pd.DataFrame()
        result = computer.compute_all_paths(df)
        
        assert result.empty

    def test_write_paths_custom_schema_version(self):
        """Test writing paths with custom schema version."""
        computer = PathMetricsComputer()
        
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=10, freq="5min", tz=timezone.utc),
            "drawdown": [-0.05] * 10,
            "volatility": [0.02] * 10,
        })
        
        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "paths.parquet"
            result = computer.write_paths(df, output_file, schema_version="2.0")
            
            assert result["schema_version"] == "2.0"
            assert output_file.exists()

