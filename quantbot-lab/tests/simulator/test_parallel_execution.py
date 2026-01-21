"""Tests for parallel execution functionality."""

import logging
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from simulator.parallel import ParallelExecutor

logger = logging.getLogger(__name__)


def test_parallel_executor_initialization():
    """Test ParallelExecutor initialization."""
    executor = ParallelExecutor(max_workers=4, use_processes=False)
    
    assert executor.max_workers == 4
    assert executor.use_processes is False
    assert executor.executor_class.__name__ == "ThreadPoolExecutor"


def test_parallel_executor_with_processes():
    """Test ParallelExecutor with process-based execution."""
    executor = ParallelExecutor(max_workers=2, use_processes=True)
    
    assert executor.use_processes is True
    assert executor.executor_class.__name__ == "ProcessPoolExecutor"


def test_parallel_simulation_execution():
    """Test running multiple simulations in parallel."""
    executor = ParallelExecutor(max_workers=2)
    
    # Create mock simulation configs
    configs = [
        {"run_id": "run1", "param": 1},
        {"run_id": "run2", "param": 2},
        {"run_id": "run3", "param": 3},
    ]
    
    def simulator_factory(config):
        """Mock simulator factory."""
        return {
            "run_id": config["run_id"],
            "result": config["param"] * 2,
        }
    
    # Run simulations in parallel
    results = executor.run_parallel_simulations(
        simulation_configs=configs,
        simulator_factory=simulator_factory,
    )
    
    # Verify results
    assert len(results) == 3
    
    # Extract results (discard run_id)
    result_dict = {run_id: result for run_id, result in results}
    
    assert "run1" in result_dict
    assert "run2" in result_dict
    assert "run3" in result_dict
    assert result_dict["run1"]["result"] == 2
    assert result_dict["run2"]["result"] == 4
    assert result_dict["run3"]["result"] == 6


def test_parallel_metrics_computation():
    """Test running multiple metrics in parallel."""
    executor = ParallelExecutor(max_workers=3)
    
    # Create mock data
    trades_df = pd.DataFrame({
        "pnl": [100, -50, 200],
        "pnl_pct": [0.01, -0.005, 0.02],
    })
    events_df = pd.DataFrame({"event_type": ["FILL", "EXIT"]})
    
    # Create mock metric configs
    metric_configs = [
        {"plugin": "Metric1", "params": {}},
        {"plugin": "Metric2", "params": {}},
        {"plugin": "Metric3", "params": {}},
    ]
    
    def metric_factory(name, params):
        """Mock metric factory."""
        mock_metric = MagicMock()
        mock_metric.compute.return_value = {
            f"{name}_value": 1.0,
            f"{name}_score": 0.5,
        }
        return mock_metric
    
    # Run metrics in parallel
    all_metrics = executor.run_parallel_metrics(
        trades_df=trades_df,
        events_df=events_df,
        metric_configs=metric_configs,
        metric_factory=metric_factory,
        initial_capital=10000.0,
    )
    
    # Verify metrics computed
    assert "Metric1_value" in all_metrics
    assert "Metric2_value" in all_metrics
    assert "Metric3_value" in all_metrics


def test_batch_token_processing():
    """Test processing multiple tokens in parallel."""
    executor = ParallelExecutor()
    
    tokens = ["token1", "token2", "token3"]
    
    def processor(token):
        """Mock token processor."""
        return {
            "token": token,
            "candle_count": 100,
            "status": "success",
        }
    
    # Process tokens in parallel
    results = executor.batch_process_tokens(
        tokens=tokens,
        processor=processor,
        max_workers=2,
    )
    
    # Verify results
    assert len(results) == 3
    assert results["token1"]["status"] == "success"
    assert results["token2"]["status"] == "success"
    assert results["token3"]["status"] == "success"


def test_parallel_execution_with_errors():
    """Test parallel execution handles errors gracefully."""
    executor = ParallelExecutor(max_workers=2)
    
    configs = [
        {"run_id": "success", "value": 1},
        {"run_id": "error", "value": None},
    ]
    
    def simulator_factory(config):
        """Factory that raises error for 'error' config."""
        if config["run_id"] == "error":
            raise ValueError("Test error")
        return {"result": config["value"] * 2}
    
    # Run simulations - should handle errors
    results = executor.run_parallel_simulations(
        simulation_configs=configs,
        simulator_factory=simulator_factory,
    )
    
    # Verify results
    assert len(results) == 2
    
    result_dict = {run_id: result for run_id, result in results}
    assert "success" in result_dict
    assert result_dict["success"]["result"] == 2
    assert "error" in result_dict
    assert "error" in result_dict["error"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

