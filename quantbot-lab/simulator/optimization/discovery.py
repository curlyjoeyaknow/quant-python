"""Discovery phase for Parameter Island Gates Workflow.

This module implements Phase 1: Discovery, which performs random search
with walk-forward validation, robust scoring, and feasibility gates.
"""

import logging
import random
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from contracts.schemas import TrialResult
from dal.trials_repository import TrialsRepository
from simulator.optimization.gates import GateChecker
from simulator.optimization.robust_scoring import RobustScorer

logger = logging.getLogger(__name__)


class ParameterSampler:
    """Random parameter sampler for discovery phase."""

    def __init__(self, param_space: Dict[str, Tuple[float, float]]):
        """Initialize parameter sampler.

        Args:
            param_space: Dictionary mapping parameter names to (min, max) tuples
                        Example: {"tp_mult": (1.5, 5.0), "sl_mult": (0.1, 0.5)}
        """
        self.param_space = param_space

    def sample(self, seed: Optional[int] = None) -> Dict[str, float]:
        """Sample random parameters from space.

        Args:
            seed: Optional random seed for reproducibility

        Returns:
            Dictionary of sampled parameters
        """
        if seed is not None:
            random.seed(seed)

        params = {}
        for param_name, (min_val, max_val) in self.param_space.items():
            params[param_name] = random.uniform(min_val, max_val)

        return params

    def sample_batch(self, n: int, seed: Optional[int] = None) -> List[Dict[str, float]]:
        """Sample batch of random parameters.

        Args:
            n: Number of samples
            seed: Optional random seed for reproducibility

        Returns:
            List of parameter dictionaries
        """
        if seed is not None:
            random.seed(seed)

        return [self.sample() for _ in range(n)]


