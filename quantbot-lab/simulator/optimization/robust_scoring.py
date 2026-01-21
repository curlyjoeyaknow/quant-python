"""Robust scoring for Parameter Island Gates Workflow.

This module computes robust scores that account for:
- Median TestR (out-of-sample performance)
- Drawdown penalties
- Stress penalties
- Overfitting penalties (TestR/TrainR ratio)
"""

import logging
from typing import Dict, List, Optional

import numpy as np

from contracts.schemas import TrialResult

logger = logging.getLogger(__name__)


class RobustScorer:
    """Computes robust scores for optimization trials.

    Robust score = Median TestR - DD penalty - Stress penalty - Overfitting penalty

    This score promotes:
    - Consistent out-of-sample performance (median TestR)
    - Low drawdowns (DD penalty)
    - Robustness across conditions (stress penalty)
    - Generalization (overfitting penalty)
    """

    def __init__(
        self,
        dd_penalty_weight: float = 0.5,
        stress_penalty_weight: float = 0.3,
        overfitting_penalty_weight: float = 0.2,
    ):
        """Initialize robust scorer.

        Args:
            dd_penalty_weight: Weight for drawdown penalty
            stress_penalty_weight: Weight for stress penalty
            overfitting_penalty_weight: Weight for overfitting penalty
        """
        self.dd_penalty_weight = dd_penalty_weight
        self.stress_penalty_weight = stress_penalty_weight
        self.overfitting_penalty_weight = overfitting_penalty_weight

    def compute_dd_penalty(
        self,
        median_dd_pre2x: Optional[float],
        p75_dd_pre2x: Optional[float],
    ) -> float:
        """Compute drawdown penalty.

        Args:
            median_dd_pre2x: Median drawdown before 2x
            p75_dd_pre2x: 75th percentile drawdown before 2x

        Returns:
            Drawdown penalty (higher = worse)
        """
        if median_dd_pre2x is None and p75_dd_pre2x is None:
            return 0.0

        # Use p75 if available (more conservative), otherwise median
        dd_value = p75_dd_pre2x if p75_dd_pre2x is not None else median_dd_pre2x

        if dd_value is None:
            return 0.0

        # Penalty increases quadratically with drawdown
        # 0% DD = 0 penalty, 50% DD = 0.25 penalty, 100% DD = 1.0 penalty
        penalty = (dd_value / 1.0) ** 2

        return penalty * self.dd_penalty_weight

    def compute_stress_penalty(
        self,
        hit2x_pct: Optional[float],
    ) -> float:
        """Compute stress penalty based on hit rate.

        Args:
            hit2x_pct: Percentage of alerts that hit 2x

        Returns:
            Stress penalty (higher = worse)
        """
        if hit2x_pct is None:
            return 0.0

        # Penalty for low hit rates
        # 100% hit rate = 0 penalty, 50% = 0.25 penalty, 0% = 1.0 penalty
        if hit2x_pct >= 1.0:
            return 0.0

        penalty = (1.0 - hit2x_pct) ** 2
        return penalty * self.stress_penalty_weight

    def compute_overfitting_penalty(
        self,
        ratio: Optional[float],
    ) -> float:
        """Compute overfitting penalty based on TestR/TrainR ratio.

        Args:
            ratio: TestR / TrainR ratio

        Returns:
            Overfitting penalty (higher = worse)
        """
        if ratio is None:
            return 0.0

        # Ideal ratio is 1.0 (perfect generalization)
        # Penalty increases as ratio deviates from 1.0
        # Ratio < 0.5 or > 2.0 indicates overfitting or underfitting
        if 0.5 <= ratio <= 2.0:
            # Small penalty for reasonable ratios
            deviation = abs(ratio - 1.0)
            penalty = deviation * 0.1
        else:
            # Large penalty for extreme ratios
            if ratio < 0.5:
                penalty = (0.5 - ratio) * 0.5  # Underfitting
            else:
                penalty = (ratio - 2.0) * 0.5  # Overfitting

        return penalty * self.overfitting_penalty_weight

    def compute_robust_score(self, trial_result: TrialResult) -> float:
        """Compute robust score for a trial.

        Args:
            trial_result: TrialResult to score

        Returns:
            Robust score (higher is better)
        """
        # Base score: median test return
        median_test_r = trial_result.median_test_r
        if median_test_r is None or median_test_r <= 0:
            return -float("inf")

        base_score = median_test_r

        # Compute penalties
        dd_penalty = self.compute_dd_penalty(
            trial_result.median_dd_pre2x,
            trial_result.p75_dd_pre2x,
        )

        stress_penalty = self.compute_stress_penalty(trial_result.hit2x_pct)

        overfitting_penalty = self.compute_overfitting_penalty(trial_result.ratio)

        # Robust score = base - penalties
        robust_score = base_score - dd_penalty - stress_penalty - overfitting_penalty

        logger.debug(
            f"Trial {trial_result.trial_id}: "
            f"base={base_score:.4f}, dd_pen={dd_penalty:.4f}, "
            f"stress_pen={stress_penalty:.4f}, overfit_pen={overfitting_penalty:.4f}, "
            f"robust={robust_score:.4f}"
        )

        return robust_score

    def compute_pessimistic_r(self, trial_result: TrialResult) -> float:
        """Compute pessimistic out-of-sample return.

        Uses worst-case scenario: lower bound of test returns.

        Args:
            trial_result: TrialResult to evaluate

        Returns:
            Pessimistic return estimate
        """
        median_test_r = trial_result.median_test_r
        if median_test_r is None:
            return -float("inf")

        # Pessimistic = median - 1 std dev (if we had std dev)
        # For now, use 0.8 * median as conservative estimate
        pessimistic_r = median_test_r * 0.8

        return pessimistic_r

    def score_trials(self, trials: List[TrialResult]) -> List[TrialResult]:
        """Compute robust scores for multiple trials.

        Args:
            trials: List of TrialResult objects

        Returns:
            List of trials with robust_score and pessimistic_r populated
        """
        for trial in trials:
            trial.robust_score = self.compute_robust_score(trial)
            trial.pessimistic_r = self.compute_pessimistic_r(trial)

        # Sort by robust score (descending)
        trials.sort(key=lambda t: t.robust_score or -float("inf"), reverse=True)

        return trials

