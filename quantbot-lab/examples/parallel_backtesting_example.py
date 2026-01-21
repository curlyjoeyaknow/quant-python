"""Example: Parallel backtesting execution.

This example demonstrates how to run multiple backtests in parallel
for performance optimization.
"""

import logging
from pathlib import Path
from typing import Any, Dict

from contracts.schemas import RunSpec
from simulator.parallel import ParallelExecutor

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def run_parallel_backtests_example():
    """Example: Run multiple backtests in parallel."""
    
    # Create parallel executor
    executor = ParallelExecutor(max_workers=4)
    
    # Define multiple backtest configurations
    # Each configuration represents a different strategy or parameter set
    backtest_configs = [
        {
            "run_id": "strategy_1_conservative",
            "initial_capital": 10000.0,
            "risk_per_trade": 0.01,
            "trailing_stop_distance": 0.05,
            # ... other strategy parameters
        },
        {
            "run_id": "strategy_1_moderate",
            "initial_capital": 10000.0,
            "risk_per_trade": 0.02,
            "trailing_stop_distance": 0.03,
            # ... other strategy parameters
        },
        {
            "run_id": "strategy_1_aggressive",
            "initial_capital": 10000.0,
            "risk_per_trade": 0.03,
            "trailing_stop_distance": 0.02,
            # ... other strategy parameters
        },
    ]
    
    def create_and_run_backtest(config: Dict[str, Any]) -> Dict[str, Any]:
        """Factory function to create and run a backtest.
        
        This would typically:
        1. Create a RunSpec from the config
        2. Create a PipelineExecutor
        3. Execute the pipeline
        4. Return results
        
        Args:
            config: Backtest configuration dictionary
        
        Returns:
            Dictionary with backtest results
        """
        # This is a simplified example - in practice, you'd:
        # 1. Load data (candles, features)
        # 2. Create RunSpec with strategy parameters from config
        # 3. Execute pipeline
        # 4. Return results
        
        run_id = config["run_id"]
        logger.info(f"Running backtest: {run_id}")
        
        # Simulate backtest execution
        # In real implementation, this would create and run PipelineExecutor
        results = {
            "run_id": run_id,
            "total_return": 0.05,  # Example
            "sharpe_ratio": 1.2,   # Example
            "max_drawdown": 0.10,  # Example
        }
        
        logger.info(f"Completed backtest: {run_id}")
        return results
    
    # Run all backtests in parallel
    results = executor.run_parallel_simulations(
        simulation_configs=backtest_configs,
        simulator_factory=create_and_run_backtest,
        progress_callback=lambda run_id, result: logger.info(
            f"Progress: {run_id} completed with return {result.get('total_return', 0):.2%}"
        ),
    )
    
    # Print results
    logger.info("\n=== Parallel Backtest Results ===")
    for run_id, result in results:
        logger.info(f"{run_id}: {result}")


def run_parallel_metrics_example():
    """Example: Run multiple metric plugins in parallel."""
    
    from simulator.parallel import ParallelExecutor
    from metrics.base import MetricPluginRegistry
    import pandas as pd
    
    # Mock data for example
    trades_df = pd.DataFrame({
        "pnl": [100, -50, 200, -30, 150],
        "pnl_pct": [0.01, -0.005, 0.02, -0.003, 0.015],
    })
    events_df = pd.DataFrame({"event_type": ["FILL", "EXIT", "FILL", "EXIT"]})
    
    # Create parallel executor
    executor = ParallelExecutor(max_workers=4)
    
    # Define metric configurations
    metric_configs = [
        {"plugin": "BasicStats", "params": {}},
        {"plugin": "SharpeRatio", "params": {"risk_free_rate": 0.0}},
        {"plugin": "SortinoRatio", "params": {"target_return": 0.0}},
        {"plugin": "MaxDrawdown", "params": {}},
        {"plugin": "CalmarRatio", "params": {}},
    ]
    
    def metric_factory(name: str, params: Dict[str, Any]) -> Any:
        """Factory function for creating metric plugins."""
        return MetricPluginRegistry.create(
            name=name,
            version="1.0.0",
            params=params,
        )
    
    # Run metrics in parallel
    all_metrics = executor.run_parallel_metrics(
        trades_df=trades_df,
        events_df=events_df,
        metric_configs=metric_configs,
        metric_factory=metric_factory,
        initial_capital=10000.0,
    )
    
    logger.info(f"Computed {len(all_metrics)} metrics in parallel")
    for metric_name, metric_value in all_metrics.items():
        logger.info(f"{metric_name}: {metric_value}")


def run_parallel_token_processing_example():
    """Example: Process multiple tokens in parallel."""
    
    from simulator.parallel import ParallelExecutor
    
    tokens = ["token1", "token2", "token3", "token4", "token5"]
    
    def process_token(token: str) -> Dict[str, Any]:
        """Process a single token (e.g., fetch data, run analysis)."""
        logger.info(f"Processing token: {token}")
        
        # Simulate processing
        result = {
            "token": token,
            "candle_count": 1000,
            "alerts_count": 50,
        }
        
        return result
    
    # Process tokens in parallel
    executor = ParallelExecutor()
    results = executor.batch_process_tokens(
        tokens=tokens,
        processor=process_token,
        max_workers=4,
    )
    
    logger.info(f"Processed {len(results)} tokens in parallel")
    for token, result in results.items():
        logger.info(f"{token}: {result}")


if __name__ == "__main__":
    logger.info("Running parallel backtesting examples...")
    
    # Example 1: Parallel backtests
    logger.info("\n=== Example 1: Parallel Backtests ===")
    run_parallel_backtests_example()
    
    # Example 2: Parallel metrics
    logger.info("\n=== Example 2: Parallel Metrics ===")
    # run_parallel_metrics_example()  # Uncomment when metrics are available
    
    # Example 3: Parallel token processing
    logger.info("\n=== Example 3: Parallel Token Processing ===")
    run_parallel_token_processing_example()
    
    logger.info("\nExamples complete!")