class WalkForwardValidator:
    """Walk-forward validation for robust evaluation."""

    def __init__(
        self,
        n_folds: int = 5,
        train_pct: float = 0.7,
        min_train_size: int = 50,
    ):
        """Initialize walk-forward validator.

        Args:
            n_folds: Number of validation folds
            train_pct: Percentage of data for training (rest for testing)
            min_train_size: Minimum training set size
        """
        self.n_folds = n_folds
        self.train_pct = train_pct
        self.min_train_size = min_train_size

    def create_folds(
        self,
        alerts_df: pd.DataFrame,
    ) -> List[Tuple[pd.DataFrame, pd.DataFrame]]:
        """Create train/test folds for walk-forward validation.

        Args:
            alerts_df: DataFrame with alerts (must have timestamp column)

        Returns:
            List of (train_df, test_df) tuples
        """
        if "timestamp" not in alerts_df.columns:
            raise ValueError("alerts_df must have 'timestamp' column")

        # Sort by timestamp
        sorted_df = alerts_df.sort_values("timestamp").reset_index(drop=True)
        total_size = len(sorted_df)

        if total_size < self.min_train_size * 2:
            logger.warning(
                f"Insufficient data for walk-forward validation: {total_size} alerts. "
                f"Using single train/test split."
            )
            train_size = int(total_size * self.train_pct)
            return [(sorted_df.iloc[:train_size], sorted_df.iloc[train_size:])]

        folds = []
        train_size = int(total_size * self.train_pct)

        # Create overlapping folds
        for i in range(self.n_folds):
            # Sliding window approach
            start_idx = max(0, i * (total_size - train_size) // max(1, self.n_folds - 1))
            train_end = min(start_idx + train_size, total_size)
            test_start = train_end
            test_end = min(test_start + (total_size - train_size) // self.n_folds, total_size)

            if test_end <= test_start:
                continue

            train_df = sorted_df.iloc[start_idx:train_end].copy()
            test_df = sorted_df.iloc[test_start:test_end].copy()

            if len(train_df) >= self.min_train_size and len(test_df) > 0:
                folds.append((train_df, test_df))

        if not folds:
            # Fallback to single split
            train_size = int(total_size * self.train_pct)
            folds = [(sorted_df.iloc[:train_size], sorted_df.iloc[train_size:])]

        logger.info(f"Created {len(folds)} walk-forward folds")
        return folds

    def validate(
        self,
        params: Dict[str, Any],
        backtest_fn: callable,
        alerts_df: pd.DataFrame,
    ) -> Dict[str, Any]:
        """Run walk-forward validation.

        Args:
            params: Parameter dictionary to test
            backtest_fn: Function that runs backtest: (params, alerts_df) -> results_dict
            alerts_df: DataFrame with alerts

        Returns:
            Dictionary with validation results:
            - train_returns: List of training returns per fold
            - test_returns: List of test returns per fold
            - median_test_r: Median test return
            - mean_test_r: Mean test return
            - std_test_r: Std dev of test returns
            - ratio: Mean TestR / Mean TrainR
        """
        folds = self.create_folds(alerts_df)
        train_returns = []
        test_returns = []

        for fold_idx, (train_df, test_df) in enumerate(folds):
            try:
                # Train set backtest
                train_results = backtest_fn(params, train_df)
                train_r = train_results.get("total_return_pct", 0.0)
                train_returns.append(train_r)

                # Test set backtest
                test_results = backtest_fn(params, test_df)
                test_r = test_results.get("total_return_pct", 0.0)
                test_returns.append(test_r)

                logger.debug(
                    f"Fold {fold_idx + 1}/{len(folds)}: TrainR={train_r:.2%}, TestR={test_r:.2%}"
                )
            except Exception as e:
                logger.warning(f"Fold {fold_idx + 1} failed: {e}")
                continue

        if not test_returns:
            return {
                "train_returns": [],
                "test_returns": [],
                "median_test_r": None,
                "mean_test_r": None,
                "std_test_r": None,
                "ratio": None,
            }

        # Compute statistics
        median_test_r = float(pd.Series(test_returns).median())
        mean_test_r = float(pd.Series(test_returns).mean())
        std_test_r = float(pd.Series(test_returns).std())
        mean_train_r = float(pd.Series(train_returns).mean()) if train_returns else 0.0
        ratio = mean_test_r / mean_train_r if mean_train_r != 0 else None

        return {
            "train_returns": train_returns,
            "test_returns": test_returns,
            "median_test_r": median_test_r,
            "mean_test_r": mean_test_r,
            "std_test_r": std_test_r,
            "ratio": ratio,
        }


class DiscoveryPhase:
    """Discovery phase orchestrator for Parameter Island Gates Workflow.

    Performs random search with walk-forward validation, robust scoring,
    and feasibility gate checking.
    """

    def __init__(
        self,
        param_space: Dict[str, Tuple[float, float]],
        backtest_fn: callable,
        n_trials: int = 200,
        n_folds: int = 5,
        seed: Optional[int] = None,
        repository: Optional[TrialsRepository] = None,
    ):
        """Initialize discovery phase.

        Args:
            param_space: Parameter space definition
            backtest_fn: Function that runs backtest: (params, alerts_df) -> results_dict
            n_trials: Number of random trials to run
            n_folds: Number of walk-forward folds
            seed: Random seed for reproducibility
            repository: Optional trials repository for persistence
        """
        self.param_space = param_space
        self.backtest_fn = backtest_fn
        self.n_trials = n_trials
        self.n_folds = n_folds
        self.seed = seed
        self.repository = repository or TrialsRepository()

        self.sampler = ParameterSampler(param_space)
        self.validator = WalkForwardValidator(n_folds=n_folds)
        self.gate_checker = GateChecker()
        self.robust_scorer = RobustScorer()

        # Results storage
        self.trials: List[TrialResult] = []
        self.run_id: Optional[str] = None

    def run(
        self,
        alerts_df: pd.DataFrame,
        run_id: Optional[str] = None,
        progress_callback: Optional[callable] = None,
    ) -> List[TrialResult]:
        """Run discovery phase.

        Args:
            alerts_df: DataFrame with alerts for backtesting
            run_id: Optional optimization run ID

        Returns:
            List of TrialResult objects
        """
        self.run_id = run_id or str(uuid.uuid4())
        logger.info(f"Starting discovery phase: run_id={self.run_id}, n_trials={self.n_trials}")

        # Ensure repository is connected
        if not self.repository.is_connected:
            self.repository.connect()

        # Sample parameters
        param_samples = self.sampler.sample_batch(self.n_trials, seed=self.seed)

        # Run trials
        for trial_idx, params in enumerate(param_samples):
            trial_id = f"{self.run_id}_trial_{trial_idx:04d}"
            logger.info(f"Trial {trial_idx + 1}/{self.n_trials}: {params}")

            # Call progress callback if provided
            if progress_callback:
                progress_callback()

            try:
                # Run walk-forward validation
                validation_results = self.validator.validate(params, self.backtest_fn, alerts_df)

                # Compute mean train R from train returns
                train_returns = validation_results.get("train_returns", [])
                mean_train_r = float(pd.Series(train_returns).mean()) if train_returns else None

                # Create trial result
                trial_result = TrialResult(
                    trial_id=trial_id,
                    run_id=self.run_id,
                    params=params,
                    train_r=mean_train_r,
                    test_r=validation_results.get("mean_test_r"),
                    median_test_r=validation_results.get("median_test_r"),
                    ratio=validation_results.get("ratio"),
                    created_at=datetime.now(timezone.utc),
                )

                # Compute robust score
                trial_result.robust_score = self.robust_scorer.compute_robust_score(trial_result)
                trial_result.pessimistic_r = self.robust_scorer.compute_pessimistic_r(trial_result)

                # Check gates
                passes_gates, failed_gates = self.gate_checker.check_trial(trial_result)
                trial_result.passes_gates = passes_gates
                trial_result.gate_failures = failed_gates

                self.trials.append(trial_result)

                # Save to repository
                try:
                    self.repository.store_trial(
                        run_id=self.run_id,
                        trial_id=trial_id,
                        params=params,
                        train_r=validation_results.get("mean_train_r"),
                        test_r=validation_results.get("mean_test_r"),
                        median_test_r=validation_results.get("median_test_r"),
                        robust_score=trial_result.robust_score,
                        pessimistic_r=trial_result.pessimistic_r,
                        ratio=validation_results.get("ratio"),
                        passes_gates=passes_gates,
                        gate_failures_json=str(failed_gates) if failed_gates else None,
                    )
                except Exception as e:
                    logger.warning(f"Failed to save trial {trial_id}: {e}")

            except Exception as e:
                logger.error(f"Trial {trial_idx + 1} failed: {e}")
                continue

        logger.info(f"Discovery phase complete: {len(self.trials)} trials completed")
        return self.trials

    def get_passing_trials(self) -> List[TrialResult]:
        """Get trials that pass feasibility gates.

        Returns:
            List of passing TrialResult objects
        """
        return [trial for trial in self.trials if trial.passes_gates]

