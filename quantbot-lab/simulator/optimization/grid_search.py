"""Grid search optimization for trading policies."""

import itertools
import logging
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import pandas as pd

from contracts.schemas import ExecutionPolicyConfig, FillModelConfig, RunSpec
from simulator.parallel import ParallelExecutor
from simulator.policy_executor import execute_policy_from_files

logger = logging.getLogger(__name__)


class GridSearchOptimizer:
    """Grid search optimizer for trading policy parameters.
    
    Searches over a parameter space to find optimal policy configurations
    based on a scoring function and constraints.
    """

    def __init__(
        self,
        scoring_fn: Optional[Callable[[pd.DataFrame], float]] = None,
        constraints: Optional[Dict[str, Any]] = None,
        enable_parallel: bool = True,
        max_workers: Optional[int] = None,
    ):
        """Initialize GridSearchOptimizer.

        Args:
            scoring_fn: Function that takes results DataFrame and returns score (higher is better)
            constraints: Dictionary of constraints (e.g., {"min_trades": 10, "max_drawdown": 0.20})
            enable_parallel: Enable parallel execution for parameter evaluations
            max_workers: Maximum number of parallel workers (default: CPU count + 4)
        """
        self.scoring_fn = scoring_fn or self._default_scoring_fn
        self.constraints = constraints or {}
        self.enable_parallel = enable_parallel
        self.max_workers = max_workers
        
        # Initialize parallel executor if enabled
        self.parallel_executor = ParallelExecutor(max_workers=max_workers) if enable_parallel else None

    def _default_scoring_fn(self, results_df: pd.DataFrame) -> float:
        """Default scoring function: Sharpe ratio.

        Args:
            results_df: DataFrame with backtest results

        Returns:
            Score (higher is better)
        """
        if results_df.empty:
            return -float("inf")

        # Simple scoring: return / risk
        total_return = results_df.get("total_return_pct", pd.Series([0])).iloc[0]
        max_drawdown = abs(results_df.get("max_drawdown", pd.Series([1])).iloc[0])

        if max_drawdown == 0:
            return total_return if total_return > 0 else -float("inf")

        return total_return / max_drawdown

    def _check_constraints(self, results_df: pd.DataFrame) -> bool:
        """Check if results meet constraints.

        Args:
            results_df: DataFrame with backtest results

        Returns:
            True if all constraints are met
        """
        if results_df.empty:
            return False

        for constraint_name, constraint_value in self.constraints.items():
            if constraint_name == "min_trades":
                num_trades = results_df.get("num_trades", pd.Series([0])).iloc[0]
                if num_trades < constraint_value:
                    return False

            elif constraint_name == "max_drawdown":
                max_dd = abs(results_df.get("max_drawdown", pd.Series([1])).iloc[0])
                if max_dd > constraint_value:
                    return False

            elif constraint_name == "min_win_rate":
                win_rate = results_df.get("win_rate", pd.Series([0])).iloc[0]
                if win_rate < constraint_value:
                    return False

            elif constraint_name == "min_sharpe":
                sharpe = results_df.get("sharpe_ratio", pd.Series([-float("inf")])).iloc[0]
                if sharpe < constraint_value:
                    return False

        return True

    def generate_parameter_combinations(
        self,
        param_space: Dict[str, List[Any]],
    ) -> List[Dict[str, Any]]:
        """Generate all parameter combinations from parameter space.

        Args:
            param_space: Dictionary mapping parameter names to lists of values
                        e.g., {"stop_loss_pct": [0.05, 0.10], "take_profit_pct": [0.10, 0.20]}

        Returns:
            List of parameter dictionaries (one per combination)
        """
        if not param_space:
            return [{}]

        # Get parameter names and value lists
        param_names = list(param_space.keys())
        param_values = [param_space[name] for name in param_names]

        # Generate all combinations
        combinations = []
        for values in itertools.product(*param_values):
            param_dict = dict(zip(param_names, values))
            combinations.append(param_dict)

        logger.info(f"Generated {len(combinations)} parameter combinations")
        return combinations

    def optimize(
        self,
        base_runspec: RunSpec,
        param_space: Dict[str, List[Any]],
        alerts_file: Path,
        candles_file: Path,
        truth_file: Path,
        output_dir: Path,
        policy_plugin_name: str = "FixedStop",
        max_evaluations: Optional[int] = None,
    ) -> Tuple[Dict[str, Any], float, pd.DataFrame]:
        """Run grid search optimization.

        Args:
            base_runspec: Base RunSpec (will be modified with different parameters)
            param_space: Parameter space to search
            alerts_file: Path to alerts.parquet
            candles_file: Path to candles.parquet
            truth_file: Path to truth_layer.parquet
            output_dir: Output directory for optimization results
            policy_plugin_name: Name of policy plugin to optimize
            max_evaluations: Maximum number of evaluations (None = all combinations)

        Returns:
            Tuple of (best_params, best_score, results_df)
        """
        logger.info(f"Starting grid search optimization over {len(param_space)} parameters")

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Generate all parameter combinations
        param_combinations = self.generate_parameter_combinations(param_space)

        # Limit evaluations if specified
        if max_evaluations and len(param_combinations) > max_evaluations:
            logger.warning(
                f"Limiting evaluations to {max_evaluations} (out of {len(param_combinations)})"
            )
            param_combinations = param_combinations[:max_evaluations]

        # Track results
        optimization_results = []
        best_score = -float("inf")
        best_params = None
        best_results = None

        # Use parallel execution if enabled and we have multiple combinations
        if self.enable_parallel and self.parallel_executor and len(param_combinations) > 1:
            logger.info(f"Running {len(param_combinations)} evaluations in parallel...")
            optimization_results = self._evaluate_parallel(
                base_runspec=base_runspec,
                param_combinations=param_combinations,
                alerts_file=alerts_file,
                candles_file=candles_file,
                truth_file=truth_file,
                output_dir=output_dir,
                policy_plugin_name=policy_plugin_name,
            )
            
            # Find best result
            for result in optimization_results:
                if result["constraint_pass"] and result.get("score", -float("inf")) > best_score:
                    best_score = result["score"]
                    best_params = result["params"]
                    if "results_summary" in result:
                        best_results = result["results_summary"]
        else:
            # Sequential evaluation
            for i, params in enumerate(param_combinations):
                logger.info(f"Evaluation {i+1}/{len(param_combinations)}: {params}")
                result = self._evaluate_single(
                    base_runspec=base_runspec,
                    params=params,
                    eval_index=i,
                    alerts_file=alerts_file,
                    candles_file=candles_file,
                    truth_file=truth_file,
                    output_dir=output_dir,
                    policy_plugin_name=policy_plugin_name,
                )
                optimization_results.append(result)
                
                # Update best if better
                if result["constraint_pass"] and result.get("score", -float("inf")) > best_score:
                    best_score = result["score"]
                    best_params = result["params"]
                    if "results_summary" in result:
                        best_results = result["results_summary"]

        # Create results DataFrame
        results_df = pd.DataFrame(optimization_results)

        # Save optimization results
        results_file = output_dir / "optimization_results.parquet"
        results_df.to_parquet(results_file)

        logger.info(f"Optimization complete. Best score: {best_score:.4f}, Best params: {best_params}")

        return best_params, best_score, results_df
    
    def _evaluate_single(
        self,
        base_runspec: RunSpec,
        params: Dict[str, Any],
        eval_index: int,
        alerts_file: Path,
        candles_file: Path,
        truth_file: Path,
        output_dir: Path,
        policy_plugin_name: str,
    ) -> Dict[str, Any]:
        """Evaluate a single parameter combination.

        Args:
            base_runspec: Base RunSpec
            params: Parameter combination to evaluate
            eval_index: Evaluation index
            alerts_file: Path to alerts.parquet
            candles_file: Path to candles.parquet
            truth_file: Path to truth_layer.parquet
            output_dir: Output directory
            policy_plugin_name: Policy plugin name

        Returns:
            Dictionary with evaluation results
        """
        try:
            # Create RunSpec with these parameters
            runspec = base_runspec.model_copy(deep=True)
            runspec.execution_policy = [
                ExecutionPolicyConfig(
                    plugin=policy_plugin_name,
                    priority=1,
                    params=params,
                )
            ]

            # Execute policy backtest
            eval_output_dir = output_dir / f"eval_{eval_index:04d}"
            policy_result = execute_policy_from_files(
                alerts_file=alerts_file,
                candles_file=candles_file,
                truth_file=truth_file,
                runspec=runspec,
                output_dir=eval_output_dir,
            )

            # Load events and derive basic metrics
            events_file = Path(policy_result["events_file"])
            if events_file.exists():
                events_df = pd.read_parquet(events_file)
                
                # Calculate basic metrics for scoring
                from metrics.trades import TradeDeriver
                deriver = TradeDeriver()
                trades_df = deriver.derive_trades(events_df)
                
                # Calculate simple metrics
                if not trades_df.empty:
                    total_pnl = trades_df["pnl"].sum() if "pnl" in trades_df.columns else 0
                    num_trades = len(trades_df)
                    win_rate = (trades_df["pnl"] > 0).mean() if "pnl" in trades_df.columns else 0
                    
                    results_summary = pd.DataFrame([{
                        "total_return_pct": total_pnl,
                        "num_trades": num_trades,
                        "win_rate": win_rate,
                        "max_drawdown": 0.0,  # Simplified
                        "sharpe_ratio": 0.0,  # Simplified
                    }])
                else:
                    results_summary = pd.DataFrame([{
                        "total_return_pct": 0,
                        "num_trades": 0,
                        "win_rate": 0,
                        "max_drawdown": 0,
                        "sharpe_ratio": 0,
                    }])
            else:
                results_summary = pd.DataFrame()

            # Check constraints
            if not self._check_constraints(results_summary):
                logger.info(f"Parameters {params} failed constraints")
                return {
                    "params": params,
                    "score": -float("inf"),
                    "constraint_pass": False,
                }

            # Calculate score
            score = self.scoring_fn(results_summary)
            logger.info(f"Score for {params}: {score:.4f}")

            # Return result
            result = {
                "params": params,
                "score": score,
                "constraint_pass": True,
                "num_trades": results_summary["num_trades"].iloc[0] if not results_summary.empty else 0,
                "results_summary": results_summary,
            }
            
            return result

        except Exception as e:
            logger.error(f"Error evaluating params {params}: {e}")
            return {
                "params": params,
                "score": -float("inf"),
                "constraint_pass": False,
                "error": str(e),
            }
    
    def _evaluate_parallel(
        self,
        base_runspec: RunSpec,
        param_combinations: List[Dict[str, Any]],
        alerts_file: Path,
        candles_file: Path,
        truth_file: Path,
        output_dir: Path,
        policy_plugin_name: str,
    ) -> List[Dict[str, Any]]:
        """Evaluate multiple parameter combinations in parallel.

        Args:
            base_runspec: Base RunSpec
            param_combinations: List of parameter combinations
            alerts_file: Path to alerts.parquet
            candles_file: Path to candles.parquet
            truth_file: Path to truth_layer.parquet
            output_dir: Output directory
            policy_plugin_name: Policy plugin name

        Returns:
            List of evaluation result dictionaries
        """
        def evaluate_config(config: Dict[str, Any]) -> Dict[str, Any]:
            """Factory function for parallel evaluation."""
            eval_index = config["index"]
            params = config["params"]
            
            logger.debug(f"Evaluating {eval_index}: {params}")
            return self._evaluate_single(
                base_runspec=base_runspec,
                params=params,
                eval_index=eval_index,
                alerts_file=alerts_file,
                candles_file=candles_file,
                truth_file=truth_file,
                output_dir=output_dir,
                policy_plugin_name=policy_plugin_name,
            )
        
        # Prepare configurations for parallel execution
        configs = [
            {"index": i, "params": params}
            for i, params in enumerate(param_combinations)
        ]
        
        # Run evaluations in parallel
        results = self.parallel_executor.run_parallel_simulations(
            simulation_configs=configs,
            simulator_factory=evaluate_config,
            progress_callback=lambda run_id, result: logger.info(
                f"Completed evaluation {run_id}: score={result.get('score', -float('inf')):.4f}"
            ),
        )
        
        # Extract results (discard run_id)
        evaluation_results = [result for _, result in results]
        
        return evaluation_results


