"""Feasibility gates for Parameter Island Gates Workflow.

This module defines and checks feasibility gates that candidates must pass
to be considered viable. Gates are hard requirements that prune suboptimal candidates.
"""

import logging
from typing import Any, Dict, List, Optional, Tuple

from contracts.schemas import TrialResult

logger = logging.getLogger(__name__)


class FeasibilityGate:
    """Single feasibility gate definition."""

    def __init__(
        self,
        name: str,
        check_fn: callable,
        description: str = "",
        severity: str = "hard",  # "hard" or "preferred"
    ):
        """Initialize feasibility gate.

        Args:
            name: Gate name (e.g., "p75_dd_pre2x")
            check_fn: Function that takes trial_result and returns bool
            description: Human-readable description
            severity: "hard" (must pass) or "preferred" (preferred but not required)
        """
        self.name = name
        self.check_fn = check_fn
        self.description = description
        self.severity = severity

    def check(self, trial_result: TrialResult) -> bool:
        """Check if trial passes this gate.

        Args:
            trial_result: TrialResult to check

        Returns:
            True if gate passes
        """
        try:
            return self.check_fn(trial_result)
        except Exception as e:
            logger.warning(f"Gate {self.name} check failed with error: {e}")
            return False


class GateChecker:
    """Checker for feasibility gates."""

    def __init__(self, gates: Optional[List[FeasibilityGate]] = None):
        """Initialize gate checker.

        Args:
            gates: Optional list of custom gates (uses defaults if None)
        """
        self.gates = gates or self._create_default_gates()

    def _create_default_gates(self) -> List[FeasibilityGate]:
        """Create default feasibility gates.

        Returns:
            List of default gates
        """
        gates = []

        # Hard gate: p75_dd_pre2x <= 60%
        gates.append(
            FeasibilityGate(
                name="p75_dd_pre2x",
                check_fn=lambda t: t.p75_dd_pre2x is None or t.p75_dd_pre2x <= 0.60,
                description="75th percentile drawdown before 2x must be <= 60%",
                severity="hard",
            )
        )

        # Preferred gate: median_dd_pre2x <= 35%
        gates.append(
            FeasibilityGate(
                name="median_dd_pre2x",
                check_fn=lambda t: t.median_dd_pre2x is None or t.median_dd_pre2x <= 0.35,
                description="Median drawdown before 2x should be <= 35%",
                severity="preferred",
            )
        )

        # Preferred gate: hit2x_pct >= 35%
        gates.append(
            FeasibilityGate(
                name="hit2x_pct",
                check_fn=lambda t: t.hit2x_pct is None or t.hit2x_pct >= 0.35,
                description="Percentage hitting 2x should be >= 35%",
                severity="preferred",
            )
        )

        # Hard gate: median_test_r must be positive
        gates.append(
            FeasibilityGate(
                name="positive_median_test_r",
                check_fn=lambda t: t.median_test_r is not None and t.median_test_r > 0,
                description="Median test return must be positive",
                severity="hard",
            )
        )

        # Hard gate: ratio (TestR/TrainR) should be reasonable
        gates.append(
            FeasibilityGate(
                name="reasonable_ratio",
                check_fn=lambda t: t.ratio is None or (0.5 <= t.ratio <= 2.0),
                description="TestR/TrainR ratio should be between 0.5 and 2.0",
                severity="hard",
            )
        )

        return gates

    def check_trial(self, trial_result: TrialResult) -> Tuple[bool, List[str]]:
        """Check if trial passes all gates.

        Args:
            trial_result: TrialResult to check

        Returns:
            Tuple of (passes_all_hard_gates, list_of_failed_gates)
        """
        failed_gates = []
        hard_gates_passed = True

        for gate in self.gates:
            passes = gate.check(trial_result)
            if not passes:
                failed_gates.append(gate.name)
                if gate.severity == "hard":
                    hard_gates_passed = False

        return hard_gates_passed, failed_gates

    def check_trials(self, trials: List[TrialResult]) -> List[TrialResult]:
        """Check multiple trials and return those that pass.

        Args:
            trials: List of TrialResult objects

        Returns:
            List of trials that pass all hard gates
        """
        passing_trials = []

        for trial in trials:
            passes, failed_gates = self.check_trial(trial)
            trial.passes_gates = passes
            trial.gate_failures = failed_gates

            if passes:
                passing_trials.append(trial)
            else:
                logger.debug(
                    f"Trial {trial.trial_id} failed gates: {failed_gates}"
                )

        return passing_trials

    def get_gate_summary(self) -> Dict[str, Any]:
        """Get summary of all gates.

        Returns:
            Dictionary with gate information
        """
        return {
            "total_gates": len(self.gates),
            "hard_gates": [g.name for g in self.gates if g.severity == "hard"],
            "preferred_gates": [g.name for g in self.gates if g.severity == "preferred"],
            "gates": [
                {
                    "name": g.name,
                    "description": g.description,
                    "severity": g.severity,
                }
                for g in self.gates
            ],
        }

