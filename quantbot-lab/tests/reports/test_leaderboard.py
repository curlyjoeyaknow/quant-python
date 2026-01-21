"""Tests for leaderboard module."""

import tempfile
from pathlib import Path

import pandas as pd
import pytest

from reports.leaderboard import (
    TruthLeaderboard,
    generate_leaderboard_from_truth_file,
)


class TestTruthLeaderboard:
    """Tests for TruthLeaderboard class."""

    def test_generate_leaderboard(self):
        """Test generating leaderboard."""
        leaderboard = TruthLeaderboard()

        truth_df = pd.DataFrame({
            "caller_name": ["caller1", "caller1", "caller2", "caller2"],
            "hit_2x": [True, True, False, True],
            "hit_3x": [True, False, False, False],
            "hit_4x": [False, False, False, False],
            "hit_5x": [False, False, False, False],
            "hit_10x": [False, False, False, False],
            "max_multiple": [2.5, 2.0, 1.5, 2.2],
            "time_to_2x": [3600.0, 7200.0, None, 5400.0],
            "max_drawdown": [-0.1, -0.2, -0.15, -0.12],
            "num_transitions": [2, 1, 0, 1],
        })

        result = leaderboard.generate_leaderboard(truth_df)

        assert len(result) == 2
        assert "rank" in result.columns
        assert "caller_name" in result.columns
        assert result.iloc[0]["rank"] == 1

    def test_generate_leaderboard_empty(self):
        """Test generating leaderboard from empty data."""
        leaderboard = TruthLeaderboard()
        result = leaderboard.generate_leaderboard(pd.DataFrame())
        assert result.empty

    def test_generate_leaderboard_top_n(self):
        """Test generating leaderboard with top N limit."""
        leaderboard = TruthLeaderboard()

        truth_df = pd.DataFrame({
            "caller_name": [f"caller{i}" for i in range(5)],
            "hit_2x": [True] * 5,
            "hit_3x": [False] * 5,
            "hit_4x": [False] * 5,
            "hit_5x": [False] * 5,
            "hit_10x": [False] * 5,
            "max_multiple": [2.0 + i * 0.1 for i in range(5)],
            "time_to_2x": [3600.0] * 5,
            "time_to_3x": [None] * 5,
            "max_drawdown": [-0.1] * 5,
            "num_transitions": [1] * 5,
        })

        result = leaderboard.generate_leaderboard(truth_df, top_n=3)
        assert len(result) == 3

    def test_generate_leaderboard_custom_sort(self):
        """Test generating leaderboard with custom sort metric."""
        leaderboard = TruthLeaderboard()

        truth_df = pd.DataFrame({
            "caller_name": ["caller1", "caller2"],
            "hit_2x": [True, True],
            "hit_3x": [False, True],
            "hit_4x": [False, False],
            "hit_5x": [False, False],
            "hit_10x": [False, False],
            "max_multiple": [2.0, 3.0],
            "time_to_2x": [3600.0, 1800.0],
            "time_to_3x": [None, 5400.0],
            "max_drawdown": [-0.1, -0.15],
            "num_transitions": [1, 2],
        })

        result = leaderboard.generate_leaderboard(truth_df, sort_by="hit_3x_rate")
        assert len(result) == 2

    def test_compare_callers(self):
        """Test comparing two callers."""
        leaderboard = TruthLeaderboard()

        truth_df = pd.DataFrame({
            "caller_name": ["caller1", "caller1", "caller2", "caller2"],
            "hit_2x": [True, True, False, True],
            "hit_3x": [True, False, False, False],
            "hit_4x": [False, False, False, False],
            "hit_5x": [False, False, False, False],
            "hit_10x": [False, False, False, False],
            "max_multiple": [2.5, 2.0, 1.5, 2.2],
            "time_to_2x": [3600.0, 7200.0, None, 5400.0],
            "max_drawdown": [-0.1, -0.2, -0.15, -0.12],
            "num_transitions": [2, 1, 0, 1],
        })

        comparison = leaderboard.compare_callers(truth_df, "caller1", "caller2")

        assert "caller1" in comparison
        assert "caller2" in comparison
        assert "caller1_metrics" in comparison
        assert "caller2_metrics" in comparison
        assert "differences" in comparison

    def test_compare_callers_not_found(self):
        """Test comparing callers when one doesn't exist."""
        leaderboard = TruthLeaderboard()

        truth_df = pd.DataFrame({
            "caller_name": ["caller1"],
            "hit_2x": [True],
            "hit_3x": [False],
            "hit_4x": [False],
            "hit_5x": [False],
            "hit_10x": [False],
            "max_multiple": [2.0],
            "time_to_2x": [3600.0],
            "time_to_3x": [None],
            "max_drawdown": [-0.1],
            "num_transitions": [1],
        })

        comparison = leaderboard.compare_callers(truth_df, "caller1", "nonexistent")
        assert "error" in comparison

    def test_get_top_callers(self):
        """Test getting top N callers."""
        leaderboard = TruthLeaderboard()

        truth_df = pd.DataFrame({
            "caller_name": [f"caller{i}" for i in range(5)],
            "hit_2x": [True] * 5,
            "hit_3x": [False] * 5,
            "hit_4x": [False] * 5,
            "hit_5x": [False] * 5,
            "hit_10x": [False] * 5,
            "max_multiple": [2.0 + i * 0.1 for i in range(5)],
            "time_to_2x": [3600.0] * 5,
            "time_to_3x": [None] * 5,
            "max_drawdown": [-0.1] * 5,
            "num_transitions": [1] * 5,
        })

        top_callers = leaderboard.get_top_callers(truth_df, top_n=3)
        assert len(top_callers) == 3
        assert isinstance(top_callers, list)

    def test_generate_leaderboard_summary(self):
        """Test generating leaderboard summary."""
        leaderboard = TruthLeaderboard()

        truth_df = pd.DataFrame({
            "caller_name": ["caller1", "caller2"],
            "hit_2x": [True, True],
            "hit_3x": [False, False],
            "hit_4x": [False, False],
            "hit_5x": [False, False],
            "hit_10x": [False, False],
            "max_multiple": [2.0, 2.5],
            "time_to_2x": [3600.0, 1800.0],
            "time_to_3x": [None, None],
            "max_drawdown": [-0.1, -0.15],
            "num_transitions": [1, 2],
        })

        summary = leaderboard.generate_leaderboard_summary(truth_df, top_n=2)

        assert isinstance(summary, str)
        assert "Truth Leaderboard" in summary
        assert "caller1" in summary or "caller2" in summary

    def test_generate_leaderboard_summary_empty(self):
        """Test generating summary from empty data."""
        leaderboard = TruthLeaderboard()
        summary = leaderboard.generate_leaderboard_summary(pd.DataFrame())
        assert summary == "No data available for leaderboard"


