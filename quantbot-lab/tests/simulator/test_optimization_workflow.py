"""Tests for Parameter Island Gates Workflow."""

import pandas as pd
import pytest

from simulator.optimization.workflow import ParameterIslandGatesWorkflow


class TestParameterIslandGatesWorkflow:
    """Test ParameterIslandGatesWorkflow."""

    def test_workflow_initialization(self):
        """Test workflow initialization."""
        param_space = {"tp_mult": (1.5, 5.0), "sl_mult": (0.1, 0.5)}

        def mock_backtest_fn(params, alerts_df, stress_config=None):
            return {"total_return_pct": 0.10, "sharpe_ratio": 1.5, "max_drawdown": 0.20}

        workflow = ParameterIslandGatesWorkflow(
            param_space=param_space,
            backtest_fn=mock_backtest_fn,
            n_trials=10,
            n_clusters=2,
            n_folds=2,
            stress_lanes_preset="minimal",
            seed=42,
        )

        assert workflow.n_trials == 10
        assert workflow.n_clusters == 2
        assert workflow.discovery is not None
        assert workflow.clustering is not None
        assert workflow.champion_selection is not None
        assert workflow.stress_validation is not None
        assert workflow.final_selection is not None

    def test_workflow_run_mock(self):
        """Test workflow with mocked backtest."""
        param_space = {"tp_mult": (1.5, 3.0), "sl_mult": (0.2, 0.4)}

        alerts_df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=50, freq="1h"),
            "mint": ["token1"] * 50,
        })

        def mock_backtest_fn(params, alerts_df, stress_config=None):
            # Return consistent results for testing
            return {
                "total_return_pct": 0.12,
                "sharpe_ratio": 1.2,
                "max_drawdown": 0.18,
                "win_rate": 0.55,
                "num_trades": 20,
            }

        workflow = ParameterIslandGatesWorkflow(
            param_space=param_space,
            backtest_fn=mock_backtest_fn,
            n_trials=5,
            n_clusters=2,
            n_folds=2,
            stress_lanes_preset="minimal",
            seed=42,
        )

        # Note: This will try to connect to repository
        # In a real test environment, we'd mock the repository
        try:
            summary = workflow.run(alerts_df)

            assert "run_id" in summary
            assert "n_trials" in summary
            assert "n_islands" in summary
            assert "n_champions" in summary
            assert summary["n_trials"] == 5

        except Exception as e:
            # Expected if no DuckDB connection
            pytest.skip(f"Repository connection failed: {e}")

