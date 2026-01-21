"""Tests for robust scoring."""

import pytest

from contracts.schemas import TrialResult
from simulator.optimization.robust_scoring import RobustScorer


class TestRobustScorer:
    """Test RobustScorer."""

    def test_compute_dd_penalty(self):
        """Test drawdown penalty computation."""
        scorer = RobustScorer(dd_penalty_weight=0.5)

        # No drawdown = no penalty
        penalty = scorer.compute_dd_penalty(median_dd_pre2x=0.0, p75_dd_pre2x=0.0)
        assert penalty == 0.0

        # 50% drawdown
        penalty = scorer.compute_dd_penalty(median_dd_pre2x=0.5, p75_dd_pre2x=0.5)
        assert penalty > 0.0

        # Higher drawdown = higher penalty
        penalty1 = scorer.compute_dd_penalty(median_dd_pre2x=0.3, p75_dd_pre2x=0.3)
        penalty2 = scorer.compute_dd_penalty(median_dd_pre2x=0.6, p75_dd_pre2x=0.6)
        assert penalty2 > penalty1

    def test_compute_stress_penalty(self):
        """Test stress penalty computation."""
        scorer = RobustScorer(stress_penalty_weight=0.3)

        # 100% hit rate = no penalty
        penalty = scorer.compute_stress_penalty(hit2x_pct=1.0)
        assert penalty == 0.0

        # Lower hit rate = higher penalty
        penalty1 = scorer.compute_stress_penalty(hit2x_pct=0.8)
        penalty2 = scorer.compute_stress_penalty(hit2x_pct=0.4)
        assert penalty2 > penalty1

    def test_compute_overfitting_penalty(self):
        """Test overfitting penalty computation."""
        scorer = RobustScorer(overfitting_penalty_weight=0.2)

        # Ratio = 1.0 (perfect) = minimal penalty
        penalty1 = scorer.compute_overfitting_penalty(ratio=1.0)

        # Ratio far from 1.0 = higher penalty
        penalty2 = scorer.compute_overfitting_penalty(ratio=0.3)
        penalty3 = scorer.compute_overfitting_penalty(ratio=3.0)

        assert penalty2 > penalty1
        assert penalty3 > penalty1

    def test_compute_robust_score(self):
        """Test robust score computation."""
        scorer = RobustScorer()

        trial = TrialResult(
            trial_id="test_trial",
            run_id="test_run",
            params={"tp_mult": 2.0},
            median_test_r=0.20,
            median_dd_pre2x=0.30,
            p75_dd_pre2x=0.45,
            hit2x_pct=0.60,
            ratio=0.9,
        )

        score = scorer.compute_robust_score(trial)

        # Score should be positive but less than median_test_r due to penalties
        assert score > 0
        assert score < trial.median_test_r

    def test_compute_robust_score_negative_return(self):
        """Test robust score with negative return."""
        scorer = RobustScorer()

        trial = TrialResult(
            trial_id="test_trial",
            run_id="test_run",
            params={"tp_mult": 2.0},
            median_test_r=-0.10,
        )

        score = scorer.compute_robust_score(trial)

        assert score == -float("inf")

    def test_score_trials(self):
        """Test scoring multiple trials."""
        scorer = RobustScorer()

        trials = [
            TrialResult(
                trial_id=f"trial_{i}",
                run_id="test_run",
                params={"tp_mult": 2.0},
                median_test_r=0.10 + i * 0.05,
                median_dd_pre2x=0.30,
                hit2x_pct=0.50,
                ratio=0.9,
            )
            for i in range(5)
        ]

        scored_trials = scorer.score_trials(trials)

        # Should be sorted by robust score (descending)
        assert len(scored_trials) == 5
        for i in range(len(scored_trials) - 1):
            assert scored_trials[i].robust_score >= scored_trials[i + 1].robust_score

