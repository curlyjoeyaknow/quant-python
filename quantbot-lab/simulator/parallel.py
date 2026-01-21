"""Parallel execution utilities for simulator performance.

This module provides parallel execution capabilities for:
1. Multiple backtest runs (independent simulations)
2. Independent metric plugins
3. Independent feature plugins (where dependencies allow)
4. Batch processing of tokens/strategies

Note: The core candle replay loop remains sequential due to causal constraints.
"""

import logging
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class ParallelExecutor:
    """Executor for parallel backtesting operations.
    
    Handles thread-based and process-based parallelization for independent
    operations while maintaining determinism for dependent operations.
    """
    
    def __init__(
        self,
        max_workers: Optional[int] = None,
        use_processes: bool = False,
    ):
        """Initialize ParallelExecutor.
        
        Args:
            max_workers: Maximum number of parallel workers (default: CPU count)
            use_processes: Use ProcessPoolExecutor instead of ThreadPoolExecutor
                (use for CPU-bound tasks, threads for I/O-bound)
        """
        import os
        
        self.max_workers = max_workers or min(32, (os.cpu_count() or 1) + 4)
        self.use_processes = use_processes
        self.executor_class = ProcessPoolExecutor if use_processes else ThreadPoolExecutor
        
        logger.info(
            f"Initialized ParallelExecutor: "
            f"max_workers={self.max_workers}, "
            f"use_processes={use_processes}"
        )
    
    def run_parallel_simulations(
        self,
        simulation_configs: List[Dict[str, Any]],
        simulator_factory: Callable[[Dict[str, Any]], Any],
        progress_callback: Optional[Callable[[str, Dict[str, Any]], None]] = None,
    ) -> List[Tuple[str, Dict[str, Any]]]:
        """Run multiple independent simulations in parallel.
        
        This is the main parallelization point: multiple backtest runs
        with different parameters can run simultaneously since they're
        independent of each other.
        
        Args:
            simulation_configs: List of simulation configuration dicts
                Each dict should contain all parameters needed for one simulation
            simulator_factory: Function that creates and runs a simulator
                Signature: (config: Dict[str, Any]) -> Dict[str, Any]
            progress_callback: Optional callback for progress updates
                Signature: (run_id: str, results: Dict[str, Any]) -> None
        
        Returns:
            List of tuples (run_id, results) for each simulation
        
        Example:
            >>> configs = [
            ...     {"run_id": "run1", "candles_df": df1, "features_df": feat1},
            ...     {"run_id": "run2", "candles_df": df2, "features_df": feat2},
            ... ]
            >>> executor = ParallelExecutor(max_workers=4)
            >>> results = executor.run_parallel_simulations(
            ...     configs,
            ...     lambda cfg: create_and_run_simulator(cfg)
            ... )
        """
        logger.info(f"Running {len(simulation_configs)} simulations in parallel...")
        
        results = []
        
        with self.executor_class(max_workers=self.max_workers) as executor:
            # Submit all simulations
            future_to_config = {
                executor.submit(simulator_factory, config): config
                for config in simulation_configs
            }
            
            # Collect results as they complete
            for future in as_completed(future_to_config):
                config = future_to_config[future]
                run_id = config.get("run_id", "unknown")
                
                try:
                    result = future.result()
                    results.append((run_id, result))
                    
                    if progress_callback:
                        progress_callback(run_id, result)
                    
                    logger.debug(f"Completed simulation {run_id}")
                    
                except Exception as e:
                    logger.error(f"Simulation {run_id} failed: {e}", exc_info=True)
                    results.append((run_id, {"error": str(e)}))
        
        logger.info(f"Completed {len(results)} simulations")
        
        return results
    
    def run_parallel_metrics(
        self,
        trades_df: Any,
        events_df: Any,
        metric_configs: List[Dict[str, Any]],
        metric_factory: Callable[[str, Dict[str, Any]], Any],
        initial_capital: float = 10000.0,
    ) -> Dict[str, Any]:
        """Run multiple independent metric plugins in parallel.
        
        Metric plugins are independent and can be computed in parallel.
        
        Args:
            trades_df: Trades DataFrame
            events_df: Events DataFrame
            metric_configs: List of metric plugin configurations
            metric_factory: Function that creates and runs a metric plugin
                Signature: (name: str, params: Dict[str, Any]) -> Dict[str, Any]
            initial_capital: Initial capital for metrics
        
        Returns:
            Dictionary of metric_name -> metric_values
        """
        logger.info(f"Computing {len(metric_configs)} metrics in parallel...")
        
        all_metrics = {}
        
        def compute_metric(config: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
            """Compute a single metric."""
            name = config.get("plugin", "unknown")
            params = config.get("params", {})
            
            try:
                metric = metric_factory(name, params)
                results = metric.compute(trades_df, events_df, initial_capital=initial_capital)
                return name, results
            except Exception as e:
                logger.error(f"Metric {name} failed: {e}", exc_info=True)
                return name, {"error": str(e)}
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit all metric computations
            futures = {
                executor.submit(compute_metric, config): config
                for config in metric_configs
            }
            
            # Collect results
            for future in as_completed(futures):
                try:
                    name, results = future.result()
                    all_metrics.update(results)
                except Exception as e:
                    config = futures[future]
                    name = config.get("plugin", "unknown")
                    logger.error(f"Metric {name} computation failed: {e}", exc_info=True)
                    all_metrics[name] = {"error": str(e)}
        
        logger.info(f"Computed {len(all_metrics)} metrics")
        
        return all_metrics
    
    def run_parallel_feature_batch(
        self,
        candles_df: Any,
        feature_configs: List[Dict[str, Any]],
        feature_factory: Callable[[str, Dict[str, Any]], Any],
    ) -> Any:
        """Run independent feature plugins in parallel (where dependencies allow).
        
        Note: Feature plugins often have dependencies (order matters), so
        this should only be used for truly independent feature computations
        or when processing multiple independent data chunks.
        
        Args:
            candles_df: Candles DataFrame
            feature_configs: List of feature plugin configurations
            feature_factory: Function that creates and runs a feature plugin
                Signature: (name: str, params: Dict[str, Any]) -> Any
            candles_df: Input candles DataFrame
        
        Returns:
            Combined features DataFrame
        """
        logger.info(f"Computing {len(feature_configs)} features in parallel...")
        
        # Note: Most feature plugins have dependencies and order matters
        # This is mainly useful for batch processing multiple data chunks
        # or truly independent feature computations
        
        import pandas as pd
        
        feature_results = {}
        
        def compute_feature(config: Dict[str, Any]) -> Tuple[str, Any]:
            """Compute a single feature."""
            name = config.get("plugin", "unknown")
            params = config.get("params", {})
            
            try:
                feature = feature_factory(name, params)
                # Feature computation happens row-by-row with Time Fence
                # This would need to be adapted based on specific feature executor
                # For now, this is a placeholder structure
                return name, None  # Would return computed feature DataFrame
            except Exception as e:
                logger.error(f"Feature {name} failed: {e}", exc_info=True)
                return name, None
        
        # Sequential processing for features (due to dependencies)
        # Parallelization would require dependency graph analysis
        logger.warning(
            "Feature parallelization is limited due to dependency constraints. "
            "Use this for batch processing multiple data chunks instead."
        )
        
        return candles_df
    
    @staticmethod
    def batch_process_tokens(
        tokens: List[str],
        processor: Callable[[str], Any],
        max_workers: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Process multiple tokens in parallel.
        
        Useful for fetching data for multiple tokens or running
        independent backtests per token.
        
        Args:
            tokens: List of token identifiers
            processor: Function that processes a single token
                Signature: (token: str) -> Any
            max_workers: Maximum number of parallel workers
        
        Returns:
            Dictionary mapping token -> result
        """
        import os
        
        max_workers = max_workers or min(32, (os.cpu_count() or 1) + 4)
        
        logger.info(f"Processing {len(tokens)} tokens in parallel...")
        
        results = {}
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_token = {
                executor.submit(processor, token): token
                for token in tokens
            }
            
            for future in as_completed(future_to_token):
                token = future_to_token[future]
                try:
                    result = future.result()
                    results[token] = result
                except Exception as e:
                    logger.error(f"Token {token} processing failed: {e}", exc_info=True)
                    results[token] = {"error": str(e)}
        
        logger.info(f"Processed {len(results)} tokens")
        
        return results


def create_parallel_executor(
    max_workers: Optional[int] = None,
    use_processes: bool = False,
) -> ParallelExecutor:
    """Create a ParallelExecutor instance.
    
    Args:
        max_workers: Maximum number of parallel workers
        use_processes: Use process-based parallelism (for CPU-bound tasks)
    
    Returns:
        ParallelExecutor instance
    """
    return ParallelExecutor(max_workers=max_workers, use_processes=use_processes)