class TestGenerateLeaderboardFromTruthFile:
    """Tests for generate_leaderboard_from_truth_file function."""

    def test_generate_leaderboard_from_truth_file(self):
        """Test generating leaderboard from truth file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create truth file
            truth_file = Path(tmpdir) / "truth.parquet"
            truth_df = pd.DataFrame({
                "caller_name": ["caller1", "caller2"],
                "hit_2x": [True, True],
                "hit_3x": [False, False],
                "hit_4x": [False, False],
                "hit_5x": [False, False],
                "hit_10x": [False, False],
                "max_multiple": [2.0, 2.5],
                "time_to_2x": [3600.0, 1800.0],
                "time_to_3x": [None, None],
                "max_drawdown": [-0.1, -0.15],
                "num_transitions": [1, 2],
            })
            truth_df.to_parquet(truth_file)

            output_file = Path(tmpdir) / "leaderboard.parquet"

            leaderboard = generate_leaderboard_from_truth_file(
                truth_file, output_file, top_n=2
            )

            assert len(leaderboard) == 2
            assert output_file.exists()

    def test_generate_leaderboard_from_truth_file_no_output(self):
        """Test generating leaderboard without output file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            truth_file = Path(tmpdir) / "truth.parquet"
            truth_df = pd.DataFrame({
                "caller_name": ["caller1"],
                "hit_2x": [True],
                "hit_3x": [False],
                "hit_4x": [False],
                "hit_5x": [False],
                "hit_10x": [False],
                "max_multiple": [2.0],
                "time_to_2x": [3600.0],
                "max_drawdown": [-0.1],
                "num_transitions": [1],
            })
            truth_df.to_parquet(truth_file)

            leaderboard = generate_leaderboard_from_truth_file(truth_file, None)
            assert len(leaderboard) == 1