def optimize_policy_from_files(
    alerts_file: Path,
    candles_file: Path,
    truth_file: Path,
    base_runspec: RunSpec,
    param_space: Dict[str, List[Any]],
    output_dir: Path,
    policy_plugin_name: str = "FixedStop",
    constraints: Optional[Dict[str, Any]] = None,
    max_evaluations: Optional[int] = None,
    enable_parallel: bool = True,
    max_workers: Optional[int] = None,
) -> Tuple[Dict[str, Any], float, pd.DataFrame]:
    """Run grid search optimization from files.

    Args:
        alerts_file: Path to alerts.parquet
        candles_file: Path to candles.parquet
        truth_file: Path to truth_layer.parquet
        base_runspec: Base RunSpec
        param_space: Parameter space to search
        output_dir: Output directory
        policy_plugin_name: Policy plugin to optimize
        constraints: Optimization constraints
        max_evaluations: Maximum evaluations
        enable_parallel: Enable parallel execution (default: True)
        max_workers: Maximum number of parallel workers

    Returns:
        Tuple of (best_params, best_score, results_df)
    """
    optimizer = GridSearchOptimizer(
        constraints=constraints,
        enable_parallel=enable_parallel,
        max_workers=max_workers,
    )
    return optimizer.optimize(
        base_runspec=base_runspec,
        param_space=param_space,
        alerts_file=alerts_file,
        candles_file=candles_file,
        truth_file=truth_file,
        output_dir=output_dir,
        policy_plugin_name=policy_plugin_name,
        max_evaluations=max_evaluations,
    )

