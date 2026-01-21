"""Tests for feasibility gates."""

import pytest

from contracts.schemas import TrialResult
from simulator.optimization.gates import FeasibilityGate, GateChecker


class TestFeasibilityGate:
    """Test FeasibilityGate."""

    def test_gate_pass(self):
        """Test gate that passes."""
        gate = FeasibilityGate(
            name="test_gate",
            check_fn=lambda t: t.median_test_r is not None and t.median_test_r > 0,
            description="Test gate",
        )

        trial = TrialResult(
            trial_id="test_trial",
            run_id="test_run",
            params={"tp_mult": 2.0},
            median_test_r=0.15,
        )

        assert gate.check(trial) is True

    def test_gate_fail(self):
        """Test gate that fails."""
        gate = FeasibilityGate(
            name="test_gate",
            check_fn=lambda t: t.median_test_r is not None and t.median_test_r > 0,
            description="Test gate",
        )

        trial = TrialResult(
            trial_id="test_trial",
            run_id="test_run",
            params={"tp_mult": 2.0},
            median_test_r=-0.05,
        )

        assert gate.check(trial) is False


class TestGateChecker:
    """Test GateChecker."""

    def test_default_gates(self):
        """Test default gate configuration."""
        checker = GateChecker()

        assert len(checker.gates) > 0
        # Should have at least the critical gates
        gate_names = [g.name for g in checker.gates]
        assert "p75_dd_pre2x" in gate_names
        assert "positive_median_test_r" in gate_names

    def test_check_trial_passing(self):
        """Test checking trial that passes all gates."""
        checker = GateChecker()

        trial = TrialResult(
            trial_id="test_trial",
            run_id="test_run",
            params={"tp_mult": 2.0, "sl_mult": 0.3},
            median_test_r=0.15,
            median_dd_pre2x=0.25,
            p75_dd_pre2x=0.45,
            hit2x_pct=0.50,
            ratio=0.9,
        )

        passes, failed_gates = checker.check_trial(trial)

        assert passes is True
        assert len(failed_gates) == 0

    def test_check_trial_failing_hard_gate(self):
        """Test checking trial that fails hard gate."""
        checker = GateChecker()

        trial = TrialResult(
            trial_id="test_trial",
            run_id="test_run",
            params={"tp_mult": 2.0, "sl_mult": 0.3},
            median_test_r=0.15,
            p75_dd_pre2x=0.75,  # Exceeds 60% hard gate
            ratio=0.9,
        )

        passes, failed_gates = checker.check_trial(trial)

        assert passes is False
        assert "p75_dd_pre2x" in failed_gates

    def test_check_trials_batch(self):
        """Test checking multiple trials."""
        checker = GateChecker()

        trials = [
            TrialResult(
                trial_id=f"trial_{i}",
                run_id="test_run",
                params={"tp_mult": 2.0},
                median_test_r=0.15 if i % 2 == 0 else -0.05,
                p75_dd_pre2x=0.40,
                ratio=0.9,
            )
            for i in range(10)
        ]

        passing_trials = checker.check_trials(trials)

        # Half should pass (those with positive median_test_r)
        assert len(passing_trials) == 5

    def test_gate_summary(self):
        """Test getting gate summary."""
        checker = GateChecker()
        summary = checker.get_gate_summary()

        assert "total_gates" in summary
        assert "hard_gates" in summary
        assert "preferred_gates" in summary
        assert summary["total_gates"] > 0

